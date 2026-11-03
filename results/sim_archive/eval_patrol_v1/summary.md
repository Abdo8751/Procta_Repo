# Simulation results: conditions S / A / B / C

Seeds [101, 102, 103, 104, 105] (test set), 240 s each, identical scenarios in every condition. Metrics from procta/evaluation.py: an alert is true only if event type AND seat match a ground-truth episode; lookalikes are never targets.

## Overall

| condition | alerts | true | false | targets | detected | precision | recall | false alerts / h | delay (s) | duplicates |
|---|---|---|---|---|---|---|---|---|---|---|
| S static camera | 19 | 8 | 11 | 50 | 8 | 0.42 | 0.16 | 33 | 4.6 | 0 |
| A frame-level | 543 | 166 | 377 | 50 | 32 | 0.31 | 0.64 | 1131 | 2.6 | 134 |
| B temporal | 9 | 8 | 1 | 50 | 8 | 0.89 | 0.16 | 3 | 5.6 | 0 |
| C active re-observation | 15 | 14 | 1 | 50 | 14 | 0.93 | 0.28 | 3 | 6.5 | 0 |

## Per event type (recall = detected / targets; precision)

| condition | phone_in_hand | head_turned | material_exchange |
|---|---|---|---|
| S | 2/19 (P 1.00, 0 false) | 6/17 (P 0.35, 11 false) | 0/14 (P -, 0 false) |
| A | 16/19 (P 0.83, 24 false) | 13/17 (P 0.10, 353 false) | 3/14 (P 1.00, 0 false) |
| B | 2/19 (P 1.00, 0 false) | 5/17 (P 0.83, 1 false) | 1/14 (P 1.00, 0 false) |
| C | 4/19 (P 1.00, 0 false) | 9/17 (P 0.90, 1 false) | 1/14 (P 1.00, 0 false) |

## False alarms caused by lookalikes

| condition | calculator | clock | glance | paper to invigilator |
|---|---|---|---|---|
| S | 0 | 4 | 0 | 0 |
| A | 13 | 12 | 3 | 0 |
| B | 0 | 0 | 0 | 0 |
| C | 0 | 0 | 0 | 0 |

## Robot

| condition | distance (m) | loops | re-observations (confirmed) | pauses / dwell extensions | blocked aisles (recovered) | seconds observed per seat, rows 1-5 |
|---|---|---|---|---|---|---|
| S | static | - | - | - | - | whole hall in view (further away) |
| A | 64.2 | 1.8 | 0 (0) | 0 / 0 | 1 (1) | 33 / 38 / 49 / 55 / 61 |
| B | 64.2 | 1.8 | 0 (0) | 0 / 0 | 1 (1) | 33 / 38 / 49 / 55 / 61 |
| C | 63.0 | 1.2 | 4 (1) | 27 / 4 | 1 (1) | 37 / 40 / 46 / 53 / 57 |

## Per seed (precision / recall)

| condition | 101 | 102 | 103 | 104 | 105 |
|---|---|---|---|---|---|
| S | - / 0.00 | 0.38 / 0.30 | 0.33 / 0.10 | 0.33 / 0.20 | 1.00 / 0.20 |
| A | 0.24 / 0.70 | 0.24 / 0.60 | 0.36 / 0.80 | 0.42 / 0.70 | 0.27 / 0.40 |
| B | 1.00 / 0.50 | 0.67 / 0.20 | 1.00 / 0.10 | - / 0.00 | - / 0.00 |
| C | 1.00 / 0.20 | 0.83 / 0.50 | 1.00 / 0.30 | 1.00 / 0.30 | 1.00 / 0.10 |
