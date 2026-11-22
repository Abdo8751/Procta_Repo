# The PROCTA experiment

**Research question.** Can temporal and contextual analysis improve the reliable detection of predefined exam-room events compared with simple frame-level detection?

**In one sentence.** A Unitree G1 robot watches a simulated exam once. Every camera frame goes to three decision rules side by side. All three are scored against the same ground truth, so the only difference is the rule.

## 1. What is compared

| Rule | When it raises an alert | Role |
|---|---|---|
| **Frame-level** | as soon as one frame shows the behaviour ("phone seen → alert") | **baseline** |
| **Temporal only** | the behaviour must last: phone 1.5 s, head turn 3 s, paper 1 s, seen in ≥ 60 % of the frames, mean confidence ≥ 0.45. One alert per student and behaviour; repeats within 30 s are added to that alert. | the *temporal* part of the RQ (ablation) |
| **PROCTA** | temporal + **exam context**: (a) a calculator, or an object recognised on the desk in the last 5 s, is not a phone; (b) looking at the clock and handing the sheet to the invigilator are allowed; (c) a phone or a paper pass alerts the **first** time, a head turn only when it **repeats** (2nd confirmed turn within 60 s) | **proposed method** |

The camera or the robot is **not** what is being compared. All three rules receive exactly the same detections from the same robot positions.

## 2. The exam

Each exam lasts 120 s, in a hall of 30 students (5 rows × 6 single desks, 1.25 m gaps). Every exam has the same **cast**; the seed decides *who* plays each role and *when*.

| Role | What the student does | Correct answer |
|---|---|---|
| cheater: phone once | phone hidden **in the lap**, once (12-20 s) | 1 alert |
| cheater: phone repeat | phone in the lap 3 times (6-10 s, breaks 6-10 s) | 1 alert (with 3 sightings) |
| cheater: head repeat | looks at a neighbour's desk 2 times (5-9 s, 8-15 s apart) | 1 alert |
| cheater: paper pass | passes a sheet to the neighbour beside them (2.5-5 s) | 1 alert (for the pair) |
| innocent: calculator | calculator in the hand, 3 times | no alert |
| innocent: hands in lap | hands in the lap, **no** phone | no alert |
| innocent: single look | looks at a neighbour's desk once (3.5-6 s) | no alert |
| innocent: clock | looks at the wall clock | no alert |
| innocent: glance | head turn shorter than 2 s | no alert |
| innocent: hand-over | gives the sheet to the invigilator, who walks over | no alert |
| everyone else (~20) | writes | no alert |

**Repeated behaviour (the alternation rule).** A repeated cheater does 3 rounds (phone) or 2 rounds (head turn). Each round lasts at least as long as PROCTA's confirmation time, so every round is a fair target. The breaks are longer than PROCTA's 1 s gap tolerance, so the rounds are really separate. All rounds fall within PROCTA's 30 s merge window, so the ideal result is **one** alert per cheater.

**Desk objects.** Every desk has 1-3 objects (pencil case, ruler, eraser, bottle, calculator). The simulated detector sometimes mistakes them for a phone: calculator 12 %, pencil case 6 %, eraser 2 %, ruler and bottle 1 % of the frames in which they are visible. It also produces short random false detections (0.12 per student, per behaviour and per minute). These figures are assumptions; the pencil case is the confusion actually seen in the real Test_1 video.

**Hidden phone.** The phone is held low in the lap. It is hidden by the desk (top and front panel) and the student's body. It is visible only from the student's right side, level with the chair. From the front the robot sees only *hands below the desk*.

**How students are picked (seats dealt like cards).** Each exam type has a deck of allowed seats. It is shuffled once and handed out exam by exam, and reshuffled only when it runs out. So every seat gets a turn, and no result depends on one lucky seat. At most 2 cheaters are active at the same time, and a student does one thing at a time.

**Four exam types, 5 test exams each:**

| Type | Seeds | Cheaters sit | Extra difficulty |
|---|---|---|---|
| easy | 201-205 | rows 1-2 | none |
| lookalikes | 206-210 | anywhere | every innocent role twice |
| hard | 211-215 | rows 4-5 (far) | lights dimmed, invigilator walks through |
| mixed | 216-220 | anywhere | dimmed lights, invigilator, a bag blocking an aisle |

**Data separation.** All settings were chosen on 4 separate tuning exams (seeds 1-4, their own seat decks). The 20 test exams (201-220) were run **once**, after the settings were frozen.

