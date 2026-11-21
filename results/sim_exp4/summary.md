# Experiment v4 results (realistic students): frame-level vs temporal vs PROCTA

Exams: 20 (seeds 201-220) (cast and exam length: docs/experiment.md) students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.

## Overall

| rule | cheaters caught | 95% CI | false alerts / exam | false alerts / min | alerts per caught cheater | innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |
|---|---|---|---|---|---|---|---|---|---|---|
| Frame-level (baseline) | 83/100 (83%) | 74-89% | 2555.6 | 638.89 | 19.7 | 360/360 | 5.8 | 0.03 | 2.8 | 64% |
| Ahmad & Refik peek rule | 6/100 (6%) | 3-12% | 2.0 | 0.51 | 1.3 | 33/360 | 0.0 | 0.16 | 24.4 | 0% |
| Temporal only | 25/100 (25%) | 18-34% | 0.9 | 0.24 | 1.1 | 16/360 | 0.0 | 0.59 | 14.9 | 0% |
| PROCTA (temporal + context) | 34/100 (34%) | 25-44% | 1.4 | 0.35 | 1.1 | 26/360 | 0.0 | 0.58 | 19.5 | 0% |

Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.

## Per category (cheaters caught / false alerts per exam / innocents flagged)

| category | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| easy | 22/25 caught, 2498.0 false, 80/80 innocents | 2/25 caught, 1.8 false, 7/80 innocents | 7/25 caught, 1.0 false, 3/80 innocents | 10/25 caught, 1.2 false, 6/80 innocents |
| lookalikes | 19/25 caught, 2641.0 false, 120/120 innocents | 2/25 caught, 2.2 false, 9/120 innocents | 7/25 caught, 0.8 false, 3/120 innocents | 10/25 caught, 1.8 false, 9/120 innocents |
| hard | 22/25 caught, 2584.2 false, 80/80 innocents | 2/25 caught, 2.0 false, 9/80 innocents | 4/25 caught, 1.0 false, 5/80 innocents | 4/25 caught, 1.0 false, 5/80 innocents |
| mixed | 20/25 caught, 2499.0 false, 80/80 innocents | 0/25 caught, 2.2 false, 8/80 innocents | 7/25 caught, 1.0 false, 5/80 innocents | 10/25 caught, 1.6 false, 6/80 innocents |

## Per cheating behaviour (caught / incidents)

| behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| phone_knees | 19/20 | 0/20 | 13/20 | 14/20 |
| phone_quick | 19/20 | 0/20 | 8/20 | 8/20 |
| cheat_sheet | 20/20 | 0/20 | 0/20 | 2/20 |
| peek_neighbour | 20/20 | 6/20 | 2/20 | 8/20 |
| paper_pass | 5/20 | 0/20 | 2/20 | 2/20 |

## Innocent students flagged, by what they did

| innocent behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| borrow_pen | 45 | 6 | 5 | 0 |
| calculator | 40 | 1 | 0 | 0 |
| calculator_lap | 25 | 0 | 1 | 1 |
| clock | 45 | 7 | 5 | 1 |
| glance | 25 | 0 | 0 | 0 |
| handover | 20 | 1 | 1 | 1 |
| hands_lap | 45 | 0 | 0 | 0 |
| nervous_looker | 70 | 11 | 0 | 22 |
| single_look | 45 | 7 | 4 | 1 |

## Where the false alerts come from

| cause | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| bystander | 5930 | 0 | 0 | 0 |
| cheater, wrong type/time | 6160 | 5 | 3 | 1 |
| innocent borrow_pen | 3657 | 6 | 5 | 0 |
| innocent calculator | 3573 | 1 | 0 | 0 |
| innocent calculator_lap | 2286 | 0 | 1 | 1 |
| innocent clock | 3492 | 7 | 5 | 1 |
| innocent glance | 2206 | 0 | 0 | 0 |
| innocent handover | 1811 | 1 | 1 | 1 |
| innocent hands_lap | 3920 | 0 | 0 | 0 |
| innocent nervous_looker | 6195 | 12 | 0 | 22 |
| innocent single_look | 3741 | 7 | 4 | 1 |
| normal movement: adjust_chair | 208 | 0 | 0 | 0 |
| normal movement: arrange_papers | 465 | 0 | 0 | 0 |
| normal movement: drink | 625 | 0 | 0 | 0 |
| normal movement: fix_clothes | 686 | 0 | 0 | 1 |
| normal movement: glance | 202 | 0 | 0 | 0 |
| normal movement: head_on_hand | 1385 | 0 | 0 | 0 |
| normal movement: lean_back | 304 | 0 | 0 | 0 |
| normal movement: look_up | 174 | 0 | 0 | 0 |
| normal movement: pen_pause | 328 | 0 | 0 | 0 |
| normal movement: posture_shift | 244 | 0 | 0 | 0 |
| normal movement: read_close | 709 | 0 | 0 | 0 |
| normal movement: rub_eyes | 503 | 0 | 0 | 0 |
| normal movement: scratch_head | 370 | 0 | 0 | 0 |
| normal movement: stretch | 480 | 1 | 0 | 0 |
| normal movement: think_up | 591 | 1 | 0 | 0 |
| normal movement: touch_face | 605 | 0 | 0 | 0 |
| normal movement: turn_page | 261 | 0 | 0 | 0 |

