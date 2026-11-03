# Simulation results: conditions S / A / B / C

Seeds [101, 102, 103, 104, 105] (test set), 240 s each, identical scenarios in every condition. Metrics from procta/evaluation.py: an alert is true only if event type AND seat match a ground-truth episode; lookalikes are never targets.

## Overall

| condition | alerts | true | false | targets | detected | precision | recall | false alerts / h | delay (s) | duplicates |
|---|---|---|---|---|---|---|---|---|---|---|
| S static camera | 14 | 7 | 7 | 50 | 7 | 0.50 | 0.14 | 21 | 6.1 | 0 |
| A frame-level | 252 | 145 | 107 | 50 | 32 | 0.58 | 0.64 | 321 | 2.7 | 113 |
| B temporal | 14 | 12 | 2 | 50 | 12 | 0.86 | 0.24 | 6 | 4.8 | 0 |
| C active re-observation | 17 | 14 | 3 | 50 | 14 | 0.82 | 0.28 | 9 | 7.6 | 0 |

## Per event type (recall = detected / targets; precision)

| condition | phone_in_hand | head_turned | material_exchange |
|---|---|---|---|
| S | 1/19 (P 1.00, 0 false) | 4/17 (P 0.36, 7 false) | 2/14 (P 1.00, 0 false) |
| A | 16/19 (P 0.74, 34 false) | 13/17 (P 0.35, 73 false) | 3/14 (P 1.00, 0 false) |
| B | 3/19 (P 1.00, 0 false) | 7/17 (P 0.78, 2 false) | 2/14 (P 1.00, 0 false) |
| C | 6/19 (P 1.00, 0 false) | 7/17 (P 0.70, 3 false) | 1/14 (P 1.00, 0 false) |

## False alarms caused by lookalikes

| condition | calculator | clock | glance | paper to invigilator |
|---|---|---|---|---|
| S | 0 | 3 | 0 | 0 |
| A | 18 | 9 | 3 | 0 |
| B | 0 | 0 | 0 | 0 |
| C | 0 | 0 | 0 | 0 |

## Robot

| condition | distance (m) | loops | re-observations (confirmed) | pauses / dwell extensions | blocked aisles (recovered) | seconds observed per seat, rows 1-5 |
|---|---|---|---|---|---|---|
| S | static | - | - | - | - | whole hall in view (further away) |
| A | 64.2 | 1.8 | 0 (0) | 0 / 0 | 1 (1) | 33 / 38 / 49 / 55 / 62 |
| B | 64.2 | 1.8 | 0 (0) | 0 / 0 | 1 (1) | 33 / 38 / 49 / 55 / 62 |
| C | 62.9 | 1.4 | 5 (3) | 23 / 2 | 2 (2) | 34 / 39 / 47 / 55 / 62 |

## Per seed (precision / recall)

| condition | 101 | 102 | 103 | 104 | 105 |
|---|---|---|---|---|---|
| S | - / 0.00 | 0.50 / 0.30 | 0.00 / 0.00 | 0.40 / 0.20 | 1.00 / 0.20 |
| A | 0.48 / 0.70 | 0.34 / 0.60 | 0.63 / 0.80 | 0.84 / 0.70 | 0.53 / 0.40 |
| B | 0.75 / 0.30 | 0.67 / 0.20 | 1.00 / 0.40 | 1.00 / 0.20 | 1.00 / 0.10 |
| C | 1.00 / 0.30 | 0.67 / 0.20 | 1.00 / 0.40 | 1.00 / 0.40 | 0.33 / 0.10 |
