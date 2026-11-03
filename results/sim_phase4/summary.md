# Simulation results: conditions S / A / B / C

Seeds [1] (test set), 240 s each, identical scenarios in every condition. Metrics from procta/evaluation.py: an alert is true only if event type AND seat match a ground-truth episode; lookalikes are never targets.

## Overall

| condition | alerts | true | false | targets | detected | precision | recall | false alerts / h | delay (s) | duplicates |
|---|---|---|---|---|---|---|---|---|---|---|
| S static camera | 4 | 3 | 1 | 10 | 3 | 0.75 | 0.30 | 15 | 3.2 | 0 |
| B temporal | 2 | 2 | 0 | 10 | 2 | 1.00 | 0.20 | 0 | 6.2 | 0 |
| C active re-observation | 1 | 1 | 0 | 10 | 1 | 1.00 | 0.10 | 0 | 3.2 | 0 |

## Per event type (recall = detected / targets; precision)

| condition | phone_in_hand | head_turned | material_exchange |
|---|---|---|---|
| S | 0/1 (P -, 0 false) | 2/5 (P 0.67, 1 false) | 1/4 (P 1.00, 0 false) |
| B | 0/1 (P -, 0 false) | 2/5 (P 1.00, 0 false) | 0/4 (P -, 0 false) |
| C | 0/1 (P -, 0 false) | 1/5 (P 1.00, 0 false) | 0/4 (P -, 0 false) |

## False alarms caused by lookalikes

| condition | calculator | clock | glance | paper to invigilator |
|---|---|---|---|---|
| S | 0 | 0 | 0 | 0 |
| B | 0 | 0 | 0 | 0 |
| C | 0 | 0 | 0 | 0 |

## Robot

| condition | distance (m) | loops | re-observations (confirmed) | dwell extensions | blocked aisles (recovered) | seconds observed per seat, rows 1-5 |
|---|---|---|---|---|---|---|
| S | static | - | - | - | - | whole hall in view (further away) |
| B | 69.5 | 1 | 0 (0) | 0 | 1 (1) | 15 / 22 / 34 / 50 / 70 |
| C | 57.5 | 2 | 1 (0) | 0 | 1 (1) | 31 / 40 / 51 / 61 / 70 |

## Per seed (precision / recall)

| condition | 1 |
|---|---|
| S | 0.75 / 0.30 |
| B | 1.00 / 0.20 |
| C | 1.00 / 0.10 |
