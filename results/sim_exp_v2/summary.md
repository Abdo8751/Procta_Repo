# Experiment results: frame-level vs temporal vs PROCTA

Exams: 20 (seeds 201-220), 120 s each, 4 cheaters + 6 (lookalikes: 12) innocent students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.

## Overall

| rule | cheaters caught | 95% CI | false alerts / exam | alerts per caught cheater | innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |
|---|---|---|---|---|---|---|---|---|---|
| Frame-level (baseline) | 61/80 (76%) | 66-84% | 805.5 | 7.7 | 147/150 | 17.4 | 0.03 | 3.2 | 68% |
| Temporal only | 23/80 (29%) | 20-39% | 0.8 | 1.0 | 11/150 | 0.1 | 0.57 | 18.6 | 0% |
| PROCTA (temporal + context) | 19/80 (24%) | 16-34% | 0.1 | 1.0 | 1/150 | 0.1 | 0.95 | 19.6 | 0% |

Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.

## Per category (cheaters caught / false alerts per exam / innocents flagged)

| category | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| easy | 16/20 caught, 832.2 false, 29/30 innocents | 7/20 caught, 1.2 false, 3/30 innocents | 6/20 caught, 0.0 false, 0/30 innocents |
| lookalikes | 14/20 caught, 747.2 false, 58/60 innocents | 4/20 caught, 0.8 false, 4/60 innocents | 5/20 caught, 0.2 false, 1/60 innocents |
| hard | 17/20 caught, 842.0 false, 30/30 innocents | 7/20 caught, 0.6 false, 2/30 innocents | 3/20 caught, 0.0 false, 0/30 innocents |
| mixed | 14/20 caught, 800.6 false, 30/30 innocents | 5/20 caught, 0.8 false, 2/30 innocents | 5/20 caught, 0.0 false, 0/30 innocents |

## Per cheating behaviour (caught / incidents)

| behaviour | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| phone_once | 18/20 | 2/20 | 4/20 |
| phone_repeat | 19/20 | 8/20 | 10/20 |
| head_repeat | 17/20 | 11/20 | 3/20 |
| paper_pass | 7/20 | 2/20 | 2/20 |

## Innocent students flagged, by what they did

| innocent behaviour | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| calculator | 25 | 0 | 0 |
| hands_lap | 25 | 0 | 0 |
| single_look | 24 | 5 | 0 |
| clock | 25 | 1 | 0 |
| glance | 23 | 0 | 0 |
| handover | 25 | 5 | 1 |

## Where the false alerts come from

| cause | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| bystander | 8820 | 0 | 0 |
| cheater, wrong type/time | 3325 | 5 | 0 |
| innocent calculator | 728 | 0 | 0 |
| innocent clock | 633 | 1 | 0 |
| innocent glance | 534 | 0 | 0 |
| innocent handover | 667 | 6 | 1 |
| innocent hands_lap | 753 | 0 | 0 |
| innocent single_look | 650 | 5 | 0 |

## Robot (identical for every rule)

* walked 23 m per exam on average; 33 investigations (13 confirmed, 20 rejected); 48 looks from the front
* blocked aisles met: 1 (re-routed: 1)
