# Experiment v5 results (a much busier exam): frame-level vs temporal vs PROCTA

Exams: 20 (seeds 201-220) (cast and exam length: docs/experiment.md) students per exam. The robot ran each exam ONCE; all three rules scored the same camera frames.

## Overall

| rule | cheaters caught | 95% CI | false alerts / exam | false alerts / min | alerts per caught cheater | innocents flagged | bystanders flagged / exam | precision | median delay (s) | chance hit |
|---|---|---|---|---|---|---|---|---|---|---|
| Frame-level (baseline) | 130/160 (81%) | 74-87% | 2526.6 | 631.64 | 19.8 | 420/420 | 0.2 | 0.05 | 6.8 | 58% |
| Ahmad & Refik peek rule | 1/160 (1%) | 0-3% | 2.5 | 0.61 | 1.0 | 35/420 | 0.0 | 0.02 | 28.2 | 0% |
| Temporal only | 26/160 (16%) | 11-23% | 1.4 | 0.34 | 1.2 | 22/420 | 0.0 | 0.53 | 22.7 | 0% |
| PROCTA (temporal + context) | 30/160 (19%) | 13-26% | 0.7 | 0.17 | 1.2 | 11/420 | 0.0 | 0.73 | 24.0 | 0% |

Chance hit: in this share of 20 s windows an honest student who only writes got a phone alert anyway. A rule with a high chance hit also 'catches' cheaters by accident, so its caught rate is inflated.

## Per category (cheaters caught / false alerts per exam / innocents flagged)

| category | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| easy | 35/40 caught, 2789.6 false, 105/105 innocents | 0/40 caught, 1.6 false, 6/105 innocents | 9/40 caught, 0.4 false, 2/105 innocents | 11/40 caught, 0.4 false, 2/105 innocents |
| lookalikes | 32/40 caught, 2463.8 false, 105/105 innocents | 1/40 caught, 4.2 false, 12/105 innocents | 7/40 caught, 2.2 false, 7/105 innocents | 8/40 caught, 1.0 false, 5/105 innocents |
| hard | 31/40 caught, 2439.4 false, 105/105 innocents | 0/40 caught, 2.0 false, 8/105 innocents | 5/40 caught, 1.2 false, 6/105 innocents | 5/40 caught, 0.8 false, 2/105 innocents |
| mixed | 32/40 caught, 2413.4 false, 105/105 innocents | 0/40 caught, 2.0 false, 9/105 innocents | 5/40 caught, 1.6 false, 7/105 innocents | 6/40 caught, 0.6 false, 2/105 innocents |

## Per cheating behaviour (caught / incidents)

| behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| phone_knees | 39/40 | 0/40 | 19/40 | 19/40 |
| phone_quick | 33/40 | 0/40 | 7/40 | 8/40 |
| cheat_sheet | 39/40 | 0/40 | 0/40 | 0/40 |
| peek_neighbour | 19/20 | 1/20 | 0/20 | 3/20 |
| paper_pass | 0/20 | 0/20 | 0/20 | 0/20 |

## Innocent students flagged, by what they did

| innocent behaviour | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| borrow_pen | 60 | 5 | 4 | 0 |
| calculator | 40 | 0 | 0 | 1 |
| calculator_lap | 40 | 0 | 0 | 0 |
| clock | 40 | 8 | 7 | 0 |
| glance | 40 | 1 | 0 | 0 |
| handover | 20 | 1 | 1 | 0 |
| hands_lap | 40 | 0 | 0 | 0 |
| nervous_looker | 80 | 7 | 0 | 8 |
| single_look | 60 | 13 | 10 | 2 |

## Where the false alerts come from

| cause | Frame-level (baseline) | Ahmad & Refik peek rule | Temporal only | PROCTA (temporal + context) |
|---|---|---|---|---|
| bystander | 213 | 0 | 0 | 0 |
| cheater, wrong type/time | 7974 | 11 | 5 | 1 |
| innocent borrow_pen | 4925 | 5 | 4 | 0 |
| innocent calculator | 3706 | 0 | 0 | 1 |
| innocent calculator_lap | 4162 | 0 | 0 | 0 |
| innocent clock | 3287 | 8 | 7 | 0 |
| innocent glance | 3121 | 1 | 0 | 0 |
| innocent handover | 1734 | 1 | 1 | 0 |
| innocent hands_lap | 3503 | 0 | 0 | 0 |
| innocent nervous_looker | 6532 | 8 | 0 | 9 |
| innocent single_look | 4641 | 14 | 10 | 2 |
| normal movement: adjust_chair | 220 | 0 | 0 | 0 |
| normal movement: arrange_papers | 476 | 0 | 0 | 0 |
| normal movement: drink | 522 | 1 | 0 | 0 |
| normal movement: fix_clothes | 438 | 0 | 0 | 0 |
| normal movement: glance | 182 | 0 | 0 | 0 |
| normal movement: head_on_hand | 827 | 0 | 0 | 0 |
| normal movement: lean_back | 191 | 0 | 0 | 0 |
| normal movement: look_up | 185 | 0 | 0 | 0 |
| normal movement: pen_pause | 372 | 0 | 0 | 0 |
| normal movement: posture_shift | 181 | 0 | 0 | 0 |
| normal movement: read_close | 768 | 0 | 0 | 0 |
| normal movement: rub_eyes | 436 | 0 | 0 | 0 |
| normal movement: scratch_head | 280 | 0 | 0 | 0 |
| normal movement: stretch | 427 | 0 | 0 | 1 |
| normal movement: think_up | 606 | 0 | 0 | 0 |
| normal movement: touch_face | 397 | 0 | 0 | 0 |
| normal movement: turn_page | 225 | 0 | 0 | 0 |

