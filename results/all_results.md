# All results, same metrics

## Experiment v5: a much busier exam (results/sim_exp5)

20 test exams of 240 s, 30 students: 8 cheaters and 21 look-alikes each (most repeat their behaviour), an everyday movement about every 10 s; settings frozen from v4 (phone 0.5 s, head down 3 s)

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| Frame-level (basic detector) | 130/160 | 0.812 | 129/142 (0.908) | 0.048 | 0.091 | 0.243 | 39,826.5 | 37,898.2 |
| Ahmad & Refik rule | 1/160 | 0.006 | 1/142 (0.007) | 0.020 | 0.010 | 0.646 | 37.5 | 36.8 |
| Temporal only | 26/160 | 0.163 | 26/142 (0.183) | 0.534 | 0.249 | 0.713 | 43.5 | 20.2 |
| PROCTA | 30/160 | 0.188 | 30/142 (0.211) | 0.725 | 0.298 | 0.740 | 38.2 | 10.5 |
| Reference: never alert | 0/160 | 0.000 | - | - | 0.000 | 0.700 | 0.0 | 0.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| Frame-level (basic detector) | 127/127 | 6.8 | 19.78 | 420/420 | 1419.410 |
| Ahmad & Refik rule | 1/127 | 28.2 | 1.00 | 35/420 | 1.376 |
| Temporal only | 26/127 | 22.7 | 1.19 | 22/420 | 0.758 |
| PROCTA | 30/127 | 24.0 | 1.23 | 11/420 | 0.393 |

Robot: walked 62 m per exam, 4.9 checks beside a student per exam (9 of 98 confirmed), 6.3 looks per exam.

## Main experiment v4: realistic students (results/sim_exp4)

20 test exams of 240 s, 30 students, 100 cheaters, 360 look-alikes (phone hold 1.5 s)

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| Frame-level (basic detector) | 83/100 | 0.830 | 81/88 (0.920) | 0.031 | 0.060 | 0.153 | 39,559.5 | 38,333.2 |
| Ahmad & Refik rule | 6/100 | 0.060 | 6/88 (0.068) | 0.163 | 0.088 | 0.779 | 36.8 | 30.8 |
| Temporal only | 25/100 | 0.250 | 25/88 (0.284) | 0.587 | 0.351 | 0.840 | 34.5 | 14.2 |
| PROCTA | 34/100 | 0.340 | 34/88 (0.386) | 0.582 | 0.429 | 0.836 | 50.2 | 21.0 |
| Reference: never alert | 0/100 | 0.000 | - | - | 0.000 | 0.816 | 0.0 | 0.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| Frame-level (basic detector) | 82/82 | 2.8 | 19.70 | 360/360 | 1411.906 |
| Ahmad & Refik rule | 6/82 | 24.4 | 1.33 | 33/360 | 1.133 |
| Temporal only | 25/82 | 14.9 | 1.08 | 16/360 | 0.525 |
| PROCTA | 34/82 | 19.5 | 1.15 | 26/360 | 0.773 |

Robot: walked 59 m per exam, 4.6 checks beside a student per exam (8 of 92 confirmed), 7.5 looks per exam.

## Main experiment v4, current phone setting (0.5 s), by replay (results/sim_exp4 (signals.jsonl.gz))

the same 20 test exams; logged camera frames replayed through PROCTA

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| PROCTA, phone flagged after 0.5 s (replay) | 35/100 | 0.350 | 35/88 (0.398) | 0.594 | 0.441 | 0.838 | 51.8 | 21.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| PROCTA, phone flagged after 0.5 s (replay) | 35/82 | - | - | - | - |

## Demo exam (the video) (results/sim_video_v4)

1 exam of 240 s, 30 students, 5 cheaters, 9 look-alikes

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| Frame-level (basic detector) | 5/5 | 1.000 | 5/5 (1.000) | 0.087 | 0.160 | 0.167 | 36,825.0 | 33,630.0 |
| PROCTA | 3/5 | 0.600 | 3/5 (0.600) | 1.000 | 0.750 | 0.933 | 75.0 | 0.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| Frame-level (basic detector) | 5/5 | - | - | - | - |
| PROCTA | 3/5 | - | - | - | - |

