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

### webots_sim_exp3 (20 sessions)

| config | event | alerts | precision | recall | false alerts / h | duplicates / match | delay median (s) | delay p90 (s) | look-alikes flagged |
|---|---|---|---|---|---|---|---|---|---|
| B0 frame-level | **all** | 28109 | 0.00 [0.00-0.00] | 0.69 (69/100) [0.61-0.77] | 27543.0 [26653.0-28502.1] | 7.20 | 1.5 | 17.1 | 2009/4844 |
|  | E1 phone interaction | 24924 | 0.00 | 0.93 (37/40) | 24517.0 | 10.00 | 4.9 | 17.2 | 1218/2422 |
|  | E2 material exchange | 39 | 0.05 | 0.10 (2/20) | 26.0 | 5.50 | 0.6 | 0.9 | 8/25 |
|  | E3 head-direction deviation | 3146 | 0.01 | 0.75 (30/40) | 3000.0 | 3.87 | 1.2 | 16.1 | 783/2397 |
| Ahmad & Refik peek rule (published) | **all** | 44 | 0.27 [0.18-0.39] | 0.12 (12/100) [0.07-0.17] | 19.0 [11.0-28.0] | 1.08 | 13.4 | 26.8 | 15/4844 |
|  | E1 phone interaction | 0 | - | 0.00 (0/40) | 0.0 | - | - | - | 0/2422 |
|  | E2 material exchange | 0 | - | 0.00 (0/20) | 0.0 | - | - | - | 0/25 |
|  | E3 head-direction deviation | 44 | 0.27 | 0.30 (12/40) | 19.0 | 1.08 | 13.4 | 26.8 | 15/2397 |
| B1+B3 temporal + consolidation | **all** | 29 | 0.41 [0.24-0.62] | 0.12 (12/100) [0.06-0.18] | 17.0 [8.0-27.0] | 0.00 | 15.0 | 27.0 | 11/4844 |
|  | E1 phone interaction | 3 | 1.00 | 0.07 (3/40) | 0.0 | 0.00 | 12.3 | 18.4 | 0/2422 |
|  | E2 material exchange | 3 | 0.00 | 0.00 (0/20) | 3.0 | - | - | - | 3/25 |
|  | E3 head-direction deviation | 23 | 0.39 | 0.23 (9/40) | 14.0 | 0.00 | 17.7 | 27.7 | 8/2397 |
| B3 full PROCTA (+ context) | **all** | 18 | 0.83 [0.62-1.00] | 0.15 (15/100) [0.08-0.22] | 3.0 [0.0-8.0] | 0.00 | 15.5 | 20.7 | 4/4844 |
|  | E1 phone interaction | 7 | 1.00 | 0.17 (7/40) | 0.0 | 0.00 | 12.3 | 26.5 | 0/2422 |
|  | E2 material exchange | 0 | - | 0.00 (0/20) | 0.0 | - | - | - | 0/25 |
|  | E3 head-direction deviation | 11 | 0.73 | 0.20 (8/40) | 3.0 | 0.00 | 16.9 | 19.8 | 4/2397 |

Footage: 1.00 h. Brackets: 95 % bootstrap interval over sessions.

False alerts by cause (look-alike tag):

| cause | B0 frame-level | Ahmad & Refik peek rule (published) | B1+B3 temporal + consolidation | B3 full PROCTA (+ context) |
|---|---|---|---|---|
| calculator | 236 | 0 | 0 | 0 |
| clock | 35 | 2 | 3 | 0 |
| everyday movement | 7639 | 4 | 0 | 3 |
| hands in lap | 91 | 0 | 0 | 0 |
| invigilator hand-over | 22 | 0 | 3 | 0 |
| other | 19488 | 8 | 6 | 0 |
| short glance | 10 | 0 | 0 | 0 |
| single look | 22 | 5 | 5 | 0 |

### webots_sim_exp3_n15 (20 sessions)

