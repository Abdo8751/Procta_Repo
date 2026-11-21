# Experiment results: frame-level vs temporal vs PROCTA

Exams: 20 (seeds 201-220) (cast and exam length: docs/experiment.md) students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.

## Overall

| rule | cheaters caught | 95% CI | false alerts / exam | false alerts / min | alerts per caught cheater | innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |
|---|---|---|---|---|---|---|---|---|---|---|
| Frame-level (baseline) | 69/100 (69%) | 59-77% | 1380.3 | 460.12 | 7.3 | 149/150 | 16.4 | 0.02 | 2.8 | 72% |
| Ahmad & Refik peek rule | 12/100 (12%) | 7-20% | 1.0 | 0.33 | 2.0 | 11/150 | 0.1 | 0.55 | 15.8 | 0% |
| Temporal only | 12/100 (12%) | 7-20% | 0.8 | 0.28 | 1.0 | 11/150 | 0.0 | 0.41 | 17.7 | 0% |
| PROCTA (temporal + context) | 15/100 (15%) | 9-23% | 0.1 | 0.05 | 1.0 | 2/150 | 0.1 | 0.83 | 15.5 | 0% |

Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.

## Per category (cheaters caught / false alerts per exam / innocents flagged)

| category | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| easy | 16/25 caught, 1373.6 false, 30/30 innocents | 4/25 caught, 1.2 false, 3/30 innocents | 4/25 caught, 1.2 false, 3/30 innocents | 6/25 caught, 0.0 false, 0/30 innocents |
| lookalikes | 18/25 caught, 1377.0 false, 59/60 innocents | 3/25 caught, 0.8 false, 3/60 innocents | 3/25 caught, 1.0 false, 3/60 innocents | 3/25 caught, 0.2 false, 1/60 innocents |
| hard | 17/25 caught, 1389.8 false, 30/30 innocents | 1/25 caught, 1.0 false, 3/30 innocents | 0/25 caught, 1.0 false, 4/30 innocents | 2/25 caught, 0.4 false, 1/30 innocents |
| mixed | 18/25 caught, 1381.0 false, 30/30 innocents | 4/25 caught, 1.0 false, 2/30 innocents | 5/25 caught, 0.2 false, 1/30 innocents | 4/25 caught, 0.0 false, 0/30 innocents |

## Per cheating behaviour (caught / incidents)

| behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| phone_once | 18/20 | 0/20 | 1/20 | 3/20 |
| phone_repeat | 19/20 | 0/20 | 2/20 | 4/20 |
| head_repeat | 16/20 | 9/20 | 9/20 | 5/20 |
| paper_pass | 2/20 | 0/20 | 0/20 | 0/20 |
| peek_repeat | 14/20 | 3/20 | 0/20 | 3/20 |

## Innocent students flagged, by what they did

| innocent behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| calculator | 25 | 0 | 0 | 0 |
| hands_lap | 25 | 0 | 0 | 1 |
| single_look | 25 | 5 | 5 | 0 |
| clock | 25 | 2 | 3 | 0 |
| glance | 24 | 0 | 0 | 1 |
| handover | 25 | 4 | 3 | 0 |

## Where the false alerts come from

| cause | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| bystander | 10629 | 0 | 0 | 0 |
| cheater, wrong type/time | 4863 | 5 | 4 | 0 |
| innocent calculator | 1168 | 0 | 0 | 0 |
| innocent clock | 1152 | 2 | 3 | 0 |
| innocent glance | 811 | 0 | 0 | 1 |
| innocent handover | 1242 | 4 | 5 | 0 |
| innocent hands_lap | 1332 | 0 | 0 | 1 |
| innocent single_look | 1295 | 5 | 5 | 0 |
| normal movement: arrange_papers | 243 | 0 | 0 | 0 |
| normal movement: fix_clothes | 766 | 0 | 0 | 0 |
| normal movement: head_on_hand | 1659 | 0 | 0 | 0 |
| normal movement: look_around | 315 | 1 | 0 | 0 |
| normal movement: posture_shift | 287 | 0 | 0 | 0 |
| normal movement: scratch_head | 236 | 0 | 0 | 0 |
| normal movement: stretch | 775 | 3 | 0 | 1 |
| normal movement: touch_face | 834 | 0 | 0 | 0 |

## Robot (identical for every rule)

* walked 34 m per exam on average; 34 investigations (10 confirmed, 24 rejected); 136 looks from the front
* blocked aisles met: 1 (re-routed: 1)
