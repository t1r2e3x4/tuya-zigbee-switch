import time

import pytest

from tests.client import StubProc
from tests.conftest import Device, RelayButtonPair
from tests.zcl_consts import (
    ZCL_ATTR_MULTISTATE_INPUT_PRESENT_VALUE,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_DEFER,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_WINDOW,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_MODE,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_RELAY_MODE,
    ZCL_CLUSTER_MULTISTATE_INPUT_BASIC,
    ZCL_CLUSTER_ON_OFF,
    ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
    ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED,
    ZCL_ONOFF_CONFIGURATION_SWITCH_TYPE_TOGGLE,
)

POSITION_ON = "3"
POSITION_OFF = "4"
DOUBLE_A = "5"
DOUBLE_B = "6"
WINDOW_MS = 400


def cfg(device: Device, pair: RelayButtonPair, attr: int, value: int) -> None:
    device.write_zigbee_attr(
        pair.switch_endpoint, ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG, attr, value
    )


@pytest.fixture()
def toggle_device(device: Device, relay_button_pair: RelayButtonPair) -> Device:
    cfg(
        device,
        relay_button_pair,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_MODE,
        ZCL_ONOFF_CONFIGURATION_SWITCH_TYPE_TOGGLE,
    )
    return device


@pytest.fixture()
def window_device(toggle_device: Device, relay_button_pair: RelayButtonPair) -> Device:
    cfg(
        toggle_device,
        relay_button_pair,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_WINDOW,
        WINDOW_MS,
    )
    return toggle_device


@pytest.fixture()
def defer_device(window_device: Device, relay_button_pair: RelayButtonPair) -> Device:
    cfg(
        window_device,
        relay_button_pair,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_DEFER,
        1,
    )
    return window_device


def state(device: Device, pair: RelayButtonPair) -> str:
    return device.read_zigbee_attr(
        pair.switch_endpoint,
        ZCL_CLUSTER_MULTISTATE_INPUT_BASIC,
        ZCL_ATTR_MULTISTATE_INPUT_PRESENT_VALUE,
    )


def relay(device: Device, pair: RelayButtonPair) -> str:
    return device.zcl_relay_get(pair.relay_endpoint)


def bound_cmds(device: Device, pair: RelayButtonPair) -> int:
    """Number of OnOff commands the switch endpoint sent to its bindings."""
    time.sleep(0.1)  # let stub events arrive
    # read something to make sure the stub has processed everything
    state(device, pair)
    return sum(
        1
        for e in device._events
        if e.kind == "zcl_cmd_send"
        and int(e.payload["ep"]) == pair.switch_endpoint
        and int(e.payload["cluster"], 16) == ZCL_CLUSTER_ON_OFF
    )


# ---- feature off (default): nothing changes -------------------------------


def test_default_window_is_zero(toggle_device, relay_button_pair):
    assert (
        toggle_device.read_zigbee_attr(
            relay_button_pair.switch_endpoint,
            ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
            ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_WINDOW,
        )
        == "0"
    )