## v4 tuning exams (results/sim_exp4_tune)

4 exams of 240 s, run with the first-guess head-down setting (2 s, repeat); used to choose settings, not for testing

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| Frame-level (basic detector) | 19/20 | 0.950 | 18/18 (1.000) | 0.034 | 0.065 | 0.176 | 43,203.8 | 41,748.8 |
| Ahmad & Refik rule | 3/20 | 0.150 | 3/18 (0.167) | 0.273 | 0.194 | 0.806 | 41.2 | 30.0 |
| Temporal only | 6/20 | 0.300 | 6/18 (0.333) | 0.545 | 0.387 | 0.843 | 41.2 | 18.8 |
| PROCTA | 6/20 | 0.300 | 6/18 (0.333) | 0.700 | 0.420 | 0.861 | 37.5 | 11.2 |
| Reference: never alert | 0/20 | 0.000 | - | - | 0.000 | 0.815 | 0.0 | 0.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| Frame-level (basic detector) | 19/19 | 3.0 | 20.42 | 72/72 | 1546.250 |
| Ahmad & Refik rule | 3/19 | 31.4 | 1.00 | 6/72 | 1.111 |
| Temporal only | 6/19 | 18.6 | 1.00 | 4/72 | 0.694 |
| PROCTA | 6/19 | 25.6 | 1.17 | 2/72 | 0.417 |

Robot: walked 49 m per exam, 4.0 checks beside a student per exam (1 of 16 confirmed), 7.2 looks per exam.

## Experiment v3 (results/sim_exp3)

20 exams of 180 s, 30 students, everyday movements, 100 cheaters

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| Frame-level (basic detector) | 69/100 | 0.690 | - | 0.018 | 0.035 | 0.122 | 28,109.0 | 27,607.0 |
| Ahmad & Refik rule | 12/100 | 0.120 | - | 0.545 | 0.197 | 0.826 | 44.0 | 20.0 |
| Temporal only | 12/100 | 0.120 | - | 0.414 | 0.186 | 0.829 | 29.0 | 17.0 |
| PROCTA | 15/100 | 0.150 | - | 0.833 | 0.254 | 0.848 | 18.0 | 3.0 |
| Reference: never alert | 0/100 | 0.000 | - | - | 0.000 | 0.828 | 0.0 | 0.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| Frame-level (basic detector) | 60/60 | 2.8 | 7.28 | 149/150 | 951.966 |
| Ahmad & Refik rule | 12/60 | 15.8 | 2.00 | 11/150 | 0.690 |
| Temporal only | 12/60 | 17.7 | 1.00 | 11/150 | 0.586 |
| PROCTA | 15/60 | 15.5 | 1.00 | 2/150 | 0.103 |

Robot: walked 34 m per exam, 1.7 checks beside a student per exam (10 of 34 confirmed), 6.8 looks per exam.

## Experiment v3, 15 students (results/sim_exp3_n15)

the v3 exams with half the class

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| Frame-level (basic detector) | 77/100 | 0.770 | - | 0.027 | 0.052 | 0.263 | 21,009.0 | 20,448.0 |
| Ahmad & Refik rule | 14/100 | 0.140 | - | 0.554 | 0.223 | 0.638 | 56.0 | 25.0 |
| Temporal only | 16/100 | 0.160 | - | 0.432 | 0.234 | 0.652 | 37.0 | 21.0 |
| PROCTA | 19/100 | 0.190 | - | 0.826 | 0.309 | 0.717 | 23.0 | 4.0 |
| Reference: never alert | 0/100 | 0.000 | - | - | 0.000 | 0.659 | 0.0 | 0.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| Frame-level (basic detector) | 68/69 | 1.8 | 7.29 | 136/136 | 1395.768 |
| Ahmad & Refik rule | 14/69 | 10.3 | 2.21 | 20/136 | 1.706 |
| Temporal only | 16/69 | 7.6 | 1.00 | 18/136 | 1.433 |
| PROCTA | 19/69 | 18.9 | 1.00 | 2/136 | 0.273 |

