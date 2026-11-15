# Experiment results: frame-level vs temporal vs PROCTA (tuning exams)

Exams: 4 (seeds 1-4) (cast and exam length: docs/experiment.md) students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.

## Overall

| rule | cheaters caught | 95% CI | false alerts / exam | alerts per caught cheater | innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |
|---|---|---|---|---|---|---|---|---|---|
| Frame-level (baseline) | 12/20 (60%) | 39-78% | 1378.5 | 6.4 | 30/30 | 16.5 | 0.01 | 6.0 | 73% |
| Ahmad & Refik peek rule | 1/20 (5%) | 1-24% | 1.5 | 2.0 | 1/30 | 0.2 | 0.25 | 18.8 | 0% |
| Temporal only | 3/20 (15%) | 5-36% | 0.8 | 1.0 | 1/30 | 0.0 | 0.50 | 20.3 | 0% |
| PROCTA (temporal + context) | 4/20 (20%) | 8-42% | 0.2 | 1.0 | 0/30 | 0.0 | 0.80 | 20.3 | 0% |

Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.

## Per category (cheaters caught / false alerts per exam / innocents flagged)

| category | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| easy | 2/5 caught, 1400.0 false, 6/6 innocents | 0/5 caught, 4.0 false, 0/6 innocents | 1/5 caught, 2.0 false, 0/6 innocents | 1/5 caught, 1.0 false, 0/6 innocents |
| lookalikes | 3/5 caught, 1338.0 false, 12/12 innocents | 0/5 caught, 1.0 false, 1/12 innocents | 1/5 caught, 1.0 false, 1/12 innocents | 1/5 caught, 0.0 false, 0/12 innocents |
| hard | 4/5 caught, 1355.0 false, 6/6 innocents | 0/5 caught, 1.0 false, 0/6 innocents | 0/5 caught, 0.0 false, 0/6 innocents | 0/5 caught, 0.0 false, 0/6 innocents |
| mixed | 3/5 caught, 1421.0 false, 6/6 innocents | 1/5 caught, 0.0 false, 0/6 innocents | 1/5 caught, 0.0 false, 0/6 innocents | 2/5 caught, 0.0 false, 0/6 innocents |

## Per cheating behaviour (caught / incidents)

| behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| phone_once | 3/4 | 0/4 | 0/4 | 1/4 |
| phone_repeat | 4/4 | 0/4 | 2/4 | 2/4 |
| head_repeat | 3/4 | 1/4 | 1/4 | 1/4 |
| paper_pass | 0/4 | 0/4 | 0/4 | 0/4 |
| peek_repeat | 2/4 | 0/4 | 0/4 | 0/4 |

## Innocent students flagged, by what they did

| innocent behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| calculator | 5 | 0 | 0 | 0 |
| hands_lap | 5 | 0 | 0 | 0 |
| single_look | 5 | 0 | 0 | 0 |
| clock | 5 | 1 | 1 | 0 |
| glance | 5 | 0 | 0 | 0 |
| handover | 5 | 0 | 0 | 0 |

## Where the false alerts come from

| cause | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| bystander | 2229 | 1 | 0 | 0 |
| cheater, wrong type/time | 1063 | 4 | 2 | 1 |
| innocent calculator | 288 | 0 | 0 | 0 |
| innocent clock | 206 | 1 | 1 | 0 |
| innocent glance | 236 | 0 | 0 | 0 |
| innocent handover | 258 | 0 | 0 | 0 |
| innocent hands_lap | 263 | 0 | 0 | 0 |
| innocent single_look | 151 | 0 | 0 | 0 |
| normal movement: arrange_papers | 35 | 0 | 0 | 0 |
| normal movement: fix_clothes | 87 | 0 | 0 | 0 |
| normal movement: head_on_hand | 307 | 0 | 0 | 0 |
| normal movement: look_around | 78 | 0 | 0 | 0 |
| normal movement: posture_shift | 62 | 0 | 0 | 0 |
| normal movement: scratch_head | 57 | 0 | 0 | 0 |
| normal movement: stretch | 120 | 0 | 0 | 0 |
| normal movement: touch_face | 74 | 0 | 0 | 0 |

## Robot (identical for every rule)

* walked 26 m per exam on average; 6 investigations (4 confirmed, 2 rejected); 28 looks from the front
* blocked aisles met: 0 (re-routed: 0)
