# Simulation results: conditions S / A / B / C

Seeds [101, 102, 103, 104, 105] (test set), 240 s each, identical scenarios in every condition. Metrics from procta/evaluation.py: an alert is true only if event type AND seat match a ground-truth episode; lookalikes are never targets.

## Overall

| condition | alerts | true | false | targets | detected | precision | recall | false alerts / h | delay (s) | duplicates |
|---|---|---|---|---|---|---|---|---|---|---|
| S static camera | 19 | 8 | 11 | 50 | 8 | 0.42 | 0.16 | 33 | 4.6 | 0 |
| A frame-level | 1239 | 273 | 966 | 50 | 42 | 0.22 | 0.84 | 2898 | 2.0 | 231 |
| B temporal | 15 | 9 | 6 | 50 | 9 | 0.60 | 0.18 | 18 | 5.6 | 0 |
| C active re-observation | 12 | 11 | 1 | 50 | 11 | 0.92 | 0.22 | 3 | 6.6 | 0 |

## Per event type (recall = detected / targets; precision)

| condition | phone_in_hand | head_turned | material_exchange |
|---|---|---|---|
| S | 2/19 (P 1.00, 0 false) | 6/17 (P 0.35, 11 false) | 0/14 (P -, 0 false) |
| A | 19/19 (P 0.68, 75 false) | 17/17 (P 0.10, 891 false) | 6/14 (P 1.00, 0 false) |
| B | 3/19 (P 1.00, 0 false) | 5/17 (P 0.45, 6 false) | 1/14 (P 1.00, 0 false) |
| C | 3/19 (P 1.00, 0 false) | 6/17 (P 0.86, 1 false) | 2/14 (P 1.00, 0 false) |

## False alarms caused by lookalikes

| condition | calculator | clock | glance | paper to invigilator |
|---|---|---|---|---|
| S | 0 | 4 | 0 | 0 |
| A | 52 | 13 | 0 | 0 |
| B | 0 | 1 | 0 | 0 |
| C | 0 | 0 | 0 | 0 |

## Robot

| condition | distance (m) | loops | re-observations (confirmed) | pauses / dwell extensions | blocked aisles (recovered) | seconds observed per seat, rows 1-5 |
|---|---|---|---|---|---|---|
| S | static | - | - | - | - | whole hall in view (further away) |
| A | 0.0 | 0 | 0 (0) | 0 / 0 | 0 (0) | 94 / 98 / 89 / 78 / 64 |
| B | 0.0 | 0 | 0 (0) | 0 / 0 | 0 (0) | 94 / 98 / 89 / 78 / 64 |
| C | 59.1 | 0 | 18 (1) | 20 / 1 | 2 (2) | 62 / 58 / 54 / 53 / 51 |

## Per seed (precision / recall)

| condition | 101 | 102 | 103 | 104 | 105 |
|---|---|---|---|---|---|
| S | - / 0.00 | 0.38 / 0.30 | 0.33 / 0.10 | 0.33 / 0.20 | 1.00 / 0.20 |
| A | 0.20 / 0.80 | 0.21 / 0.90 | 0.30 / 0.90 | 0.19 / 0.80 | 0.20 / 0.80 |
| B | - / 0.00 | 0.67 / 0.20 | 0.33 / 0.10 | 0.57 / 0.40 | 1.00 / 0.20 |
| C | 1.00 / 0.20 | 1.00 / 0.30 | 1.00 / 0.30 | 1.00 / 0.20 | 0.50 / 0.10 |
