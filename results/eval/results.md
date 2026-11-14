# Event-level results per dataset

Matching: same student and event, alert interval overlaps the label +-2 s, each event matched once; further alerts on it are duplicates. Look-alike labels are never targets.

### webots_sim_exp (20 sessions)

| config | event | alerts | precision | recall | false alerts / h | duplicates / match | delay median (s) | delay p90 (s) | look-alikes flagged |
|---|---|---|---|---|---|---|---|---|---|
| B0 frame-level | **all** | 16579 | 0.00 [0.00-0.00] | 0.76 (61/80) [0.69-0.84] | 24058.5 [22966.4-25092.0] | 7.85 | 2.7 | 21.2 | 107/200 |
|  | E1 phone interaction | 15945 | 0.00 | 0.95 (38/40) | 23275.5 | 10.26 | 3.4 | 17.6 | 58/100 |
|  | E2 material exchange | 43 | 0.12 | 0.25 (5/20) | 37.5 | 2.60 | 1.0 | 1.2 | 7/25 |
|  | E3 head-direction deviation | 591 | 0.03 | 0.90 (18/20) | 745.5 | 4.22 | 4.4 | 23.1 | 42/75 |
| B1+B3 temporal + consolidation | **all** | 37 | 0.57 [0.47-0.68] | 0.26 (21/80) [0.19-0.35] | 24.0 [13.5-34.5] | 0.00 | 11.4 | 33.9 | 8/200 |
|  | E1 phone interaction | 9 | 1.00 | 0.23 (9/40) | 0.0 | 0.00 | 19.6 | 36.7 | 0/100 |
|  | E2 material exchange | 4 | 0.75 | 0.15 (3/20) | 1.5 | 0.00 | 2.2 | 3.7 | 1/25 |
|  | E3 head-direction deviation | 24 | 0.38 | 0.45 (9/20) | 22.5 | 0.00 | 4.4 | 23.1 | 7/75 |
| B3 full PROCTA (+ context) | **all** | 21 | 1.00 [1.00-1.00] | 0.26 (21/80) [0.19-0.35] | 0.0 [0.0-0.0] | 0.00 | 19.6 | 35.4 | 0/200 |
|  | E1 phone interaction | 14 | 1.00 | 0.35 (14/40) | 0.0 | 0.00 | 19.6 | 35.9 | 0/100 |
|  | E2 material exchange | 3 | 1.00 | 0.15 (3/20) | 0.0 | 0.00 | 2.2 | 3.7 | 0/25 |
|  | E3 head-direction deviation | 4 | 1.00 | 0.20 (4/20) | 0.0 | 0.00 | 23.0 | 25.3 | 0/75 |

Footage: 0.67 h. Brackets: 95 % bootstrap interval over sessions.

False alerts by cause (look-alike tag):

| cause | B0 frame-level | B1+B3 temporal + consolidation | B3 full PROCTA (+ context) |
|---|---|---|---|
| calculator | 249 | 0 | 0 |
| clock | 41 | 2 | 0 |
| hands in lap | 74 | 0 | 0 |
| invigilator hand-over | 24 | 1 | 0 |
| other | 15585 | 8 | 0 |
| short glance | 19 | 0 | 0 |
| single look | 47 | 5 | 0 |

### webots_sim_exp_v2 (20 sessions)

| config | event | alerts | precision | recall | false alerts / h | duplicates / match | delay median (s) | delay p90 (s) | look-alikes flagged |
|---|---|---|---|---|---|---|---|---|---|
| B0 frame-level | **all** | 16577 | 0.00 [0.00-0.00] | 0.78 (62/80) [0.70-0.85] | 24048.0 [22695.0-25203.1] | 7.79 | 1.7 | 21.1 | 107/200 |
|  | E1 phone interaction | 15940 | 0.00 | 0.95 (38/40) | 23280.0 | 10.05 | 2.3 | 18.0 | 61/100 |
|  | E2 material exchange | 68 | 0.10 | 0.35 (7/20) | 60.0 | 3.00 | 0.4 | 2.1 | 9/25 |
|  | E3 head-direction deviation | 569 | 0.03 | 0.85 (17/20) | 708.0 | 4.71 | 3.9 | 21.2 | 37/75 |
| B1+B3 temporal + consolidation | **all** | 40 | 0.57 [0.46-0.70] | 0.29 (23/80) [0.21-0.35] | 25.5 [15.0-36.0] | 0.00 | 18.7 | 33.4 | 7/200 |
|  | E1 phone interaction | 10 | 1.00 | 0.25 (10/40) | 0.0 | 0.00 | 21.2 | 35.3 | 0/100 |
|  | E2 material exchange | 4 | 0.50 | 0.10 (2/20) | 3.0 | 0.00 | 1.8 | 2.1 | 1/25 |
|  | E3 head-direction deviation | 26 | 0.42 | 0.55 (11/20) | 22.5 | 0.00 | 7.9 | 24.2 | 6/75 |
| B3 full PROCTA (+ context) | **all** | 20 | 0.95 [0.85-1.00] | 0.24 (19/80) [0.16-0.31] | 1.5 [0.0-4.5] | 0.00 | 19.6 | 35.0 | 0/200 |
|  | E1 phone interaction | 14 | 1.00 | 0.35 (14/40) | 0.0 | 0.00 | 19.4 | 35.1 | 0/100 |
|  | E2 material exchange | 3 | 0.67 | 0.10 (2/20) | 1.5 | 0.00 | 1.8 | 2.1 | 0/25 |
|  | E3 head-direction deviation | 3 | 1.00 | 0.15 (3/20) | 0.0 | 0.00 | 23.1 | 25.6 | 0/75 |

Footage: 0.67 h. Brackets: 95 % bootstrap interval over sessions.

False alerts by cause (look-alike tag):

| cause | B0 frame-level | B1+B3 temporal + consolidation | B3 full PROCTA (+ context) |
|---|---|---|---|
| calculator | 256 | 0 | 0 |
| clock | 33 | 1 | 0 |
| hands in lap | 84 | 0 | 0 |
| invigilator hand-over | 36 | 1 | 0 |
| other | 15557 | 10 | 1 |
| short glance | 16 | 0 | 0 |
| single look | 50 | 5 | 0 |