## Robot (identical for every rule)

* walked 59 m per exam on average; 92 investigations (8 confirmed, 84 rejected); 151 looks from the front
* blocked aisles met: 4 (re-routed: 4)

## What PROCTA saw: every candidate and its decision

22314 candidates in 80 exam minutes (278.9 per minute). A candidate is one run of raw detections of one student and one behaviour (gaps up to 1 s bridged). PROCTA picked up 91 (0.4%) and dismissed the rest:

| decision | candidates | share |
|---|---|---|
| picked up (alert) | 91 | 0.4% |
| dismissed: the exam context explains it | 10328 | 46.3% |
| dismissed: not repeated (single look / head down) | 55 | 0.2% |
| dismissed: too short | 10992 | 49.3% |
| dismissed: weak / unsteady detection | 848 | 3.8% |

By what the student was really doing:

| student was ... | candidates | picked up | dismissed | picked-up share |
|---|---|---|---|---|
| cheating (target) | 871 | 52 | 819 | 6.0% |
| look-alike behaviour (honest) | 1999 | 24 | 1975 | 1.2% |
| everyday movement (honest) | 6909 | 6 | 6903 | 0.1% |
| only writing (honest) | 12535 | 9 | 12526 | 0.1% |

Per behaviour (most candidates first):

| behaviour | candidates | picked up | context | not repeated | too short | weak |
|---|---|---|---|---|---|---|
| nothing: only writing | 12535 | 9 | 7050 | 7 | 5334 | 135 |
| lookalike: nervous_looker | 1405 | 22 | 597 | 0 | 769 | 17 |
| everyday: head_on_hand | 919 | 2 | 79 | 7 | 672 | 159 |
| everyday: fix_clothes | 616 | 1 | 92 | 5 | 457 | 61 |
| everyday: think_up | 552 | 0 | 51 | 4 | 420 | 77 |
| everyday: drink | 507 | 0 | 48 | 4 | 391 | 64 |
| everyday: rub_eyes | 454 | 1 | 59 | 3 | 339 | 52 |
| everyday: read_close | 423 | 0 | 182 | 0 | 202 | 39 |
| everyday: arrange_papers | 412 | 0 | 165 | 0 | 224 | 23 |
| everyday: touch_face | 407 | 0 | 37 | 0 | 305 | 65 |
| everyday: stretch | 403 | 0 | 145 | 2 | 242 | 14 |
| everyday: scratch_head | 364 | 0 | 154 | 0 | 198 | 12 |
| everyday: pen_pause | 337 | 1 | 191 | 0 | 134 | 11 |
| everyday: turn_page | 303 | 0 | 159 | 0 | 132 | 12 |
| everyday: lean_back | 287 | 0 | 206 | 0 | 77 | 4 |
| everyday: posture_shift | 256 | 0 | 185 | 0 | 65 | 6 |
| everyday: glance | 250 | 1 | 93 | 3 | 151 | 2 |
| cheating: phone_knees | 234 | 23 | 84 | 0 | 112 | 15 |
| cheating: cheat_sheet | 227 | 2 | 81 | 0 | 141 | 3 |
| everyday: adjust_chair | 225 | 0 | 134 | 0 | 87 | 4 |
| cheating: peek_neighbour | 220 | 13 | 80 | 2 | 122 | 3 |
| everyday: look_up | 194 | 0 | 130 | 1 | 59 | 4 |
| lookalike: calculator | 182 | 0 | 87 | 0 | 81 | 14 |
| cheating: phone_quick | 131 | 12 | 48 | 0 | 58 | 13 |
| lookalike: borrow_pen | 130 | 0 | 40 | 6 | 78 | 6 |
| lookalike: hands_lap | 112 | 0 | 55 | 0 | 48 | 9 |
| cheating: paper_pass | 59 | 2 | 21 | 3 | 28 | 5 |
| lookalike: calculator_lap | 48 | 1 | 28 | 0 | 9 | 10 |
| lookalike: single_look | 43 | 0 | 15 | 4 | 20 | 4 |
| lookalike: clock | 42 | 0 | 17 | 4 | 19 | 2 |
| lookalike: glance | 21 | 0 | 8 | 0 | 12 | 1 |
| lookalike: handover | 16 | 1 | 7 | 0 | 6 | 2 |

Per detected event type:

| event | candidates | picked up | context | not repeated | too short | weak |
|---|---|---|---|---|---|---|
| phone_in_hand | 12700 | 19 | 10322 | 0 | 1733 | 626 |
| looking_down | 6338 | 28 | 0 | 0 | 6142 | 168 |
| head_turned | 3258 | 41 | 4 | 55 | 3107 | 51 |
| material_exchange | 18 | 3 | 2 | 0 | 10 | 3 |
