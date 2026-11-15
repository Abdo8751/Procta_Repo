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
