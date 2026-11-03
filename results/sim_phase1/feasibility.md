# Phase 1 perception feasibility (simulated exam hall)

Detections on saved frames; seat positions projected with the exact camera pose. Person = YOLOv8n-pose box containing the projected head; face keypoints = nose + both eyes with confidence >= 0.5.

## Persons per row

| frame | row | seats in view | person detected | face keypoints | distance (m) |
|---|---|---|---|---|---|
| g1_A_back_aisle | 1 | 6 | 4 | 0 | 7.7-9.2 |
| g1_A_back_aisle | 2 | 4 | 2 | 0 | 6.1-6.3 |
| g1_A_back_aisle | 3 | 4 | 3 | 0 | 4.5-4.8 |
| g1_A_back_aisle | 4 | 2 | 1 | 0 | 3.0-3.0 |
| g1_B_mid_aisle | 4 | 2 | 2 | 2 | 2.7-2.7 |
| g1_B_mid_aisle | 5 | 4 | 2 | 2 | 4.2-4.5 |
| g1_B_mid_aisle_torso_left | 3 | 2 | 0 | 0 | 1.4-2.1 |
| g1_B_mid_aisle_torso_left | 4 | 2 | 2 | 1 | 2.7-3.1 |
| g1_B_mid_aisle_torso_left | 5 | 2 | 1 | 1 | 4.2-4.5 |
| g1_B_mid_aisle_torso_right | 3 | 2 | 1 | 0 | 1.4-2.1 |
| g1_B_mid_aisle_torso_right | 4 | 4 | 3 | 2 | 2.7-5.6 |
| g1_B_mid_aisle_torso_right | 5 | 4 | 2 | 2 | 4.2-6.5 |
| g1_C_front | 2 | 4 | 3 | 1 | 3.4-3.7 |
| g1_C_front | 3 | 4 | 3 | 2 | 4.9-5.2 |
| g1_C_front | 4 | 5 | 2 | 2 | 6.5-7.7 |
| g1_C_front | 5 | 6 | 3 | 3 | 8.0-9.4 |
| g1_C_front_torso | 1 | 2 | 2 | 1 | 1.9-2.5 |
| g1_C_front_torso | 2 | 2 | 2 | 2 | 3.4-3.7 |
| g1_C_front_torso | 3 | 2 | 2 | 1 | 4.9-5.1 |
| g1_C_front_torso | 4 | 2 | 1 | 1 | 6.5-6.6 |
| g1_C_front_torso | 5 | 2 | 1 | 1 | 8.0-8.2 |
| static_front | 1 | 6 | 3 | 2 | 4.6-5.8 |
| static_front | 2 | 6 | 6 | 5 | 6.2-7.1 |
| static_front | 3 | 6 | 5 | 5 | 7.7-8.5 |
| static_front | 4 | 6 | 4 | 4 | 9.3-9.9 |
| static_front | 5 | 6 | 3 | 3 | 10.8-11.4 |

## Detection vs distance (all frames)

| distance (m) | seats in view | person detected | face keypoints |
|---|---|---|---|
| 0-2 | 3 | 2 (67%) | 1 (33%) |
| 2-4 | 17 | 13 (76%) | 7 (41%) |
| 4-6 | 27 | 17 (63%) | 11 (41%) |
| 6-8 | 24 | 15 (62%) | 10 (42%) |
| 8-10 | 20 | 13 (65%) | 11 (55%) |
| 10-12 | 6 | 3 (50%) | 3 (50%) |

## Head yaw (nose offset / eye distance)

| frame | seat | pose | yaw | writing students' yaw (median) |
|---|---|---|---|---|
| g1_A_back_aisle | R2S3 | head_left | - | - |
| g1_A_back_aisle | R1S5 | head_right | - | - |
| g1_B_mid_aisle_torso_right | R4S4 | head_right | - | -0.37 |
| g1_B_mid_aisle_torso_right | R5S6 | look_clock | - | -0.37 |
| g1_C_front | R2S3 | head_left | - | +0.01 |
| g1_C_front | R4S4 | head_right | - | +0.01 |
| g1_C_front | R5S6 | look_clock | - | +0.01 |
| static_front | R2S3 | head_left | +0.35 | +0.04 |
| static_front | R4S4 | head_right | - | +0.04 |
| static_front | R5S6 | look_clock | +0.28 | +0.04 |
| static_front | R1S5 | head_right | - | +0.04 |

## Phone detection near students who hold a phone (confidence; - = missed)

| frame | seat | distance (m) | coco | world |
|---|---|---|---|---|
| g1_A_back_aisle | R1S2 | 7.7 | - | - |
| g1_A_back_aisle | R3S2 | 4.5 | - | - |
| g1_B_mid_aisle | R5S3 | 4.2 | - | - |
| g1_B_mid_aisle_torso_left | R3S2 | 1.4 | - | - |
| g1_B_mid_aisle_torso_right | R5S3 | 4.2 | - | - |
| g1_C_front | R3S2 | 4.9 | - | - |
| g1_C_front | R5S3 | 8.0 | - | - |
| g1_C_front_torso | R1S2 | 1.9 | - | - |
| g1_C_front_torso | R3S2 | 4.9 | - | - |
| static_front | R1S2 | 5.4 | - | - |
| static_front | R3S2 | 8.2 | - | - |
| static_front | R3S5 (calculator) | 8.2 | - | - |
| static_front | R5S3 | 10.8 | - | - |

Phone boxes next to students WITHOUT a phone (false positives): {'coco': 0, 'world': 0}