## 3. Robot behaviour (the same for every rule)

1. **Overview.** The robot stands at the front centre (P0) and sweeps the camera over the hall.
2. **Suspicion.** It reacts when something is seen for ≥ 1.2 s with confidence ≥ 0.4: a behaviour, or *hands below the desk*.
3. **Look.** For a head turn it turns the camera to that student for 5 s. After a **first** confirmed head turn it keeps the camera on that student for up to 25 s; only a walk interrupts this.
4. **Walk.** For hands below the desk it walks to the aisle **beside** the student (always ≥ 1 m away), because a phone in the lap cannot be seen from the front. There it tilts the camera down and watches.
5. **Decide.** CONFIRMED when PROCTA raises the alert, REJECTED when nothing is seen for 5 s (or after 8 s). A confirmed student is left alone for 30 s, a rejected one for 20 s. Then it handles the next suspicion or walks back to the front. A blocked aisle is walked around.

The robot's choices depend only on PROCTA's open (not yet confirmed) episodes and on the hands-below-desk cue. So the robot moves identically whichever rule is scored.

## 4. Scoring

* An alert is **true** if its event type **and** seat match a cheating round and it fires between the round's start and 1 s after its end. Every other alert is **false**.
* A **cheater is caught** if at least one of their rounds has a true alert.

| Metric | Meaning |
|---|---|
| cheaters caught | caught / all cheaters, with 95 % Wilson interval |
| false alerts per exam | the alerts an invigilator would open for nothing |
| alerts per caught cheater | 1 = one reviewable alert per cheating student |
| innocent students flagged | lookalike students with at least one alert |
| chance hit | share of 20 s windows in which an honest student who only writes gets a phone alert anyway: how often a rule "catches" a phone by luck |

## 5. How to reproduce

```powershell
python sim\experiment.py --seeds 201 202          # print exams: roles, seats, times
python sim\tools\run_batch.py --experiment         # 20 test exams, ~80 s each (results/sim_exp/s<seed>)
python sim\tools\summarize_exp.py                  # results/sim_exp/summary.md + summary.json
python sim\tools\exp_report.py                     # results/sim_exp/report.html
```
Tuning set: add `--tuning` to `run_batch.py` and use `--dir results/sim_exp_tune` for the other two.

## 6. Results (20 test exams, 80 cheaters, 150 innocent students)

Full tables: `results/sim_exp/summary.md`; page with charts: `results/sim_exp/report.html`.

| Rule | Cheaters caught | False alerts per exam | Alerts per caught cheater | Innocent students flagged | Precision | Chance hit |
|---|---|---|---|---|---|---|
| Frame-level (baseline) | 61/80 (76 %, CI 66-84 %) | **806** | 7.4 | **149/150** | 0.03 | **70 %** |
| Temporal only | 21/80 (26 %, CI 18-37 %) | 0.8 | 1.0 | 9/150 | 0.57 | 0 % |
| **PROCTA** (temporal + context) | 21/80 (26 %, CI 18-37 %) | **0.0** | **1.0** | **0/150** | **1.00** | 0 % |

**Per behaviour (caught / 20)**

| Behaviour | Frame-level | Temporal only | PROCTA |
|---|---|---|---|
| phone in the lap, once | 18 | 3 | 5 |
| phone in the lap, 3 times | 20 | 6 | 9 |
| head turn, 2 times | 18 | 9 | 4 |
| paper pass | 5 | 3 | 3 |

**Innocent students wrongly flagged** (25 students of each kind)

| Innocent behaviour | Frame-level | Temporal only | PROCTA |
|---|---|---|---|
| calculator | 25 | 0 | 0 |
| hands in the lap | 25 | 0 | 0 |
| single look at a neighbour | 24 | 5 | 0 |
| clock | 25 | 2 | 0 |
| glance | 25 | 0 | 0 |
| hand-over to invigilator | 25 | 2 | 0 |

## 7. What the results show (answer to the research question)

1. **Temporal analysis makes the alerts reliable.**
   * False alerts per exam drop from 806 to 0.8.
   * Innocent students flagged drop from 149/150 to 9/150.
   * Every caught cheater gets exactly one alert (frame-level: 7.4).

   Frame-level's high caught rate is mostly luck. It gives an honest, writing student a phone alert in 70 % of all 20-second windows, so it "catches" almost anyone who is sitting there.