def test_disabled_quick_flips_report_positions(toggle_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    toggle_device.press_button(pin)
    assert state(toggle_device, relay_button_pair) == POSITION_ON
    assert relay(toggle_device, relay_button_pair) == "1"
    toggle_device.release_button(pin)
    assert state(toggle_device, relay_button_pair) == POSITION_OFF
    assert relay(toggle_device, relay_button_pair) == "0"


# ---- window set, immediate actions -----------------------------------------


def test_slow_flips_report_positions(window_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    window_device.press_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_ON
    window_device.step_time(WINDOW_MS + 100)
    window_device.release_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_OFF
    window_device.step_time(WINDOW_MS + 100)
    window_device.press_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_ON


def test_two_quick_flips_report_double(window_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    window_device.press_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_ON
    window_device.step_time(100)
    window_device.release_button(pin)
    assert state(window_device, relay_button_pair) == DOUBLE_A


def test_double_starting_from_on_position(window_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    window_device.press_button(pin)
    window_device.step_time(WINDOW_MS + 100)
    window_device.release_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_OFF
    window_device.step_time(100)
    window_device.press_button(pin)
    assert state(window_device, relay_button_pair) == DOUBLE_A


def test_consecutive_doubles_alternate(window_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    seen = []
    for _ in range(3):
        window_device.press_button(pin)
        window_device.step_time(100)
        window_device.release_button(pin)
        seen.append(state(window_device, relay_button_pair))
        window_device.step_time(WINDOW_MS + 100)
    assert seen == [DOUBLE_A, DOUBLE_B, DOUBLE_A]


def test_third_quick_flip_starts_new_sequence(window_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    window_device.press_button(pin)
    window_device.release_button(pin)
    assert state(window_device, relay_button_pair) == DOUBLE_A
    window_device.press_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_ON
    window_device.release_button(pin)
    assert state(window_device, relay_button_pair) == DOUBLE_B


def test_flip_outside_window_is_not_double(window_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    window_device.press_button(pin)
    window_device.step_time(WINDOW_MS)
    window_device.release_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_OFF


def test_immediate_double_toggles_relay_and_bindings_twice(
    window_device, relay_button_pair
):
    pin = relay_button_pair.button_pin
    before = bound_cmds(window_device, relay_button_pair)
    window_device.press_button(pin)
    assert relay(window_device, relay_button_pair) == "1"
    window_device.step_time(100)
    window_device.release_button(pin)
    assert relay(window_device, relay_button_pair) == "0"
    assert bound_cmds(window_device, relay_button_pair) - before == 2


@pytest.mark.parametrize("defer", [0, 1])
def test_single_flip_after_clock_wraps_is_not_double(
    window_device, relay_button_pair, defer
):
    """The ms clock wraps (every 268 s on Telink). A flip that lands just after
    the same clock value one wrap later must stay a single flip."""
    cfg(
        window_device,
        relay_button_pair,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_DEFER,
        defer,
    )
    pin = relay_button_pair.button_pin
    window_device.press_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_ON
    window_device.step_time(WINDOW_MS * 2)
    window_device.step_time(2**32 - WINDOW_MS * 2)
    window_device.release_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_OFF


def test_changing_setting_closes_window(window_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    window_device.press_button(pin)
    cfg(
        window_device,
        relay_button_pair,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_WINDOW,
        WINDOW_MS,
    )
    window_device.release_button(pin)
    assert state(window_device, relay_button_pair) == POSITION_OFF


# ---- window set, deferred actions ------------------------------------------


def test_deferred_single_flip_acts_after_window(defer_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    before = bound_cmds(defer_device, relay_button_pair)
    defer_device.press_button(pin)
    # position is reported at once, the action waits
    assert state(defer_device, relay_button_pair) == POSITION_ON
    assert relay(defer_device, relay_button_pair) == "0"
    assert bound_cmds(defer_device, relay_button_pair) - before == 0
    defer_device.step_time(WINDOW_MS)
    assert relay(defer_device, relay_button_pair) == "1"
    assert bound_cmds(defer_device, relay_button_pair) - before == 1
    assert state(defer_device, relay_button_pair) == POSITION_ON


def test_deferred_double_flip_does_not_act(defer_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    before = bound_cmds(defer_device, relay_button_pair)
    defer_device.press_button(pin)
    defer_device.step_time(100)
    defer_device.release_button(pin)
    assert state(defer_device, relay_button_pair) == DOUBLE_A
    defer_device.step_time(WINDOW_MS * 3)
    assert relay(defer_device, relay_button_pair) == "0"
    assert bound_cmds(defer_device, relay_button_pair) - before == 0


def test_deferred_double_flip_keeps_relay_on(defer_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    defer_device.press_button(pin)
    defer_device.step_time(WINDOW_MS + 100)
    assert relay(defer_device, relay_button_pair) == "1"
    before = bound_cmds(defer_device, relay_button_pair)
    defer_device.release_button(pin)
    defer_device.step_time(100)
    defer_device.press_button(pin)
    assert state(defer_device, relay_button_pair) == DOUBLE_A
    defer_device.step_time(WINDOW_MS * 3)
    assert relay(defer_device, relay_button_pair) == "1"
    assert bound_cmds(defer_device, relay_button_pair) - before == 0


def test_deferred_two_slow_flips_act_twice(defer_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    before = bound_cmds(defer_device, relay_button_pair)
    defer_device.press_button(pin)
    defer_device.step_time(WINDOW_MS + 100)
    assert relay(defer_device, relay_button_pair) == "1"
    defer_device.release_button(pin)
    defer_device.step_time(WINDOW_MS + 100)
    assert relay(defer_device, relay_button_pair) == "0"
    assert bound_cmds(defer_device, relay_button_pair) - before == 2


def test_deferred_triple_flip_acts_once(defer_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    before = bound_cmds(defer_device, relay_button_pair)
    defer_device.press_button(pin)
    defer_device.release_button(pin)
    defer_device.press_button(pin)
    assert state(defer_device, relay_button_pair) == POSITION_ON
    defer_device.step_time(WINDOW_MS + 100)
    assert relay(defer_device, relay_button_pair) == "1"
    assert bound_cmds(defer_device, relay_button_pair) - before == 1


def test_deferred_detached_key_only_sends_binding(defer_device, relay_button_pair):
    cfg(
        defer_device,
        relay_button_pair,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_RELAY_MODE,
        ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED,
    )
    pin = relay_button_pair.button_pin
    before = bound_cmds(defer_device, relay_button_pair)
    defer_device.press_button(pin)
    defer_device.step_time(WINDOW_MS + 100)
    assert relay(defer_device, relay_button_pair) == "0"
    assert bound_cmds(defer_device, relay_button_pair) - before == 1


def test_changing_setting_flushes_waiting_action(defer_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    defer_device.press_button(pin)
    assert relay(defer_device, relay_button_pair) == "0"
    cfg(
        defer_device,
        relay_button_pair,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_DEFER,
        0,
    )
    assert relay(defer_device, relay_button_pair) == "1"
    defer_device.step_time(WINDOW_MS * 3)
    assert relay(defer_device, relay_button_pair) == "1"


def test_settings_survive_restart() -> None:
    config = "A;B;SA0u;RB0;"
    with StubProc(device_config=config) as proc:
        device = Device(proc)
        ep = 1
        device.write_zigbee_attr(
            ep,
            ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
            ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_WINDOW,
            350,
        )
        device.write_zigbee_attr(
            ep,
            ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
            ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_DEFER,
            1,
        )
        # an older setting must still be stored the old way
        device.write_zigbee_attr(
            ep,
            ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
            ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_RELAY_MODE,
            ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED,
        )

    with StubProc(device_config=config) as proc:
        device = Device(proc)

        def read(attr: int) -> str:
            return device.read_zigbee_attr(1, ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG, attr)

        assert read(ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_WINDOW) == "350"
        assert read(ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_DOUBLE_FLIP_DEFER) == "1"
        assert read(ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_RELAY_MODE) == str(
            ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED
        )
