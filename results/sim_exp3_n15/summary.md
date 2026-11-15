# Experiment results: frame-level vs temporal vs PROCTA

Exams: 20 (seeds 201-220) (cast and exam length: docs/experiment.md) students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.

## Overall

| rule | cheaters caught | 95% CI | false alerts / exam | alerts per caught cheater | innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |
|---|---|---|---|---|---|---|---|---|---|
| Frame-level (baseline) | 77/100 (77%) | 68-84% | 1022.4 | 7.3 | 136/136 | 2.9 | 0.03 | 1.8 | 89% |
| Ahmad & Refik peek rule | 14/100 (14%) | 9-22% | 1.2 | 2.2 | 20/136 | 0.0 | 0.55 | 10.3 | 0% |
| Temporal only | 16/100 (16%) | 10-24% | 1.1 | 1.0 | 18/136 | 0.0 | 0.43 | 7.6 | 0% |
| PROCTA (temporal + context) | 19/100 (19%) | 13-28% | 0.2 | 1.0 | 2/136 | 0.0 | 0.83 | 18.9 | 0% |

Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.

## Per category (cheaters caught / false alerts per exam / innocents flagged)

| category | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| easy | 17/25 caught, 975.0 false, 30/30 innocents | 5/25 caught, 1.0 false, 3/30 innocents | 5/25 caught, 0.8 false, 3/30 innocents | 7/25 caught, 0.0 false, 0/30 innocents |
| lookalikes | 21/25 caught, 993.4 false, 46/46 innocents | 4/25 caught, 1.8 false, 7/46 innocents | 7/25 caught, 1.0 false, 4/46 innocents | 9/25 caught, 0.2 false, 0/46 innocents |
| hard | 18/25 caught, 1090.0 false, 30/30 innocents | 2/25 caught, 1.6 false, 7/30 innocents | 1/25 caught, 1.8 false, 8/30 innocents | 2/25 caught, 0.4 false, 1/30 innocents |
| mixed | 21/25 caught, 1031.2 false, 30/30 innocents | 3/25 caught, 0.6 false, 3/30 innocents | 3/25 caught, 0.6 false, 3/30 innocents | 1/25 caught, 0.2 false, 1/30 innocents |

## Per cheating behaviour (caught / incidents)

| behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| phone_once | 18/20 | 0/20 | 2/20 | 3/20 |
| phone_repeat | 19/20 | 0/20 | 2/20 | 6/20 |
| head_repeat | 17/20 | 12/20 | 11/20 | 7/20 |
| paper_pass | 6/20 | 0/20 | 1/20 | 1/20 |
| peek_repeat | 17/20 | 2/20 | 0/20 | 2/20 |

## Innocent students flagged, by what they did

| innocent behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| calculator | 25 | 0 | 0 | 0 |
| hands_lap | 25 | 0 | 0 | 0 |
| single_look | 25 | 7 | 6 | 1 |
| clock | 25 | 8 | 7 | 1 |
| glance | 21 | 0 | 0 | 0 |
| handover | 15 | 5 | 5 | 0 |

## Where the false alerts come from

| cause | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| bystander | 3237 | 0 | 0 | 0 |
| cheater, wrong type/time | 5590 | 4 | 3 | 1 |
| innocent calculator | 2082 | 0 | 0 | 0 |
| innocent clock | 1978 | 8 | 7 | 1 |
| innocent glance | 1018 | 0 | 0 | 0 |
| innocent handover | 888 | 5 | 5 | 0 |
| innocent hands_lap | 1586 | 0 | 0 | 0 |
| innocent single_look | 1569 | 7 | 6 | 1 |
| normal movement: arrange_papers | 139 | 0 | 0 | 0 |
| normal movement: fix_clothes | 314 | 0 | 0 | 0 |
| normal movement: head_on_hand | 937 | 0 | 0 | 0 |
| normal movement: look_around | 96 | 1 | 0 | 0 |
| normal movement: posture_shift | 140 | 0 | 0 | 0 |
| normal movement: scratch_head | 123 | 0 | 0 | 0 |
| normal movement: stretch | 409 | 0 | 0 | 1 |
| normal movement: touch_face | 342 | 0 | 0 | 0 |

## Robot (identical for every rule)

* walked 30 m per exam on average; 36 investigations (7 confirmed, 29 rejected); 143 looks from the front
* blocked aisles met: 1 (re-routed: 1)
