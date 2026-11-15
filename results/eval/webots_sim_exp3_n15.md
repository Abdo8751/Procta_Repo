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
