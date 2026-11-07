# Experiment results: frame-level vs temporal vs PROCTA (tuning exams)

Exams: 4 (seeds 1-4), 120 s each, 4 cheaters + 6 (lookalikes: 12) innocent students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.

## Overall

| rule | cheaters caught | 95% CI | false alerts / exam | alerts per caught cheater | innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |
|---|---|---|---|---|---|---|---|---|---|
| Frame-level (baseline) | 13/16 (81%) | 57-93% | 807.8 | 8.5 | 30/30 | 17.5 | 0.03 | 4.1 | 72% |
| Temporal only | 5/16 (31%) | 14-56% | 1.0 | 1.0 | 2/30 | 0.0 | 0.56 | 7.8 | 0% |
| PROCTA (temporal + context) | 7/16 (44%) | 23-67% | 0.0 | 1.0 | 0/30 | 0.0 | 1.00 | 18.8 | 0% |

Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.

## Per category (cheaters caught / false alerts per exam / innocents flagged)

| category | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| easy | 3/4 caught, 705.0 false, 6/6 innocents | 2/4 caught, 1.0 false, 1/6 innocents | 2/4 caught, 0.0 false, 0/6 innocents |
| lookalikes | 3/4 caught, 835.0 false, 12/12 innocents | 0/4 caught, 0.0 false, 0/12 innocents | 1/4 caught, 0.0 false, 0/12 innocents |
| hard | 3/4 caught, 816.0 false, 6/6 innocents | 1/4 caught, 0.0 false, 0/6 innocents | 1/4 caught, 0.0 false, 0/6 innocents |
| mixed | 4/4 caught, 875.0 false, 6/6 innocents | 2/4 caught, 3.0 false, 1/6 innocents | 3/4 caught, 0.0 false, 0/6 innocents |

## Per cheating behaviour (caught / incidents)

| behaviour | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| phone_once | 4/4 | 0/4 | 0/4 |
| phone_repeat | 4/4 | 2/4 | 4/4 |
| head_repeat | 4/4 | 2/4 | 2/4 |
| paper_pass | 1/4 | 1/4 | 1/4 |

## Innocent students flagged, by what they did

| innocent behaviour | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| calculator | 5 | 0 | 0 |
| hands_lap | 5 | 0 | 0 |
| single_look | 5 | 1 | 0 |
| clock | 5 | 1 | 0 |
| glance | 5 | 0 | 0 |
| handover | 5 | 0 | 0 |

## Where the false alerts come from

| cause | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| bystander | 1714 | 0 | 0 |
| cheater, wrong type/time | 515 | 2 | 0 |
| innocent calculator | 177 | 0 | 0 |
| innocent clock | 170 | 1 | 0 |
| innocent glance | 139 | 0 | 0 |
| innocent handover | 121 | 0 | 0 |
| innocent hands_lap | 176 | 0 | 0 |
| innocent single_look | 219 | 1 | 0 |

## Robot (identical for every rule)

* walked 24 m per exam on average; 9 investigations (5 confirmed, 4 rejected); 10 looks from the front
* blocked aisles met: 0 (re-routed: 0)
