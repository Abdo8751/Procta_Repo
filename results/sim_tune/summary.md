# Simulation results: conditions S / A / B / C

Seeds [1, 2, 3] (test set), 240 s each, identical scenarios in every condition. Metrics from procta/evaluation.py: an alert is true only if event type AND seat match a ground-truth episode; lookalikes are never targets.

## Overall

| condition | alerts | true | false | targets | detected | precision | recall | false alerts / h | delay (s) | duplicates |
|---|---|---|---|---|---|---|---|---|---|---|
| B temporal | 4 | 4 | 0 | 30 | 4 | 1.00 | 0.13 | 0 | 7.8 | 0 |
| C active re-observation | 6 | 5 | 1 | 30 | 5 | 0.83 | 0.17 | 5 | 5.5 | 0 |

## Per event type (recall = detected / targets; precision)

| condition | phone_in_hand | head_turned | material_exchange |
|---|---|---|---|
| B | 0/9 (P -, 0 false) | 4/13 (P 1.00, 0 false) | 0/8 (P -, 0 false) |
| C | 1/9 (P 1.00, 0 false) | 4/13 (P 0.80, 1 false) | 0/8 (P -, 0 false) |

## False alarms caused by lookalikes

| condition | calculator | clock | glance | paper to invigilator |
|---|---|---|---|---|
| B | 0 | 0 | 0 | 0 |
| C | 0 | 0 | 0 | 0 |

## Robot

| condition | distance (m) | loops | re-observations (confirmed) | dwell extensions | blocked aisles (recovered) | seconds observed per seat, rows 1-5 |
|---|---|---|---|---|---|---|
| B | 69.7 | 1 | 0 (0) | 0 | 21 (21) | 34 / 37 / 46 / 50 / 54 |
| C | 78.5 | 1 | 8 (0) | 0 | 3 (3) | 42 / 42 / 47 / 50 / 52 |

## Per seed (precision / recall)

| condition | 1 | 2 | 3 |
|---|---|---|---|
| B | 1.00 / 0.20 | 1.00 / 0.10 | 1.00 / 0.10 |
| C | 1.00 / 0.10 | 1.00 / 0.10 | 0.75 / 0.30 |
