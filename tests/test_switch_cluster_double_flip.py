import pytest

from tests.conftest import Device, RelayButtonPair
from tests.zcl_consts import (
    ZCL_ATTR_MULTISTATE_INPUT_PRESENT_VALUE,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_MODE,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_RELAY_MODE,
    ZCL_CLUSTER_MULTISTATE_INPUT_BASIC,
    ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
    ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED,
    ZCL_ONOFF_CONFIGURATION_SWITCH_TYPE_TOGGLE,
)

POSITION_ON = "3"
POSITION_OFF = "4"
DOUBLE_A = "5"
DOUBLE_B = "6"
WINDOW_MS = 800  # Must match DOUBLE_FLIP_WINDOW_MS in switch_cluster.c


@pytest.fixture()
def toggle_device(device: Device, relay_button_pair: RelayButtonPair) -> Device:
    device.write_zigbee_attr(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_MODE,
        ZCL_ONOFF_CONFIGURATION_SWITCH_TYPE_TOGGLE,
    )
    return device


def state(device: Device, pair: RelayButtonPair) -> str:
    return device.read_zigbee_attr(
        pair.switch_endpoint,
        ZCL_CLUSTER_MULTISTATE_INPUT_BASIC,
        ZCL_ATTR_MULTISTATE_INPUT_PRESENT_VALUE,
    )


def test_slow_flips_report_positions(toggle_device, relay_button_pair):
    toggle_device.press_button(relay_button_pair.button_pin)
    assert state(toggle_device, relay_button_pair) == POSITION_ON
    toggle_device.step_time(WINDOW_MS + 100)
    toggle_device.release_button(relay_button_pair.button_pin)
    assert state(toggle_device, relay_button_pair) == POSITION_OFF
    toggle_device.step_time(WINDOW_MS + 100)
    toggle_device.press_button(relay_button_pair.button_pin)
    assert state(toggle_device, relay_button_pair) == POSITION_ON


def test_two_quick_flips_report_double(toggle_device, relay_button_pair):
    toggle_device.press_button(relay_button_pair.button_pin)
    assert state(toggle_device, relay_button_pair) == POSITION_ON
    toggle_device.step_time(200)
    toggle_device.release_button(relay_button_pair.button_pin)
    assert state(toggle_device, relay_button_pair) == DOUBLE_A


def test_double_starting_from_on_position(toggle_device, relay_button_pair):
    toggle_device.press_button(relay_button_pair.button_pin)
    toggle_device.step_time(WINDOW_MS + 100)
    toggle_device.release_button(relay_button_pair.button_pin)
    assert state(toggle_device, relay_button_pair) == POSITION_OFF
    toggle_device.step_time(200)
    toggle_device.press_button(relay_button_pair.button_pin)
    assert state(toggle_device, relay_button_pair) == DOUBLE_A


def test_consecutive_doubles_alternate(toggle_device, relay_button_pair):
    seen = []
    for _ in range(3):
        toggle_device.press_button(relay_button_pair.button_pin)
        toggle_device.step_time(200)
        toggle_device.release_button(relay_button_pair.button_pin)
        seen.append(state(toggle_device, relay_button_pair))
        toggle_device.step_time(WINDOW_MS + 100)
    assert seen == [DOUBLE_A, DOUBLE_B, DOUBLE_A]


def test_third_quick_flip_starts_new_sequence(toggle_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    toggle_device.press_button(pin)
    toggle_device.step_time(100)
    toggle_device.release_button(pin)
    assert state(toggle_device, relay_button_pair) == DOUBLE_A
    toggle_device.step_time(100)
    toggle_device.press_button(pin)
    assert state(toggle_device, relay_button_pair) == POSITION_ON
    toggle_device.step_time(100)
    toggle_device.release_button(pin)
    assert state(toggle_device, relay_button_pair) == DOUBLE_B


def test_flip_just_outside_window_is_not_double(toggle_device, relay_button_pair):
    toggle_device.press_button(relay_button_pair.button_pin)
    toggle_device.step_time(WINDOW_MS)
    toggle_device.release_button(relay_button_pair.button_pin)
    assert state(toggle_device, relay_button_pair) == POSITION_OFF


def test_double_flip_still_toggles_relay_twice(toggle_device, relay_button_pair):
    pin = relay_button_pair.button_pin
    toggle_device.press_button(pin)
    assert toggle_device.zcl_relay_get(relay_button_pair.relay_endpoint) == "1"
    toggle_device.step_time(200)
    toggle_device.release_button(pin)
    assert toggle_device.zcl_relay_get(relay_button_pair.relay_endpoint) == "0"


def test_double_flip_on_detached_key_leaves_relay(toggle_device, relay_button_pair):
    toggle_device.write_zigbee_attr(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_RELAY_MODE,
        ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED,
    )
    pin = relay_button_pair.button_pin
    toggle_device.press_button(pin)
    toggle_device.step_time(200)
    toggle_device.release_button(pin)
    assert state(toggle_device, relay_button_pair) == DOUBLE_A
    assert toggle_device.zcl_relay_get(relay_button_pair.relay_endpoint) == "0"
