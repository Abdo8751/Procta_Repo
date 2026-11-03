# Phase 2 perception check: sim_sensor vs yolo on the same scene

Scripted scene (static poses): R1S2 hold_phone, R3S2 hold_phone, R5S3 hold_phone, R2S3 head_left, R4S4 head_right, R3S5 hold_calculator, R2S5 pass_right, R4S1 raise_hand, R5S6 look_clock, R1S5 head_right.

A signal is **on** at a robot position when present in >= 50% of the frames there (sim_sensor: every camera frame for 4 s, ~63 frames; yolo: 6 frames). `sim_context` = sim_sensor with the exam context (clock looks and calculators are logged, not signalled).

| position | mode | targets on | lookalikes on | other signals on (false) |
|---|---|---|---|---|
| A_back_aisle | sim_improved | - | - | - |
| A_back_aisle | sim_context | - | - | - |
| A_back_aisle | yolo | - | - | - |
| B_mid_aisle | sim_improved | R5S3|phone_in_hand | - | - |
| B_mid_aisle | sim_context | R5S3|phone_in_hand | - | - |
| B_mid_aisle | yolo | - | - | - |
| B_mid_aisle_torso_left | sim_improved | R3S2|phone_in_hand | - | - |
| B_mid_aisle_torso_left | sim_context | R3S2|phone_in_hand | - | - |
| B_mid_aisle_torso_left | yolo | - | - | - |
| B_mid_aisle_torso_right | sim_improved | R5S3|phone_in_hand | R5S6|head_turned | - |
| B_mid_aisle_torso_right | sim_context | R5S3|phone_in_hand | - | - |
| B_mid_aisle_torso_right | yolo | - | - | - |
| C_front | sim_improved | R1S2|phone_in_hand, R2S3|head_turned, R4S4|head_turned | - | - |
| C_front | sim_context | R1S2|phone_in_hand, R2S3|head_turned, R4S4|head_turned | - | - |
| C_front | yolo | - | - | - |
| C_front_torso | sim_improved | R1S2|phone_in_hand | - | - |
| C_front_torso | sim_context | R1S2|phone_in_hand | - | - |
| C_front_torso | yolo | - | - | - |

## Totals over the 6 positions

| mode | target signals on | lookalike signals on | false signals on |
|---|---|---|---|
| sim_improved | 7 | 1 | 0 |
| sim_context | 7 | 0 | 0 |
| yolo | 0 | 0 | 0 |

## Context mode: logged instead of signalled (share of frames)

* B_mid_aisle_torso_right: R5S6|allowed_look 52%

## Recognised objects in the last frame per position

* A_back_aisle: {'head': 17, 'student': 20, 'phone': 2, 'invigilator': 1, 'pedestrian': 1}
* B_mid_aisle: {'student': 8, 'head': 4, 'phone': 1}
* B_mid_aisle_torso_left: {'student': 6, 'head': 5, 'phone': 1}
* B_mid_aisle_torso_right: {'head': 8, 'student': 10, 'phone': 1}
* C_front: {'head': 17, 'phone': 3, 'student': 20}
* C_front_torso: {'head': 11, 'student': 15, 'phone': 2}