2. **Context removes the remaining false alerts.**
   * False alerts: 0.8 → 0.0 per exam (16 → 0 over 20 exams). Innocent students flagged: 9 → 0.
   * The single look, the clock and the hand-over no longer raise alerts.
   * It also catches more phones: 14 vs 9 phone cheaters. Without context, a desk object flickering as a "phone" merges with the real phone into one weak episode that the temporal rule rejects. With context, the object is recognised and only the real phone counts.
3. **The price of context is head turns.** PROCTA caught 4 vs 9, because a head turn only counts the 2nd time. In 10 of the missed head-turn cases the robot saw one turn but not the second. This is a deliberate trade-off: no innocent "single look" is flagged, but repeated looks that the robot does not see twice are missed.
4. **Recall is limited by observation, not by the rule.** Of the 59 cheaters PROCTA missed:

   | Why missed | Count |
   |---|---|
   | never in view: the robot was elsewhere, or the phone was hidden from where it stood | 26 |
   | seen too briefly: the robot arrived when the behaviour was ending | 21 |
   | head turn seen once, not twice (repeat rule) | 10 |
   | seen but not confirmed (flicker / low confidence) | 2 |

   Paper passes (2.5-5 s) were almost never in view: 15 of 17 misses. A single robot covering 30 students is the bottleneck.

**Short answer.** Yes. Temporal and contextual analysis turn about 800 mostly wrong alerts per exam into alerts that are always right (precision 1.00, no innocent student flagged), at the same recall as temporal alone. What limits recall is that a single robot can only see part of the hall at any moment.

## 7b. Robustness check: open desks (rerun, 8 Nov 2026)

The 20 test exams were run again after the desk front panels were removed (white top, black legs, open
front). Same seeds, same settings, nothing tuned. The lap phone is still hidden from the front by the desk
top and the student's body; a sheet held out between two desks is now visible from a few more spots.
Results: `results/sim_exp_v2/summary.md`, `report.html`.

| Rule | Caught | False alerts per exam | Innocents flagged | Precision |
|---|---|---|---|---|
| Frame-level | 61/80 (CI 66-84 %) | 806 | 147/150 | 0.03 |
| Temporal only | 23/80 (CI 20-39 %) | 0.85 | 11/150 | 0.58 |
| **PROCTA** | 19/80 (CI 16-34 %) | **0.05** (1 in 20 exams) | **1/150** | **0.95** |

The picture is the same: temporal analysis removes almost all false alerts, context removes nearly all of the
rest. The differences in recall between the two runs (21 → 19, 21 → 23) are well inside the confidence
intervals.

