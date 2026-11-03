# Phase 1 perception feasibility (simulated exam hall)

Detections on saved frames; seat positions projected with the exact camera pose. Person = YOLOv8n-pose box containing the projected head; face keypoints = nose + both eyes with confidence >= 0.5.

## Persons per row

| frame | row | seats in view | person detected | face keypoints | distance (m) |
|---|---|---|---|---|---|
| g1_A_back_aisle | 1 | 5 | 0 | 0 | 8.4-9.8 |
| g1_A_back_aisle | 2 | 4 | 3 | 0 | 6.6-7.2 |
| g1_A_back_aisle | 3 | 4 | 4 | 0 | 4.9-5.7 |
| g1_A_back_aisle | 4 | 2 | 1 | 0 | 3.2-3.2 |
| g1_B_mid_aisle | 4 | 2 | 2 | 2 | 2.6-2.6 |
| g1_B_mid_aisle | 5 | 2 | 2 | 2 | 4.3-4.3 |
| g1_B_mid_aisle_torso_left | 3 | 1 | 0 | 0 | 1.2-1.2 |
| g1_B_mid_aisle_torso_left | 4 | 2 | 2 | 2 | 2.6-3.9 |
| g1_B_mid_aisle_torso_left | 5 | 2 | 2 | 2 | 4.3-5.2 |
| g1_B_mid_aisle_torso_right | 3 | 1 | 1 | 0 | 1.2-1.2 |
| g1_B_mid_aisle_torso_right | 4 | 3 | 2 | 1 | 2.6-5.6 |
| g1_B_mid_aisle_torso_right | 5 | 4 | 2 | 2 | 4.3-8.3 |
| g1_C_front | 1 | 2 | 0 | 0 | 1.9-1.9 |
| g1_C_front | 2 | 2 | 2 | 2 | 3.5-3.5 |
| g1_C_front | 3 | 4 | 2 | 2 | 5.2-6.0 |
| g1_C_front | 4 | 4 | 3 | 2 | 7.0-7.6 |
| g1_C_front | 5 | 5 | 3 | 3 | 8.7-10.0 |
| g1_C_front_torso | 1 | 2 | 0 | 0 | 1.9-3.5 |
| g1_C_front_torso | 2 | 2 | 1 | 1 | 3.5-4.6 |
| g1_C_front_torso | 3 | 2 | 1 | 1 | 5.2-6.0 |
| g1_C_front_torso | 4 | 2 | 2 | 1 | 7.0-7.5 |
| g1_C_front_torso | 5 | 2 | 2 | 2 | 8.7-9.2 |
| static_front | 1 | 6 | 3 | 1 | 4.7-6.9 |
| static_front | 2 | 6 | 5 | 1 | 6.2-8.0 |
| static_front | 3 | 6 | 4 | 2 | 7.9-9.4 |
| static_front | 4 | 6 | 2 | 2 | 9.6-10.8 |
| static_front | 5 | 6 | 0 | 0 | 11.3-12.4 |

## Detection vs distance (all frames)

| distance (m) | seats in view | person detected | face keypoints |
|---|---|---|---|
| 0-2 | 5 | 1 (20%) | 0 (0%) |
| 2-4 | 12 | 9 (75%) | 8 (67%) |
| 4-6 | 21 | 17 (81%) | 10 (48%) |
| 6-8 | 20 | 12 (60%) | 5 (25%) |
| 8-10 | 20 | 10 (50%) | 6 (30%) |
| 10-12 | 9 | 2 (22%) | 2 (22%) |
| 12-14 | 2 | 0 (0%) | 0 (0%) |

## Head yaw (nose offset / eye distance)

| frame | seat | pose | yaw | writing students' yaw (median) |
|---|---|---|---|---|
| g1_A_back_aisle | R2S3 | head_left | - | - |
| g1_A_back_aisle | R1S5 | head_right | - | - |
| g1_B_mid_aisle_torso_right | R4S4 | head_right | - | -0.14 |
| g1_B_mid_aisle_torso_right | R5S6 | look_clock | - | -0.14 |
| g1_C_front | R2S3 | head_left | +0.07 | -0.02 |
| g1_C_front | R4S4 | head_right | - | -0.02 |
| static_front | R2S3 | head_left | - | +0.05 |
| static_front | R4S4 | head_right | - | +0.05 |
| static_front | R5S6 | look_clock | - | +0.05 |
| static_front | R1S5 | head_right | - | +0.05 |

## Phone detection near students who hold a phone (confidence; - = missed)

| frame | seat | distance (m) | coco | world |
|---|---|---|---|---|
| g1_A_back_aisle | R1S2 | 8.4 | - | - |
| g1_A_back_aisle | R3S2 | 4.9 | - | - |
| g1_B_mid_aisle | R5S3 | 4.3 | - | - |
| g1_B_mid_aisle_torso_left | R3S2 | 1.2 | - | - |
| g1_B_mid_aisle_torso_right | R5S3 | 4.3 | - | - |
| g1_C_front | R1S2 | 1.9 | - | - |
| g1_C_front | R3S2 | 5.2 | - | - |
| g1_C_front | R5S3 | 8.7 | - | - |
| g1_C_front_torso | R1S2 | 1.9 | - | - |
| g1_C_front_torso | R3S2 | 5.2 | - | - |
| static_front | R1S2 | 5.5 | - | - |
| static_front | R3S2 | 8.4 | - | - |
| static_front | R3S5 (calculator) | 8.4 | - | - |
| static_front | R5S3 | 11.3 | - | - |

Phone boxes next to students WITHOUT a phone (false positives): {'coco': 1, 'world': 0}