| config | event | alerts | precision | recall | false alerts / h | duplicates / match | delay median (s) | delay p90 (s) | look-alikes flagged |
|---|---|---|---|---|---|---|---|---|---|
| B0 frame-level | **all** | 21009 | 0.00 [0.00-0.00] | 0.78 (78/100) [0.71-0.84] | 20354.0 [19610.6-21132.0] | 7.40 | 1.5 | 19.0 | 1196/2380 |
|  | E1 phone interaction | 19202 | 0.00 | 0.95 (38/40) | 18684.0 | 12.63 | 2.3 | 16.3 | 762/1197 |
|  | E2 material exchange | 37 | 0.16 | 0.30 (6/20) | 23.0 | 1.33 | 0.9 | 1.6 | 6/15 |
|  | E3 head-direction deviation | 1770 | 0.02 | 0.85 (34/40) | 1647.0 | 2.62 | 1.2 | 19.4 | 428/1168 |
| Ahmad & Refik peek rule (published) | **all** | 56 | 0.25 [0.18-0.34] | 0.14 (14/100) [0.09-0.19] | 25.0 [15.0-36.0] | 1.21 | 8.9 | 24.6 | 26/2380 |
|  | E1 phone interaction | 0 | - | 0.00 (0/40) | 0.0 | - | - | - | 0/1197 |
|  | E2 material exchange | 0 | - | 0.00 (0/20) | 0.0 | - | - | - | 0/15 |
|  | E3 head-direction deviation | 56 | 0.25 | 0.35 (14/40) | 25.0 | 1.21 | 8.9 | 24.6 | 26/1168 |
| B1+B3 temporal + consolidation | **all** | 37 | 0.43 [0.29-0.58] | 0.16 (16/100) [0.10-0.22] | 21.0 [14.0-29.0] | 0.00 | 6.0 | 23.2 | 14/2380 |
|  | E1 phone interaction | 4 | 1.00 | 0.10 (4/40) | 0.0 | 0.00 | 15.0 | 21.5 | 0/1197 |
|  | E2 material exchange | 2 | 0.50 | 0.05 (1/20) | 1.0 | 0.00 | 2.9 | 2.9 | 1/15 |
|  | E3 head-direction deviation | 31 | 0.35 | 0.28 (11/40) | 20.0 | 0.00 | 4.2 | 24.4 | 13/1168 |
| B3 full PROCTA (+ context) | **all** | 23 | 0.87 [0.71-1.00] | 0.20 (20/100) [0.11-0.30] | 3.0 [0.0-7.0] | 0.00 | 18.3 | 24.2 | 6/2380 |
|  | E1 phone interaction | 9 | 1.00 | 0.23 (9/40) | 0.0 | 0.00 | 17.1 | 25.5 | 0/1197 |
|  | E2 material exchange | 1 | 1.00 | 0.05 (1/20) | 0.0 | 0.00 | 2.9 | 2.9 | 0/15 |
|  | E3 head-direction deviation | 13 | 0.77 | 0.25 (10/40) | 3.0 | 0.00 | 19.1 | 24.2 | 6/1168 |

Footage: 1.00 h. Brackets: 95 % bootstrap interval over sessions.

False alerts by cause (look-alike tag):

| cause | B0 frame-level | Ahmad & Refik peek rule (published) | B1+B3 temporal + consolidation | B3 full PROCTA (+ context) |
|---|---|---|---|---|
| calculator | 459 | 0 | 0 | 0 |
| clock | 45 | 5 | 7 | 0 |
| everyday movement | 4893 | 5 | 0 | 2 |
| hands in lap | 118 | 0 | 0 | 0 |
| invigilator hand-over | 19 | 0 | 1 | 0 |
| other | 14751 | 8 | 7 | 0 |
| short glance | 18 | 0 | 0 | 0 |
| single look | 51 | 7 | 6 | 1 |