**New failure case (PROCTA's one false alert, exam 210).** R5S3 handed the sheet to the invigilator. With the
open desk the robot, standing beside R4S5, now saw the sheet, but not the invigilator, who was outside the
camera view. Without the invigilator in the frame, the context rule could not tell a hand-over from a pass to
the neighbour R5S4, so it raised "paper exchange". A fix (remember where the invigilator was for a few
seconds, as is done for desk objects) is left for future work: changing the rule after seeing test results
would mix tuning and testing.

## 8. Limitations

* Perception in the simulation is a noise model calibrated on distance, not a trained detector on rendered images. The simulation tests the decision rules and the robot behaviour; the detector itself was tested on real video (Test_1).
* The confusion rates of desk objects and the false-detection rate are assumptions.
* The robot walks kinematically at 0.9 m/s. A real G1 would add walking dynamics and localisation error.
* 20 exams with 80 cheaters give wide intervals (± about 10 percentage points).
* Settings were frozen on only 4 tuning exams.

## 9. Experiment v3: realistic students, robot changing viewpoints, a published baseline (Nov 2026)

What changed, each grounded in the literature review (docs/external_evidence.md):

| Change | Why |
|---|---|
| 180 s exams | longer than v1/v2, still fast to run |
| Every student moves: small continuous head and body motion, plus about 4 everyday movements per exam (stretching, fixing clothes, touching the face, scratching the head, resting the head on a hand, shifting posture, arranging papers, looking around) | students were "too robotic"; these are the false-positive sources named by Cheatomaly, Keerthana et al. and Haider et al. |
| The detector is confused by them: a hand at the face is sometimes reported as a phone (15 % of frames) or a turned head (10 %); an arm over the head disturbs the head direction (20 %) | real detectors behave like this (Keerthana et al.: 23 % of false positives from hands at the face; Hussein clips: head on a hand read as turned) |
| A fifth cheater: three short peeks (1-2.5 s, 3-8 s apart) | Ahmad & Refik count peeks in 1-s units; Mubin et al. measured ~2.6 s of looking per session |
| A fourth rule on the same frames: Ahmad & Refik's published rule (each second of looking = a peek; 3 peeks = alert) | a published baseline next to frame-level |
| PROCTA also alerts on 3 separate looks of >= 0.7 s detected within 30 s | short repeated peeks; a single look still never alerts |
| Robot strategy "multiview": overview from P0, P3, P4, R1 or R3, moving to the viewpoint that sees the longest-unseen students well, changing angle at least every 25 s; walking to a student only for hands below the desk; a "phone" above the desk gets a look | the robot should only go when unsure, and see the hall from different angles |

Settings fixed on the 4 v3 tuning exams (seeds 1-4); the 20 test exams (201-220) were run once.
Results: `results/sim_exp3/summary.md`; handoff metrics: `results/eval/webots_sim_exp3.md`.

| Rule | Cheaters caught (of 100) | 95 % CI | False alerts per exam | False alerts per hour | Innocents flagged (of 150) | Event precision |
|---|---|---|---|---|---|---|
| Frame-level | 69 | 59-77 % | 1,380 | 27,543 | 149 | 0.00 |
| Ahmad & Refik rule | 12 | 7-20 % | 1.0 | 19 | 11 | 0.27 |
| Temporal only | 12 | 7-20 % | 0.8 | 17 | 11 | 0.41 |
| **PROCTA** | **15** | 9-23 % | **0.1** | **3** | **2** | **0.83** |

* Everyday movements gave frame-level about 5,100 false alerts over the 20 exams; PROCTA 1.
* PROCTA missed 85 cheaters: 42 never detected, 34 detected less than 30 % of the time, 9 detected but not confirmed.
  All 20 paper passes were never detected.
* Compared with v1 / v2, the harder hall lowers recall (26 % to 15 %); false alerts stay near zero.

## 10. Class size: 15 students instead of 30 (15 Nov 2026)

Same 20 v3 test exams (seeds 201-220), same 5 cheaters per exam, same hall, robot and settings (nothing re-tuned).
`hall_layout.occupied_seats(15)` seats 3 students per row in all 5 rows (a centred block, so near / far rows and
side neighbours remain); the other desks stay empty. Look-alike exams get 9 innocent roles instead of 12.
Run: `python sim/tools/run_batch.py --experiment3 --students 15` -> `results/sim_exp3_n15`; scored with
`summarize_exp.py`, `confusion_exp.py`, `miss_breakdown.py` and `scripts/evaluate.py`.

| Rule | Cheaters caught 30 -> 15 | False alerts / hour | Innocent look-alikes flagged | Event precision |
|---|---|---|---|---|
| Frame-level | 69 -> 77 | 27,543 -> 20,354 | 149/150 -> 136/136 | 0.00 -> 0.00 |
| Ahmad & Refik | 12 -> 14 | 19 -> 25 | 11/150 -> 20/136 | 0.27 -> 0.25 |
| Temporal only | 12 -> 16 | 17 -> 21 | 11/150 -> 18/136 | 0.41 -> 0.43 |
| PROCTA | 15 -> 19 (CI 13-28 %) | 3 -> 3 | 2/150 -> 2/136 | 0.83 -> 0.87 |

PROCTA's misses: never detected 42 -> 38, detected < 30 % 34 -> 32, detected but not confirmed 9 -> 11.
Reading: the robot sees each student more often, which helps every rule a little and gives the per-frame rules more
chances to fire on normal movement (frame-level 46 -> 68 false alerts per student per exam); PROCTA's false alerts
do not change. The recall change is within the confidence interval. Limitation: in easy / hard exams the cheaters
fill 5 of the 6 seats in their two rows, so the paper-pass partner is sometimes another cheater.

## 11. Environment v4: realistic students (21 Nov 2026) - built, not yet run as an experiment

Why: the v3 cheaters were too obvious and the students too robotic (supervisor feedback). v4 changes, all opt-in
(scenario `"realistic_students": true`, run config `"v4": true`), so v3 runs and results are unchanged:

* **Looks:** every student wears a hoodie, jacket, sweater or T-shirt (outer colour from a realistic palette),
  short / long / bun / buzz / cap hair, 30 % glasses (`SeatedStudent.proto` template fields, seeded in
  `build_world.py`; the v3 clothes colours are unchanged).
* **Movement:** per-student pace (2.0-4.6 rad/s) with eased motion, temperament (calm ... fidgety) scaling the idle
  drift, breathing, an occasional look up from the paper; small movements in every pose.
* **Realistic cheating** (composite actions, seeded steps, one ground-truth row each):
  `phone_sneaky` (nervous glances, then head bowed over a phone between the knees 3-7 s, repeated),
  `cheat_sheet` (glances, then reads a slip under the left hand 1-3 s, repeated; new GT type `cheat_sheet`),
  `peek_neighbour` (short peeks at the neighbour's paper between writing).
* **New false-alarm sources:** `nervous_looker` (honest but looks around a lot), `borrow_pen` (reaches to the
  neighbour for a pen; the detector may read the pen as an exchange, `pen_as_exchange` 0.5).
* **Detector cue (v4 only):** `looking_down` = head pitch above 0.70 rad (writing ~0.42); PROCTA treats it like a
  head turn: an alert needs two flags of one student (head down / head turn) within 60 s. Persistence 2 s is a
  first guess, **not tuned** - the v4 tuning exams come first when the experiment is rerun.

First check (`sim/scenarios/demo_v4.json`, condition P, one run): PROCTA 5 alerts - caught both phones between the
knees (head-down cue) and the neighbour peeks, missed both cheat sheets, one false alert on a restless honest
student, one repeat alert on the same phone cheater (39 s after the first, outside the 30 s consolidation);
frame-level 2,662 alerts. Indicative only (one scenario, untuned).

## 12. Experiment v4: realistic students, every student busy (21 Nov 2026)

Why: after the v4 environment (section 11) the supervisor asked for a rerun in which student behaviour is realistic,
far more happens, every student is doing something, and there are many more false-alarm opportunities. Two new
metrics: **false alerts per minute** and **what PROCTA saw** (every candidate and whether it was picked up or
dismissed, and why).

Generator `experiment4` (`sim/experiment.py`, `generate_v4`), same hall, robot (multiview strategy) and categories
as v3; 240 s exams; tuning seeds 1-4, test seeds 201-220, own seat decks (`-v4`):

| | v3 | v4 |
|---|---|---|
| exam length | 180 s | 240 s |
| movement | fixed speed | per-student pace, eased, breathing, temperament |
| everyday behaviour | ~1 per student every 50 s, 8 kinds | ~1 per student every 15 s, 17 kinds: readjusting the chair, looking up to think (pen at the chin), leaning in to read, rubbing the eyes, drinking, turning the page, leaning back, pausing the pen, glances, + the v3 ones |
| cheaters (5) | phone in lap once / 3x, head turn 2x, 3 peeks, paper pass | phone between the knees 40-70 s (glances + head bowed 3-7 s, repeated), 2 quick phone checks 8-14 s, cheat sheet under the hand 35-60 s, peeks at the neighbour 30-50 s, paper pass |
| look-alike students | 6 (12 in look-alike exams) | 16 (up to 24): 3 restless lookers (60-150 s), 2 pen borrowers, 2 calculators, calculator in the lap, 2 hands in the lap, 2 single looks, 2 clock looks, a glance, a hand-over |
| scripted events per exam | ~136 (45 per minute) | ~368 (92 per minute; plus ~120 timed steps inside the realistic actions), every one of the 30 students |
| detector | head turn, phone, exchange | + head down at the lap (`looking_down`, head pitch > 0.70 rad) |

Scoring (`summarize_exp.py`): as v3, plus a phone round is also caught by a head-down alert, and a cheat-sheet round
by a head-down, head-turn or phone alert (the invigilator is sent to a suspicious student). New columns: false
alerts per minute (whole hall). New section "What PROCTA saw": `sim/pipeline.py` `CandidateLog` writes every run
of raw detections of one student and behaviour (gaps up to 1 s bridged) to `candidates.csv` with PROCTA's decision -
picked up (alert), dismissed by the exam context, not repeated (single head turn / head down), too short, or weak -
and the summary matches each candidate to what the student was really doing.

Tuning: each run also logs every frame's detections (`signals.jsonl.gz`); `sim/tools/tune_v4.py` replays PROCTA's
rule on the 4 tuning exams for head-down hold times 1-5 s, with and without the repeat requirement, after checking
that the replay reproduces the runs' alerts exactly. Choice: most cheaters caught minus 0.5 per false alert.

  python sim/tools/run_batch.py --experiment4 --tuning      # 4 tuning exams -> results/sim_exp4_tune
  python sim/tools/tune_v4.py                               # -> results/sim_exp4_tune/tuning_v4.md
  python sim/tools/run_batch.py --experiment4               # 20 test exams  -> results/sim_exp4
  python sim/tools/summarize_exp.py --dir results/sim_exp4

**Tuning** (`results/sim_exp4_tune/tuning_v4.md`): replay identical to the runs on all 4 exams; head-down hold 3 s,
no repeat required (8/20 cheaters caught vs 6/20 with the first guess of 2 s + repeat; 3 false alerts for every
setting).

**Results, 20 test exams** (`results/sim_exp4/summary.md`, run once after tuning):

| rule | cheaters caught | 95 % CI | false alerts / min | innocents flagged | precision |
|---|---|---|---|---|---|
| frame-level | 83/100 | 74-89 % | 638.9 | 360/360 | 0.03 |
| Ahmad & Refik | 6/100 | 3-12 % | 0.51 | 33/360 | 0.16 |
| temporal only | 25/100 | 18-34 % | 0.24 | 16/360 | 0.59 |
| PROCTA | 34/100 | 25-44 % | 0.35 | 26/360 | 0.58 |

PROCTA per behaviour: phone between the knees 14/20, quick phone checks 8/20, cheat sheet 2/20, peeks 8/20, paper
pass 2/20. 22 of 60 restless honest students were flagged (22 of PROCTA's 28 false alerts). What PROCTA saw:
22,314 candidates in 80 exam minutes (279 / min); 91 picked up (0.4 %); on cheaters 52 of 871, on honest students
39 of 21,443 (0.18 %). Dismissed: context 46 %, too short 49 %, weak 4 %, not repeated 0.2 %.

**Phone hold, after testing (21 Nov 2026).** On request, a phone is now flagged after 0.5 s in v4 (`PHONE_S_V4`;
v3 keeps 1.5 s). Chosen on the tuning exams by replay: any hold of 0.25-1.5 s gives 8/20 caught and 3 false alerts;
0 s (one frame) gives 10/20 and 125 false alerts. Replay of the 20 test exams with 0.5 s: 35/100 caught, 28 false
alerts, 26/360 innocents (one frame: 45/100, 685 false, 266/360). The reported test results above used 1.5 s; a
full rerun with 0.5 s was started and stopped. The demo video replays to the same 5 alerts with 0.5 s.

## 13. Experiment v5: a much busier exam (22 Nov 2026)

The v4 exams with far more happening, settings frozen from v4 (phone 0.5 s, head down 3 s, nothing re-tuned):
8 cheaters per exam (2 phone between the knees, 2 quick phone checks, 2 cheat sheets, peeks, paper pass; up to 4
cheating at the same time), 21 honest look-alikes (every other student; pen borrowing, clock looks, glances, hands
and calculator in the lap repeat twice), an everyday movement about every 10 s. Generator `experiment5`
(`generate_v4(seed, 5)`), own seat decks (`-v5`); the v4 exams are unchanged. 20 test exams, run once
(`python sim/tools/run_batch.py --experiment5`, `results/sim_exp5`).

| rule | caught | precision | F1 | false alerts / hour | innocents flagged | caught once detected |
|---|---|---|---|---|---|---|
| frame-level | 130/160 | 0.05 | 0.09 | 37,898 | 420/420 | 127/127 |
| Ahmad & Refik | 1/160 | 0.02 | 0.01 | 37 | 35/420 | 1/127 |
| temporal only | 26/160 | 0.53 | 0.25 | 20 | 22/420 | 26/127 |
| PROCTA | 30/160 | 0.73 | 0.30 | 10 | 11/420 | 30/127 |

PROCTA's false alerts did not rise in the busier room (v4: 21 per hour); recall fell (v4 0.34 -> 0.19): the robot
detected 127 of 160 cheaters but confirmed fewer of them, because one robot cannot check 8 cheaters closely.
New metrics for every run (`sim/tools/all_results.py`, `results/all_results.md`): caught once detected, caught within
view (v4+), median delay, correct alerts per caught cheater, look-alikes flagged per behaviour, false alerts per
student-hour, robot activity.
