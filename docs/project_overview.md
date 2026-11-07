# PROCTA: everything done so far, in one place

Status on 4 Nov 2026. Every number below is copied from a results file in this repo (path given), so it can be checked.

## 1. The research question and what is compared

> **RQ:** Can temporal and contextual analysis improve the reliable detection of predefined exam-room events compared with simple frame-level detection?

- **RQ1:** Which predefined events can be detected with high enough precision and recall to support invigilators without too many false alarms?
- **RQ2:** Does evidence-rich, confidence-aware alerting reduce human review effort while keeping human judgement?

All methods get **the same detections** (phone, pose, head direction). They differ only in **when they raise an alert**. This is the "decision rule". It is **not** the camera or the robot.

| Name in code | Name to use | Rule | Role |
|---|---|---|---|
| `frame` | **B0 frame-level** | alert as soon as a signal shows up in one frame | **baseline** from the RQ |
| `baseline` | B1 3-second rule | alert after 3 s without a single missed frame | first working version (weeks 1-2) |
| `improved` | **PROCTA temporal** | episode ≥ 3 s, signal on ≥ 60 % of it, short drop-outs tolerated, one alert per episode, confidence level, evidence image | **the method of the RQ** |
| `context` | PROCTA + context | as improved, plus exam knowledge: calculators, clock looks and hand-overs to the invigilator are logged as allowed, and a student is alerted only after a 2nd flag within 60 s | the "contextual" part |

The robot is a **second, separate question**: does it help when the robot walks over to look closer? (Section 5.)

## 2. Webcam sessions (weeks 1-2): does the pipeline work at all?

- **What:** live webcam, one person, YOLOv8n (phone) + YOLOv8n-pose. Five sessions on 4-10 Oct, 39 alerts (`results/live_log_analysis.md`).
- **Tested:** whether the first version (B1 3-second rule) is usable.
- **Result:** no ground truth was recorded, so these are observations, not precision or recall:
  - 41 % of alerts (16/39) fired again for the same person and event within 20 s. One episode was split into several alerts.
  - Twice, one phone gave alerts for two people at once.
  - Track ids changed between sessions (2, 4, 5, 29).
- **Link to RQ:** this showed the 3-second rule is brittle. It was the reason the **PROCTA temporal** rule was built (gap-tolerant episodes, phone owner, confidence, evidence image).
- After that there were 23 more live and replay sessions (`results/live_*`, 10-29 Oct). These were demos and debugging, not measurements.

## 3. Detector-noise simulation (week 2): the rule alone, with known truth

- **What:** a Python simulation of detector output, no images (`results/simulation/summary.md`).
  - 20 × 10-minute sessions per setting, 12 fps.
  - The detector misses 0-30 % of frames, in bursts.
  - 25 % of the episodes are short glances (< 3 s) that must **not** alert, plus about 1.5 false detector bursts per minute.
- **Tested:** frame-level vs 3-second rule vs PROCTA temporal on exactly the same signals, with perfect ground truth.
- **Result** (10 % and 30 % missed frames):

| missed frames | rule | precision | recall | false alarms / min | alerts per real episode |
|---|---|---|---|---|---|
| 10 % | B0 frame-level | 0.82 | 1.00 | **1.41** | **6.64** |
| 10 % | B1 3-s rule | 0.95 | 0.94 | 0.12 | 2.62 |
| 10 % | PROCTA temporal | 0.92 | 0.98 | 0.12 | **1.27** |
| 30 % | B1 3-s rule | 0.80 | **0.42** | 0.14 | 1.35 |
| 30 % | PROCTA temporal | 0.91 | **0.97** | 0.15 | 1.51 |

- **Link to RQ:**
  - Temporal analysis gives about **12× fewer false alarms** than frame-level.
  - It gives about 1 alert per real event instead of 6-12.
  - It keeps recall high even when the detector flickers, where the plain 3-second rule collapses (0.42).
- **Limit:** the signals are synthetic.

## 4. Test_1: a real six-person exam recording (weeks 5-6)

- **What:** a phone camera at the front of a university room, 4 min 31 s, 6 participants, calculators and pencil cases on the desks, some real phones (`results/test_1/summary.md`, `docs/week6_report.html`).
- **Added for this video:**
  - identity by seat (F1-F3, B1-B3);
  - YOLO-World + CLIP to tell phones from calculators;
  - two new events: `looking_down` and `material_exchange`.
- **Tested:** all four rules on the same video, with two object detectors.
- **Result:** alerts an invigilator would have to open (new detector):

