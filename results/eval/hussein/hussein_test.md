### hussein_test (18 sessions)

| config | event | alerts | precision | recall | false alerts / h | duplicates / match | delay median (s) | delay p90 (s) | look-alikes flagged |
|---|---|---|---|---|---|---|---|---|---|
| B0 frame-level | **all** | 107 | 0.11 | 0.86 (12/14) | 1155.6 | 3.33 | 3.6 | 7.1 | 0/0 |
|  | E1 phone interaction | 53 | 0.13 | 0.88 (7/8) | 315.2 | 4.43 | 4.5 | 6.2 | 0/0 |
|  | E2 material exchange | 1 | 1.00 | 0.50 (1/2) | 0.0 | 0.00 | 8.8 | 8.8 | 0/0 |
|  | E3 head-direction deviation | 53 | 0.08 | 1.00 (4/4) | 840.4 | 2.25 | 1.8 | 2.3 | 0/0 |
| B1 3-s persistence | **all** | 7 | 0.29 | 0.14 (2/14) | 105.1 | 0.00 | 6.8 | 8.7 | 0/0 |
|  | E1 phone interaction | 1 | 0.00 | 0.00 (0/8) | 21.0 | - | - | - | 0/0 |
|  | E2 material exchange | 0 | - | 0.00 (0/2) | 0.0 | - | - | - | 0/0 |
|  | E3 head-direction deviation | 6 | 0.33 | 0.50 (2/4) | 84.0 | 0.00 | 6.8 | 8.7 | 0/0 |
| B1 + consolidation | **all** | 10 | 0.40 | 0.29 (4/14) | 126.1 | 0.00 | 6.8 | 8.9 | 0/0 |
|  | E1 phone interaction | 2 | 0.50 | 0.12 (1/8) | 21.0 | 0.00 | 8.3 | 8.3 | 0/0 |
|  | E2 material exchange | 0 | - | 0.00 (0/2) | 0.0 | - | - | - | 0/0 |
|  | E3 head-direction deviation | 8 | 0.38 | 0.75 (3/4) | 105.1 | 0.00 | 5.3 | 8.4 | 0/0 |
| temporal, robot-experiment settings | **all** | 9 | 0.44 | 0.29 (4/14) | 105.1 | 0.00 | 6.1 | 8.5 | 0/0 |
|  | E1 phone interaction | 1 | 1.00 | 0.12 (1/8) | 0.0 | 0.00 | 6.8 | 6.8 | 0/0 |
|  | E2 material exchange | 0 | - | 0.00 (0/2) | 0.0 | - | - | - | 0/0 |
|  | E3 head-direction deviation | 8 | 0.38 | 0.75 (3/4) | 105.1 | 0.00 | 5.3 | 8.4 | 0/0 |
| PROCTA live (+ repeat rule) | **all** | 1 | 0.00 | 0.00 (0/14) | 21.0 | - | - | - | 0/0 |
|  | E1 phone interaction | 0 | - | 0.00 (0/8) | 0.0 | - | - | - | 0/0 |
|  | E2 material exchange | 0 | - | 0.00 (0/2) | 0.0 | - | - | - | 0/0 |
|  | E3 head-direction deviation | 1 | 0.00 | 0.00 (0/4) | 21.0 | - | - | - | 0/0 |

Footage: 0.05 h. Brackets: 95 % bootstrap interval over sessions.

False alerts by cause (look-alike tag):

| cause | B0 frame-level | B1 3-s persistence | B1 + consolidation | temporal, robot-experiment settings | PROCTA live (+ repeat rule) |
|---|---|---|---|---|---|
| other | 55 | 5 | 6 | 5 | 1 |
