#ifndef _SWITCH_CLUSTER_H_
#define _SWITCH_CLUSTER_H_

#include "base_components/button.h"
#include "base_components/led.h"
#include "hal/zigbee.h"
#include <stdint.h>

typedef struct {
    uint8_t  mode;
    uint8_t  action;
    uint8_t  relay_mode;
    uint8_t  relay_index;
    uint16_t button_long_press_duration;
    uint8_t  level_move_rate;
    uint8_t  binded_mode;
} zigbee_switch_cluster_config;

typedef struct {
    uint16_t window_ms;
    uint8_t  defer;
} zigbee_switch_double_flip_config;

typedef struct {
    uint8_t              switch_idx;
    uint8_t              endpoint;
    uint8_t              mode;
    uint8_t              action;
    uint8_t              relay_mode;
    uint8_t              relay_index;
    uint8_t              binded_mode;
    button_t *           button;
    hal_zigbee_attribute attr_infos[10];
    uint16_t             multistate_state;
    hal_zigbee_attribute multistate_attr_infos[4];
    uint8_t              level_move_rate;
    uint8_t              level_move_direction;
    led_t *              indicator_led;
    // Toggle (rocker) double flip detection
    uint16_t             double_flip_window_ms; // 0 = disabled
    uint8_t              double_flip_defer;     // 1 = act only once a single flip is confirmed
    uint8_t              flip_window_open;      // 1 = a second flip now is a double flip
    uint8_t              double_flip_parity;
    uint8_t              pending_flip_action;   // 0 none, 1 on position, 2 off position
    hal_task_t           flip_window_task;
} zigbee_switch_cluster;

void switch_cluster_add_to_endpoint(zigbee_switch_cluster *cluster,
                                    hal_zigbee_endpoint *endpoint);

void switch_cluster_callback_attr_write_trampoline(uint8_t endpoint,
                                                   uint16_t attribute_id);

void update_switch_clusters(void);

#endif
