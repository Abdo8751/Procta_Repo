# Experiment v4 results (realistic students): frame-level vs temporal vs PROCTA (tuning exams)

Exams: 4 (seeds 1-4) (cast and exam length: docs/experiment.md) students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.

## Overall

| rule | cheaters caught | 95% CI | false alerts / exam | false alerts / min | alerts per caught cheater | innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |
|---|---|---|---|---|---|---|---|---|---|---|
| Frame-level (baseline) | 19/20 (95%) | 76-99% | 2783.2 | 695.81 | 20.4 | 72/72 | 5.8 | 0.03 | 3.0 | 65% |
| Ahmad & Refik peek rule | 3/20 (15%) | 5-36% | 2.0 | 0.50 | 1.0 | 6/72 | 0.0 | 0.27 | 31.4 | 0% |
| Temporal only | 6/20 (30%) | 15-52% | 1.2 | 0.31 | 1.0 | 4/72 | 0.0 | 0.55 | 18.6 | 0% |
| PROCTA (temporal + context) | 6/20 (30%) | 15-52% | 0.8 | 0.19 | 1.2 | 2/72 | 0.0 | 0.70 | 25.6 | 0% |

Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.

## Per category (cheaters caught / false alerts per exam / innocents flagged)

| category | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| easy | 4/5 caught, 2489.0 false, 16/16 innocents | 1/5 caught, 4.0 false, 3/16 innocents | 3/5 caught, 3.0 false, 2/16 innocents | 2/5 caught, 1.0 false, 1/16 innocents |
| lookalikes | 5/5 caught, 2711.0 false, 24/24 innocents | 0/5 caught, 1.0 false, 0/24 innocents | 0/5 caught, 0.0 false, 0/24 innocents | 0/5 caught, 0.0 false, 0/24 innocents |
| hard | 5/5 caught, 2985.0 false, 16/16 innocents | 1/5 caught, 2.0 false, 2/16 innocents | 2/5 caught, 2.0 false, 2/16 innocents | 2/5 caught, 0.0 false, 0/16 innocents |
| mixed | 5/5 caught, 2948.0 false, 16/16 innocents | 1/5 caught, 1.0 false, 1/16 innocents | 1/5 caught, 0.0 false, 0/16 innocents | 2/5 caught, 2.0 false, 1/16 innocents |

## Per cheating behaviour (caught / incidents)

| behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| phone_knees | 4/4 | 0/4 | 2/4 | 2/4 |
| phone_quick | 4/4 | 0/4 | 2/4 | 0/4 |
| cheat_sheet | 4/4 | 2/4 | 1/4 | 1/4 |
| peek_neighbour | 3/4 | 1/4 | 0/4 | 2/4 |
| paper_pass | 4/4 | 0/4 | 1/4 | 1/4 |

## Innocent students flagged, by what they did

| innocent behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| borrow_pen | 9 | 0 | 0 | 0 |
| calculator | 8 | 1 | 1 | 0 |
| calculator_lap | 5 | 0 | 0 | 0 |
| clock | 9 | 1 | 1 | 0 |
| glance | 5 | 0 | 0 | 0 |
| handover | 4 | 1 | 1 | 0 |
| hands_lap | 9 | 0 | 0 | 0 |
| nervous_looker | 14 | 2 | 0 | 2 |
| single_look | 9 | 1 | 1 | 0 |

## Where the false alerts come from

| cause | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| bystander | 1265 | 0 | 0 | 0 |
| cheater, wrong type/time | 1529 | 2 | 1 | 1 |
| innocent borrow_pen | 816 | 0 | 0 | 0 |
| innocent calculator | 843 | 1 | 1 | 0 |
| innocent calculator_lap | 370 | 0 | 0 | 0 |
| innocent clock | 1025 | 1 | 1 | 0 |
| innocent glance | 462 | 0 | 0 | 0 |
| innocent handover | 313 | 1 | 1 | 0 |
| innocent hands_lap | 925 | 0 | 0 | 0 |
| innocent nervous_looker | 990 | 2 | 0 | 2 |
| innocent single_look | 746 | 1 | 1 | 0 |
| normal movement: adjust_chair | 18 | 0 | 0 | 0 |
| normal movement: arrange_papers | 80 | 0 | 0 | 0 |
| normal movement: drink | 47 | 0 | 0 | 0 |
| normal movement: fix_clothes | 161 | 0 | 0 | 0 |
| normal movement: glance | 80 | 0 | 0 | 0 |
| normal movement: head_on_hand | 319 | 0 | 0 | 0 |
| normal movement: lean_back | 128 | 0 | 0 | 0 |
| normal movement: look_up | 53 | 0 | 0 | 0 |
| normal movement: pen_pause | 59 | 0 | 0 | 0 |
| normal movement: posture_shift | 75 | 0 | 0 | 0 |
| normal movement: read_close | 154 | 0 | 0 | 0 |
| normal movement: rub_eyes | 93 | 0 | 0 | 0 |
| normal movement: scratch_head | 71 | 0 | 0 | 0 |
| normal movement: stretch | 142 | 0 | 0 | 0 |
| normal movement: think_up | 190 | 0 | 0 | 0 |
| normal movement: touch_face | 136 | 0 | 0 | 0 |
| normal movement: turn_page | 43 | 0 | 0 | 0 |

