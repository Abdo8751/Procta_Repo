# Simulation results: conditions S / A / B / C

Seeds [101, 102, 103, 104, 105] (test set), 240 s each, identical scenarios in every condition. Metrics from procta/evaluation.py: an alert is true only if event type AND seat match a ground-truth episode; lookalikes are never targets.

## Overall

| condition | alerts | true | false | targets | detected | precision | recall | false alerts / h | delay (s) | duplicates |
|---|---|---|---|---|---|---|---|---|---|---|
| S static camera | 14 | 7 | 7 | 50 | 7 | 0.50 | 0.14 | 21 | 6.1 | 0 |
| A frame-level | 490 | 257 | 233 | 50 | 42 | 0.52 | 0.84 | 699 | 2.3 | 215 |
| B temporal | 15 | 9 | 6 | 50 | 9 | 0.60 | 0.18 | 18 | 7.1 | 0 |
| C active re-observation | 20 | 16 | 4 | 50 | 16 | 0.80 | 0.32 | 12 | 5.9 | 0 |

## Per event type (recall = detected / targets; precision)

| condition | phone_in_hand | head_turned | material_exchange |
|---|---|---|---|
| S | 1/19 (P 1.00, 0 false) | 4/17 (P 0.36, 7 false) | 2/14 (P 1.00, 0 false) |
| A | 19/19 (P 0.68, 71 false) | 17/17 (P 0.36, 161 false) | 6/14 (P 0.93, 1 false) |
| B | 3/19 (P 1.00, 0 false) | 6/17 (P 0.50, 6 false) | 0/14 (P -, 0 false) |
| C | 3/19 (P 1.00, 0 false) | 10/17 (P 0.71, 4 false) | 3/14 (P 1.00, 0 false) |

## False alarms caused by lookalikes

| condition | calculator | clock | glance | paper to invigilator |
|---|---|---|---|---|
| S | 0 | 3 | 0 | 0 |
| A | 40 | 12 | 0 | 0 |
| B | 0 | 1 | 0 | 0 |
| C | 0 | 1 | 0 | 0 |

## Robot

| condition | distance (m) | loops | re-observations (confirmed) | pauses / dwell extensions | blocked aisles (recovered) | seconds observed per seat, rows 1-5 |
|---|---|---|---|---|---|---|
| S | static | - | - | - | - | whole hall in view (further away) |
| A | 0.0 | 0 | 0 (0) | 0 / 0 | 0 (0) | 94 / 98 / 88 / 77 / 63 |
| B | 0.0 | 0 | 0 (0) | 0 / 0 | 0 (0) | 94 / 98 / 88 / 77 / 63 |
| C | 35.2 | 0 | 17 (6) | 11 / 0 | 1 (1) | 72 / 78 / 73 / 70 / 61 |

## Per seed (precision / recall)

| condition | 101 | 102 | 103 | 104 | 105 |
|---|---|---|---|---|---|
| S | - / 0.00 | 0.50 / 0.30 | 0.00 / 0.00 | 0.40 / 0.20 | 1.00 / 0.20 |
| A | 0.44 / 0.80 | 0.50 / 0.90 | 0.68 / 0.90 | 0.63 / 0.80 | 0.38 / 0.80 |
| B | 1.00 / 0.10 | 0.75 / 0.30 | 0.00 / 0.00 | 0.57 / 0.40 | 1.00 / 0.10 |
| C | 1.00 / 0.20 | 0.71 / 0.50 | 0.60 / 0.30 | 1.00 / 0.10 | 1.00 / 0.50 |