## Robot (identical for every rule)

* walked 62 m per exam on average; 98 investigations (9 confirmed, 89 rejected); 126 looks from the front
* blocked aisles met: 3 (re-routed: 3)

## What PROCTA saw: every candidate and its decision

21674 candidates in 80 exam minutes (270.9 per minute). A candidate is one run of raw detections of one student and one behaviour (gaps up to 1 s bridged). PROCTA picked up 107 (0.5%) and dismissed the rest:

| decision | candidates | share |
|---|---|---|
| picked up (alert) | 107 | 0.5% |
| dismissed: the exam context explains it | 10070 | 46.5% |
| dismissed: not repeated (single look / head down) | 67 | 0.3% |
| dismissed: too short | 9880 | 45.6% |
| dismissed: weak / unsteady detection | 1550 | 7.2% |

By what the student was really doing:

| student was ... | candidates | picked up | dismissed | picked-up share |
|---|---|---|---|---|
| cheating (target) | 1237 | 65 | 1172 | 5.3% |
| look-alike behaviour (honest) | 2154 | 14 | 2140 | 0.6% |
| everyday movement (honest) | 8079 | 18 | 8061 | 0.2% |
| only writing (honest) | 10204 | 10 | 10194 | 0.1% |

Per behaviour (most candidates first):

| behaviour | candidates | picked up | context | not repeated | too short | weak |
|---|---|---|---|---|---|---|
| nothing: only writing | 10204 | 10 | 5960 | 3 | 4009 | 222 |
| lookalike: nervous_looker | 1199 | 13 | 547 | 0 | 610 | 29 |
| everyday: head_on_hand | 1022 | 2 | 83 | 7 | 663 | 267 |
| everyday: think_up | 677 | 2 | 84 | 9 | 415 | 167 |
| everyday: fix_clothes | 580 | 1 | 89 | 0 | 385 | 105 |
| everyday: touch_face | 566 | 1 | 72 | 3 | 351 | 139 |
| everyday: read_close | 564 | 1 | 250 | 0 | 264 | 49 |
| everyday: drink | 536 | 0 | 72 | 3 | 327 | 134 |
| everyday: stretch | 494 | 2 | 206 | 4 | 264 | 18 |
| everyday: rub_eyes | 463 | 1 | 65 | 6 | 277 | 114 |
| everyday: pen_pause | 462 | 1 | 268 | 0 | 180 | 13 |
| everyday: arrange_papers | 458 | 2 | 193 | 0 | 239 | 24 |
| cheating: phone_knees | 426 | 45 | 138 | 0 | 198 | 45 |
| cheating: cheat_sheet | 410 | 1 | 127 | 0 | 267 | 15 |
| everyday: lean_back | 385 | 1 | 288 | 0 | 82 | 14 |
| everyday: scratch_head | 376 | 1 | 179 | 4 | 171 | 21 |
| everyday: glance | 326 | 2 | 137 | 2 | 175 | 10 |
| everyday: posture_shift | 323 | 0 | 220 | 0 | 90 | 13 |
| everyday: turn_page | 320 | 0 | 169 | 0 | 140 | 11 |
| everyday: adjust_chair | 301 | 0 | 178 | 0 | 108 | 15 |
| lookalike: borrow_pen | 232 | 0 | 85 | 8 | 127 | 12 |
| everyday: look_up | 226 | 1 | 157 | 0 | 57 | 11 |
| cheating: phone_quick | 212 | 16 | 83 | 0 | 90 | 23 |
| lookalike: calculator | 169 | 0 | 90 | 0 | 66 | 13 |
| lookalike: calculator_lap | 154 | 0 | 75 | 0 | 48 | 31 |
| lookalike: hands_lap | 150 | 0 | 66 | 0 | 71 | 13 |
| cheating: peek_neighbour | 148 | 3 | 52 | 0 | 90 | 3 |
| lookalike: clock | 83 | 0 | 44 | 5 | 28 | 6 |
| lookalike: single_look | 82 | 1 | 34 | 10 | 31 | 6 |
| lookalike: glance | 58 | 0 | 20 | 0 | 35 | 3 |
| cheating: paper_pass | 41 | 0 | 24 | 2 | 11 | 4 |
| lookalike: handover | 27 | 0 | 15 | 1 | 11 | 0 |

Per detected event type:

| event | candidates | picked up | context | not repeated | too short | weak |
|---|---|---|---|---|---|---|
| phone_in_hand | 12532 | 43 | 10054 | 0 | 1133 | 1302 |
| looking_down | 5735 | 46 | 0 | 0 | 5497 | 192 |
| head_turned | 3376 | 18 | 10 | 67 | 3228 | 53 |
| material_exchange | 31 | 0 | 6 | 0 | 22 | 3 |