| rule | alerts | per minute |
|---|---|---|
| B0 frame-level | 908 | 201 |
| B1 3-s rule | 63 | 13.9 |
| PROCTA temporal | **26** | 5.8 |
| PROCTA + context | 26 | 5.8 |

- **Detector comparison:**
  - With the old detector (YOLOv8n), frame-level gave 1675 alerts and PROCTA 29.
  - The old detector called pencil cases and a calculator "phone" (3 false phone alerts).
  - YOLO-World + CLIP gave one phone alert, and it was correct (B2 at 0:40).
- **13 cases checked by eye** (`results/test_1/manual_checks.json`):
  - 4 correct: phone B2 0:40, found by both detectors; head turn F1 0:03; looking down F2 0:30;
  - 3 false from the old detector: pencil case ×2, calculator;
  - 1 plausible exchange;
  - 3 likely false exchanges, caused by rows overlapping in the image;
  - 1 two-second phone use not alerted, by design;
  - 1 writing posture correctly not alerted.
- **Link to RQ:**
  - Temporal analysis cuts the review load **35×** (908 → 26) on real data.
  - Context added nothing on this video (26 = 26). The room had no clock or invigilator direction configured, and the new detector already separates calculators.
- **Limits, be honest about these:**
  - Test_1 has **no ground-truth labels yet**, so these are alert counts and eye checks, not precision or recall. The labelling tool is ready.
  - The head-turn and looking-down thresholds were adjusted on this same video.
  - It is one session, one camera position and one lighting condition.

## 5b. The final experiment (7 Nov): see `docs/experiment.md`

The experiment was redesigned so that only the decision rule differs: one robot run per exam, frame-level vs
temporal-only vs PROCTA on the same frames, 20 fresh test exams with phones hidden in the lap, repeated
behaviour and innocent lookalikes. Frame-level 806 false alerts per exam and 149/150 innocents flagged;
PROCTA 0 false alerts, 0/150 innocents, 21/80 cheaters (same as temporal only). The section below is the
earlier simulation phase.

## 5. Webots robot simulation (week 7): a controlled exam with a moving robot

**Setup** (`sim/README.md`):
- Webots exam hall: 30 students in 5 rows, one Unitree G1 robot with a head camera.
- Exams are generated from a seed: 240 s, about 10 cheating events plus lookalikes such as calculators, clock looks, short glances and hand-overs to the invigilator.
- Ground truth is written automatically.
- Seeds 1-5 are for tuning and seeds 101-110 for testing.
- An alert is true only if **event type and seat** match.

**Perception in the simulation:**
- YOLO did not work on the simulated students: in Phase 2 it found 0 of 7 behaviours.
- So perception is a **noise model calibrated on distance**, taken from Phase 1: people detected 75-81 % at 2-6 m and 50 % at 8-10 m.
- This means the simulation tests the **decision rule and the robot**, not the detector.

### Simulation phases

| phase | what it tested | result file |
|---|---|---|
| 1 | can the robot camera see students and faces, by distance | `results/sim_phase1/feasibility.md` |
| 2 | same PROCTA signals from the sim perception; YOLO vs noise model; context mode | `results/sim_phase2/perception_check.md` |
| 3 | seeded scenarios with automatic ground truth | `results/sim_phase3/` |
| 4 | robot patrol, conditions, active re-observation (1 seed) | `results/sim_phase4/summary.md` |
| 5 | full experiment on the test seeds | `results/sim_eval/summary.md` |

### The final experiment

- 4 conditions × 5 test seeds (101-105) = **20 runs**, 50 cheating events in total.
- In this final version A and B stay at the front; only C walks.

| condition | rule | robot | alerts | false / hour | caught | precision |
|---|---|---|---|---|---|---|
| A | **frame-level** | stands at front | 490 | **699** | 42/50 | 0.52 |
| B | **PROCTA temporal** | stands at front | 15 | **18** | 9/50 | 0.60 |
| C | PROCTA temporal | walks to check suspicious seats | 20 | **12** | **16/50** | **0.80** |

(Dropped from the story: **S**, a wall camera with the PROCTA rule. 7/50 caught, precision 0.50.)

- **A vs B is the research question:** only the rule changes.
  - Temporal analysis cuts false alarms **from 699 to 18 per hour**.
  - Calculator false alarms drop from 40 to 0.
  - The price is recall: B catches 9/50 events. A "catches" 42/50 only because it alerts all the time (215 duplicate alerts).
- **B vs C is the robot contribution:** only the robot changes. Walking over to check gives **16 instead of 9 caught**, with the best precision (0.80).

