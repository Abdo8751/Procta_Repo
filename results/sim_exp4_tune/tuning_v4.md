# Experiment v4 tuning: head-down hold time

Tuning exams: 1, 2, 3, 4 (never used for testing). PROCTA's rule replayed on the logged camera frames of each run.

Replay check (setting of the runs, 2.0 s, repeat True): exam 1: 3/3 alerts identical, exam 2: 0/0 alerts identical, exam 3: 2/2 alerts identical, exam 4: 5/5 alerts identical

| head-down hold (s) | must be repeated | cheaters caught | false alerts | false alerts / min | score (caught - 0.5 x false) |
|---|---|---|---|---|---|
| 1.0 | yes | 7/20 | 3 | 0.188 | 5.5 |
| 1.5 | yes | 7/20 | 3 | 0.188 | 5.5 |
| 2.0 | yes | 6/20 | 3 | 0.188 | 4.5 |
| 2.5 | yes | 6/20 | 3 | 0.188 | 4.5 |
| 3.0 | yes | 5/20 | 3 | 0.188 | 3.5 |
| 4.0 | yes | 5/20 | 3 | 0.188 | 3.5 |
| 5.0 | yes | 5/20 | 3 | 0.188 | 3.5 |
| 1.0 | no | 8/20 | 3 | 0.188 | 6.5 |
| 1.5 | no | 7/20 | 3 | 0.188 | 5.5 |
| 2.0 | no | 8/20 | 3 | 0.188 | 6.5 |
| 2.5 | no | 8/20 | 3 | 0.188 | 6.5 |
| 3.0 **chosen** | no | 8/20 | 3 | 0.188 | 6.5 |
| 4.0 | no | 7/20 | 3 | 0.188 | 5.5 |
| 5.0 | no | 6/20 | 3 | 0.188 | 4.5 |

Chosen: 3.0 s, repeat not required (LOOKING_DOWN_S / LOOKING_DOWN_REPEAT in sim/pipeline.py, set before the test exams).
