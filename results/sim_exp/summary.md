# Experiment results: frame-level vs temporal vs PROCTA

Exams: 20 (seeds 201-220), 120 s each, 4 cheaters + 6 (lookalikes: 12) innocent students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.

## Overall

| rule | cheaters caught | 95% CI | false alerts / exam | alerts per caught cheater | innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |
|---|---|---|---|---|---|---|---|---|---|
| Frame-level (baseline) | 61/80 (76%) | 66-84% | 806.5 | 7.4 | 149/150 | 17.3 | 0.03 | 4.3 | 70% |
| Temporal only | 21/80 (26%) | 18-37% | 0.8 | 1.0 | 9/150 | 0.0 | 0.57 | 11.4 | 0% |
| PROCTA (temporal + context) | 21/80 (26%) | 18-37% | 0.0 | 1.0 | 0/150 | 0.0 | 1.00 | 19.6 | 0% |

Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.

## Per category (cheaters caught / false alerts per exam / innocents flagged)

| category | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| easy | 16/20 caught, 802.0 false, 30/30 innocents | 7/20 caught, 1.0 false, 1/30 innocents | 8/20 caught, 0.0 false, 0/30 innocents |
| lookalikes | 15/20 caught, 748.4 false, 59/60 innocents | 5/20 caught, 0.8 false, 4/60 innocents | 3/20 caught, 0.0 false, 0/60 innocents |
| hard | 16/20 caught, 864.2 false, 30/30 innocents | 5/20 caught, 0.6 false, 2/30 innocents | 5/20 caught, 0.0 false, 0/30 innocents |
| mixed | 14/20 caught, 811.2 false, 30/30 innocents | 4/20 caught, 0.8 false, 2/30 innocents | 5/20 caught, 0.0 false, 0/30 innocents |

## Per cheating behaviour (caught / incidents)

| behaviour | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| phone_once | 18/20 | 3/20 | 5/20 |
| phone_repeat | 20/20 | 6/20 | 9/20 |
| head_repeat | 18/20 | 9/20 | 4/20 |
| paper_pass | 5/20 | 3/20 | 3/20 |

## Innocent students flagged, by what they did

| innocent behaviour | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| calculator | 25 | 0 | 0 |
| hands_lap | 25 | 0 | 0 |
| single_look | 24 | 5 | 0 |
| clock | 25 | 2 | 0 |
| glance | 25 | 0 | 0 |
| handover | 25 | 2 | 0 |

## Where the false alerts come from

| cause | Frame-level (baseline) | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|
| bystander | 8900 | 0 | 0 |
| cheater, wrong type/time | 3301 | 6 | 0 |
| innocent calculator | 683 | 0 | 0 |
| innocent clock | 661 | 2 | 0 |
| innocent glance | 493 | 0 | 0 |
| innocent handover | 618 | 3 | 0 |
| innocent hands_lap | 747 | 0 | 0 |
| innocent single_look | 726 | 5 | 0 |

## Robot (identical for every rule)

* walked 23 m per exam on average; 34 investigations (13 confirmed, 21 rejected); 51 looks from the front
* blocked aisles met: 1 (re-routed: 1)