### Earlier versions of the robot strategy

These were all on the same test seeds. Be open about this.

| version | B caught | C caught | C precision | file |
|---|---|---|---|---|
| patrol v0 (A/B/C all patrol) | 8 | 5 | 0.83 | `results/sim_archive/eval_patrol_v0/` |
| patrol v1 | 8 | 14 | 0.93 | `results/sim_archive/eval_patrol_v1/` |
| patrol v2 | 12 | 14 | 0.82 | `results/sim_eval_patrol/summary.md` |
| overview v1 (A/B stand at front) | 9 | 11 | 0.92 | `results/sim_archive/eval_overview_v1/` |
| **overview v2, final** | 9 | **16** | 0.80 | `results/sim_eval/summary.md` |

The robot strategy was improved **after looking at results on seeds 101-105**. To be clean, run the final version once on the **unused seeds 106-110** and report that as the test result. This is about 20 minutes of computer time.

### Showcase exam and editor

- `sim/scenarios/showcase.json` is a hand-written 180 s exam for the demo video.
  - C caught 4 of 7 cheating events: R1S4 phone, R5S5 phone, R4S4 head turn, R1S2 head turn.
  - It missed R3S2's head turn (the robot was elsewhere), a 4-second paper pass and a phone in dim light.
  - It gave 1 false alert (a clock look).
  - It correctly ignored the calculator, a glance and a hand-over.
  - B on the same exam: 3/7 caught, 2 false alerts.
- The demo video is `results/sim_demo_v2/procta_demo_final.mp4`.
- The scenario editor is `sim_editor.bat`.

## 6. Unit tests

78 automated tests (`python -m pytest -q`), all passing. They check that the code does what it should, **not** how well PROCTA detects.

| file | tests | covers |
|---|---|---|
| `tests/test_core.py` | 15 | frame-level, 3-s and temporal rules (glances, drop-outs), phone owner, head turn, alert wording, evaluation, alert log |
| `tests/test_week5.py` | 22 | seats and invigilator, phone vs calculator, looking_down, material_exchange, consolidation, context rules, clips, labels |
| `tests/test_sim_phase1.py` | 8 | hall geometry, aisles, camera projection, G1 speed and turn limits, real-robot stub |
| `tests/test_sim_perception.py` | 10 | simulated perception: distance, hidden objects, calculator confusion, false-positive rate, context |
| `tests/test_sim_scenario.py` | 6 | scenarios and ground truth are reproducible from the seed |
| `tests/test_sim_decision.py` | 10 | robot decisions: ≥ 1 m safety distance, blocked aisles, when to look or walk, confirm/reject |
| `tests/test_sim_editable.py` | 6 | config and scenario files load and validate |
| `tests/test_sim_editor.py` | 1 | every editor action is a valid scenario event |

## 7. Answer to the research question, so far

1. **Temporal analysis: yes, clearly.** In all three settings, the noise simulation, the real video and the robot simulation, it reduces false alarms by 12-40× and gives about one alert per real event. That is the "reliable" part of the RQ.
2. **The price is recall.** It misses short events: the 2-second phone look, the 4-second paper pass. This is a real trade-off and should be stated.
3. **Contextual analysis: not shown yet.**
   - On Test_1 it changed nothing.
   - In the robot simulation, the lookalikes (calculator, glance, hand-over) were already silent with the temporal rule.
   - Its value is mainly in **explaining** alerts (for example, "calculator = permitted device").
4. **Active re-observation by the robot** (extension): it catches more events than a robot standing still (16 vs 9 of 50), with higher precision.
5. **RQ2 (review effort):** the evidence images and the review dashboard exist, but **review time has not been measured** with real reviewers.

## 8. What is still missing

| missing | why it matters | effort |
|---|---|---|
| Ground-truth labels for Test_1 | gives real precision and recall instead of alert counts | ~1-2 h with `scripts/label_video.py` |
| A second recording (Test_2) with frozen thresholds | thresholds were tuned on Test_1 | recording session |
| Final robot run on seeds 106-110 | clean held-out test, see section 5 | ~20 min compute |
| A scenario where context matters (clock, invigilator side) | currently no evidence for the "contextual" part of the RQ | scenario + run |
| Review-time study (RQ2) | the dashboard is ready but not measured | 2-3 people, ~30 min each |
| Confidence intervals / more seeds | 5 seeds is small | compute only |
| Real robot | the simulation walks kinematically and uses calibrated noise, not real detections | hardware |