Robot: walked 30 m per exam, 1.8 checks beside a student per exam (7 of 36 confirmed), 7.2 looks per exam.

## Experiment v2 (open desks) (results/sim_exp_v2)

20 exams of 120 s, 80 cheaters

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| Frame-level (basic detector) | 61/80 | 0.762 | - | 0.028 | 0.054 | 0.115 | 24,865.5 | 24,165.0 |
| Temporal only | 23/80 | 0.287 | - | 0.575 | 0.383 | 0.881 | 60.0 | 25.5 |
| PROCTA | 19/80 | 0.237 | - | 0.950 | 0.380 | 0.892 | 30.0 | 1.5 |
| Reference: never alert | 0/80 | 0.000 | - | - | 0.000 | 0.863 | 0.0 | 0.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| Frame-level (basic detector) | 57/57 | 3.2 | 7.66 | 147/150 | 830.412 |
| Temporal only | 23/57 | 18.6 | 1.00 | 11/150 | 0.876 |
| PROCTA | 19/57 | 19.6 | 1.00 | 1/150 | 0.052 |

Robot: walked 23 m per exam, 1.6 checks beside a student per exam (13 of 33 confirmed), 2.4 looks per exam.

## Experiment v1 (results/sim_exp)

20 exams of 120 s, 80 cheaters

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| Frame-level (basic detector) | 61/80 | 0.762 | - | 0.027 | 0.052 | 0.117 | 24,868.5 | 24,193.5 |
| Temporal only | 21/80 | 0.263 | - | 0.568 | 0.359 | 0.883 | 55.5 | 24.0 |
| PROCTA | 21/80 | 0.263 | - | 1.000 | 0.416 | 0.899 | 31.5 | 0.0 |
| Reference: never alert | 0/80 | 0.000 | - | - | 0.000 | 0.863 | 0.0 | 0.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| Frame-level (basic detector) | 54/54 | 4.3 | 7.38 | 149/150 | 831.392 |
| Temporal only | 21/54 | 11.4 | 1.00 | 9/150 | 0.825 |
| PROCTA | 21/54 | 19.6 | 1.00 | 0/150 | 0.000 |

Robot: walked 23 m per exam, 1.7 checks beside a student per exam (13 of 34 confirmed), 2.5 looks per exam.

## Robot conditions (3 Nov) (results/sim_eval)

5 exams of 240 s; 50 cheating events (recall per event)

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| A frame-level, robot at the front | 42/50 | 0.840 | - | 0.524 | 0.646 | - | 1,470.0 | 699.0 |
| B PROCTA temporal, robot at the front | 9/50 | 0.180 | - | 0.600 | 0.277 | - | 45.0 | 18.0 |
| C PROCTA temporal, robot walks to check | 16/50 | 0.320 | - | 0.800 | 0.457 | - | 60.0 | 12.0 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| A frame-level, robot at the front | 42/42 | - | - | - | - |
| B PROCTA temporal, robot at the front | 9/42 | - | - | - | - |
| C PROCTA temporal, robot walks to check | 16/35 | - | - | - | - |

## Real classroom: Hussein et al. (2022) (results/eval/hussein)

18 test clips (2.9 min); accuracy per student and clip

| rule | caught | recall | caught within view | precision | F1 | accuracy | alerts / h | false alerts / h |
|---|---|---|---|---|---|---|---|---|
| Frame-level (basic detector) | 12/14 | 0.857 | 12/14 (0.857) | 0.112 | 0.198 | 0.694 | 2,248.2 | 1,155.6 |
| Temporal rule (robot settings) | 4/14 | 0.286 | 4/14 (0.286) | 0.444 | 0.348 | 0.639 | 189.1 | 105.1 |

| rule | caught once detected | delay (s) | correct alerts per caught cheater | innocents flagged | false alerts per student-hour |
|---|---|---|---|---|---|
| Frame-level (basic detector) | - | - | - | - | - |
| Temporal rule (robot settings) | - | - | - | - | - |