## Robot (identical for every rule)

* walked 49 m per exam on average; 16 investigations (1 confirmed, 15 rejected); 29 looks from the front
* blocked aisles met: 0 (re-routed: 0)

## What PROCTA saw: every candidate and its decision

4808 candidates in 16 exam minutes (300.5 per minute). A candidate is one run of raw detections of one student and one behaviour (gaps up to 1 s bridged). PROCTA picked up 12 (0.2%) and dismissed the rest:

| decision | candidates | share |
|---|---|---|
| picked up (alert) | 12 | 0.2% |
| dismissed: the exam context explains it | 2250 | 46.8% |
| dismissed: not repeated (single look / head down) | 23 | 0.5% |
| dismissed: too short | 2294 | 47.7% |
| dismissed: weak / unsteady detection | 229 | 4.8% |

By what the student was really doing:

| student was ... | candidates | picked up | dismissed | picked-up share |
|---|---|---|---|---|
| cheating (target) | 202 | 10 | 192 | 5.0% |
| look-alike behaviour (honest) | 293 | 2 | 291 | 0.7% |
| everyday movement (honest) | 1558 | 0 | 1558 | 0.0% |
| only writing (honest) | 2755 | 0 | 2755 | 0.0% |

Per behaviour (most candidates first):

| behaviour | candidates | picked up | context | not repeated | too short | weak |
|---|---|---|---|---|---|---|
| nothing: only writing | 2755 | 0 | 1551 | 2 | 1157 | 45 |
| everyday: head_on_hand | 209 | 0 | 17 | 1 | 153 | 38 |
| lookalike: nervous_looker | 179 | 2 | 91 | 0 | 86 | 0 |
| everyday: think_up | 150 | 0 | 16 | 1 | 115 | 18 |
| everyday: fix_clothes | 120 | 0 | 19 | 1 | 85 | 15 |
| everyday: read_close | 108 | 0 | 41 | 0 | 49 | 18 |
| everyday: rub_eyes | 103 | 0 | 10 | 0 | 81 | 12 |
| everyday: touch_face | 98 | 0 | 9 | 0 | 70 | 19 |
| everyday: lean_back | 96 | 0 | 71 | 0 | 20 | 5 |
| everyday: drink | 93 | 0 | 8 | 0 | 76 | 9 |
| everyday: stretch | 86 | 0 | 34 | 1 | 42 | 9 |
| everyday: arrange_papers | 81 | 0 | 33 | 0 | 40 | 8 |
| everyday: turn_page | 71 | 0 | 33 | 0 | 38 | 0 |
| everyday: scratch_head | 65 | 0 | 36 | 0 | 28 | 1 |
| everyday: glance | 63 | 0 | 26 | 1 | 34 | 2 |
| everyday: posture_shift | 62 | 0 | 42 | 0 | 19 | 1 |
| everyday: pen_pause | 56 | 0 | 23 | 0 | 31 | 2 |
| cheating: cheat_sheet | 54 | 1 | 22 | 6 | 21 | 4 |
| everyday: look_up | 53 | 0 | 32 | 0 | 19 | 2 |
| lookalike: calculator | 51 | 0 | 28 | 0 | 21 | 2 |
| cheating: phone_knees | 49 | 6 | 22 | 0 | 15 | 6 |
| cheating: peek_neighbour | 45 | 2 | 8 | 0 | 34 | 1 |
| everyday: adjust_chair | 44 | 0 | 29 | 2 | 13 | 0 |
| cheating: paper_pass | 29 | 1 | 11 | 1 | 12 | 4 |
| cheating: phone_quick | 25 | 0 | 12 | 3 | 9 | 1 |
| lookalike: borrow_pen | 19 | 0 | 8 | 1 | 10 | 0 |
| lookalike: hands_lap | 16 | 0 | 7 | 0 | 5 | 4 |
| lookalike: single_look | 12 | 0 | 4 | 1 | 5 | 2 |
| lookalike: glance | 6 | 0 | 3 | 0 | 3 | 0 |
| lookalike: clock | 4 | 0 | 2 | 1 | 1 | 0 |
| lookalike: calculator_lap | 3 | 0 | 0 | 0 | 2 | 1 |
| lookalike: handover | 3 | 0 | 2 | 1 | 0 | 0 |

Per detected event type:

| event | candidates | picked up | context | not repeated | too short | weak |
|---|---|---|---|---|---|---|
| phone_in_hand | 2749 | 1 | 2250 | 0 | 364 | 134 |
| looking_down | 1368 | 4 | 0 | 13 | 1273 | 78 |
| head_turned | 685 | 6 | 0 | 10 | 654 | 15 |
| material_exchange | 6 | 1 | 0 | 0 | 3 | 2 |
