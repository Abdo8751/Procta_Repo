# PROCTA in Webots: G1 patrol robot in a simulated exam hall

A Unitree G1 humanoid patrols an exam hall with 30 students, detects observable behaviour,
reacts to uncertainty and logs evidence for a human invigilator. The decision code reuses
the PROCTA pipeline (`procta/temporal.py`, `events.py`, `evaluation.py`, `alert_log.py`,
`scripts/dashboard.py`). Status: **Phase 1 done** (hall, robot, students, perception feasibility), **Phase 2 done** (two perception modes), **Phase 3 done** (scripted scenarios + ground truth), **Phase 4 done** (patrol, conditions S/A/B/C, active re-observation, in-sim display), **Phase 5 done** (batch experiment, summary, dashboard, demo video).

## The experiment (current): frame-level vs temporal vs PROCTA on one robot run

Design, robot behaviour, scoring, results and analysis: **`docs/experiment.md`**. In short: 20 test exams
(`sim/experiment.py`, seeds 201-220, 120 s, 4 cheaters incl. repeated behaviour and phones hidden in the lap,
6 innocent lookalikes, desk objects that look like phones); condition **P** sends every camera frame to the
frame-level, temporal-only and PROCTA rules (`sim/pipeline.py`). Result: frame-level 806 false alerts per exam,
PROCTA 0 with 0 of 150 innocent students flagged, at the same recall as temporal only (21/80).

```powershell
python sim\tools\run_batch.py --experiment            # results/sim_exp/s<seed>   (--tuning: seeds 1-4)
python sim\tools\summarize_exp.py                     # results/sim_exp/summary.md + summary.json
python sim\tools\exp_report.py                        # results/sim_exp/report.html
```
Demo exam `sim/scenarios/demo_exam.json` (240 s, 6 cheaters, 8 lookalikes incl. a calculator under the desk;
video: `results/sim_demo_v3/procta_demo_final.mp4`). Earlier demo: `showcase_exp.json` / `results/sim_demo_exp/`. The
robot settings in `configs/robot.json` were changed for the experiment (0.9 m/s, 5 s looks, looks up to 12 m);
the sections below describe the earlier phases (conditions S/A/B/C).

## Edit and run your own scenarios

Point and click: `sim_editor.bat` (repo root) or `python sim\editor.py` - click a student, choose an action
(phone, calculator, look left / right, pass paper, clock, ...), add situations, **Run live in Webots**;
the editor shows the live score (caught / missed and why / false alerts) and the robot's decisions.


```powershell
python sim\run.py --scenario sim\scenarios\example.json --condition C --watch   # watch it in Webots
python sim\run.py --scenario sim\scenarios\example.json --condition S A B C     # fast, then a score table
python sim\run.py --new-scenario sim\scenarios\mine.json --seed 7               # editable copy of a generated exam
python sim\run.py --check sim\scenarios\mine.json                               # validate + show the ground truth
```

| file | what you change | applied |
|---|---|---|
| `sim/scenarios/*.json` | what happens: events (`phone`, `head_turn`, `pass_paper`, `calculator`, `look_clock`, `glance`, `hand_to_invigilator`, `raise_hand`) with seat, start, duration; invigilator walks; dimmed lights; blocked aisles (every kind is documented in `sim/scenario_files.py`) | next run; ground truth is derived |
| `sim/configs/hall.json` | rows, seats per row, desk size, the gap between desks, aisle widths, ceiling | `run.py` rebuilds the world |
| `sim/configs/robot.json` | `strategy` (`overview` = watch from the front, investigate when something is seen; `patrol` = walk the loop), start point, speeds, camera pitch / FOV / resolution / frame rate, sweeps, the active re-observation thresholds | next run (camera: world rebuilt) |
| `sim/configs/sensor.json` | the simulated detector: misses by distance, burst length, false positives, confidence noise, calculator-phone confusion, head-turn threshold | next run |

Unknown keys are rejected (typos), keys starting with `_` are comments. `python sim\run.py --init-configs`
writes the files with every default. Results go to `results/sim_runs/<scenario>_<condition>/`
and the dashboard (`python scripts\dashboard.py`).

## Why the camera catches so little

* **Field of view:** the head camera (D435 RGB) sees 69 deg; the hall is 16 m wide. From the front
  the robot must sweep (+-1 rad) to cover it, so each seat is in view only part of the time
  (patrol: 33-61 s of 240 s per seat; the front rows least, because the robot walks past them).
* **Distance:** the back rows are 8-11 m from the front. The simulated detector (`sensor.json`)
  misses a person 5 % of the time up to 3 m and 65 % at 12 m, small objects (a phone) 10 % up to
  3 m and 90 % at 10 m, anything under 6 px always - chosen to match what YOLOv8 did on the
  rendered frames in Phase 1 (persons 75-81 % at 2-6 m, 22 % at 10-12 m; phones not at all).
* **Faces:** head direction is only measurable when the face is towards the camera.
* **The 3 s rule:** PROCTA alerts only when a behaviour is seen for >= 3 s with >= 60 % of the
  frames on. A phone glimpsed for 1-2 s while the camera sweeps past is (correctly) not an alert.
  Frame-level alerting (A) does catch 64 % of the events - together with 1131 false alerts per hour.
That is the trade-off the research question is about; condition C attacks it by going to look.

## Setup (once, Windows / PowerShell)

```powershell
cd "C:\Users\Ar\Downloads\procta_repo (1)\procta"
.\.venv\Scripts\Activate.ps1
python sim\tools\fetch_g1.py          # official G1 URDF + meshes (pinned commit) -> sim\protos\G1.proto
python sim\tools\build_world.py       # -> sim\worlds\exam_hall.wbt (already in the repo)
```
Webots R2025a must be installed. The first start downloads the Webots furniture / human
protos (internet needed once, then cached).

## Run

```powershell
powershell -ExecutionPolicy Bypass -File sim\run_webots.ps1          # GUI
powershell -ExecutionPolicy Bypass -File sim\run_webots.ps1 -Batch   # fast, minimised
python sim\tools\feasibility.py                                      # YOLO on the saved frames
```
`run_webots.ps1` puts the repo venv first on PATH, so Webots starts the Python controllers
with numpy / OpenCV / ultralytics. Controllers read `sim/run_config.json` (optional; defaults
in `sim/simcfg.py`) and log to `results/sim_phase1/logs/`.

## Files

| file | what |
|---|---|
| `hall_layout.py` | single source of the hall geometry: seats R1S1..R5S6, aisles, observation points, static camera, student poses |
| `tools/build_world.py` | generates `worlds/exam_hall.wbt` from the layout |
| `protos/SeatedStudent.proto` | seated student (Webots Pedestrian meshes) with head yaw/pitch, shoulder pitch/roll, elbows, face, hair, phone / calculator / paper in the right hand |
| `protos/G1.proto` | Unitree G1 29-DoF rev 1.0, converted with urdf2webots by `tools/build_g1_proto.py`: kinematic (no physics), head RGB camera at the D435 mount |
| `robot_interface.py` | `RobotInterface` (move_to, turn_torso, stop, pose, camera_frame, time), `WebotsG1`, stub `UnitreeG1Real` with the SDK mapping |
| `controllers/g1_patrol` | robot controller (Phase 1: walk to 3 aisle positions, save camera frames + exact camera pose) |
| `controllers/hall_director` | Supervisor: student poses, speed measurement, screenshots |
| `controllers/static_camera` | front-wall baseline camera |
| `controllers/pose_test`, `worlds/pose_test.wbt` | one student, every pose photographed (tuning aid) |
| `tools/feasibility.py` | runs YOLOv8n-pose and the PROCTA phone detectors on the saved frames, per row / distance |
| `perception.py` | Phase 2: `yolo` and `sim_sensor` perception, both -> PROCTA signals `{(seat, event): conf}` |
| `configs/exam_context_sim.json` | exam rules for the simulated exam (calculator permitted) and observation points P1-P6 |
| `scenario.py` | Phase 3: scenario generator from a seed + exact ground truth (`gt_<seed>.csv`, procta format) |
| `navigation.py` | Phase 4: aisle graph (shortest paths, blocked edges), view score of a standpoint for a seat |
| `pipeline.py` | Phase 4: conditions S/A/B/C on the unchanged PROCTA temporal policies + consolidation; alerts -> `results/alerts.db` + `alerts.csv` |
| `active.py` | Phase 4: active re-observation policy (condition C) |
| `brain.py` | Phase 4: the G1's patrol state machine on RobotInterface |
| `hud.py` | Phase 4: in-sim display (camera + boxes + progress bars + alerts + state) and top-down map |
| `tools/eval_run.py`, `tools/signal_coverage.py` | score a run with procta/evaluation.py; signal coverage per ground-truth event |
| `tools/run_batch.py` | Phase 5: N seeds x S/A/B/C, one Webots batch run each -> `results/sim_eval/<cond>_s<seed>/` |
| `tools/summarize_sim.py` | Phase 5: procta/evaluation.py over all runs -> `results/sim_eval/summary.md` + `summary.json` |
| `tools/sim_dashboard.py` | Phase 5: one-page results dashboard -> `results/sim_eval/dashboard.html` |
| `tools/compose_demo.py` | Phase 5: demo video = Webots follow camera + the robot's in-sim display |
| `tools/perception_report.py` | Phase 2: both modes vs the scripted behaviour -> `results/sim_phase2/perception_check.md` |

## Hall frame and conventions

18 x 16 m hall, 3.6 m ceiling. x towards the front (board, invigilator), y to the students'
left, z up; hall x in [-9, 9], y in [-8, 8]. Students face +x. 5 rows x 6 **single desks**
(0.8 x 0.5 m, one student each), separated by a **clear gap of 1.25 m** sideways and
front-to-back (desk pitch 2.05 m / 1.75 m). Row 1 is at the front; S1 is the seat with the
largest y. Every sideways gap is a walkable aisle: on its centre line the robot is 1.025 m from
the nearest student (rule: never closer than 1 m). Side aisles ~2.6 m, front cross-aisle, and a
back area where the robot starts. Paper can only be passed to a side neighbour by leaning and
stretching across the gap (pose `pass_right` / `pass_left` with the torso-lean joint).

## Robot model

* Official model: `unitreerobotics/unitree_ros`, `robots/g1_description/g1_29dof_rev_1_0.urdf`
  (BSD-3-Clause, see `robots/g1/LICENSE`). Webots R2025a does not ship a G1.
* Moved kinematically: a Supervisor sets the base pose (max 0.6 m/s, max 0.9 rad/s turn,
  turn-then-walk), legs and arms play a simple gait, `waist_yaw_joint` turns the upper body and
  camera (+-150 deg). Pelvis height 0.793 m (straight legs, from the URDF).
* Head camera: position of the real RealSense D435 mount (torso + [0.058, 0.018, 0.430] m,
  1.27 m above the floor), 960x540, 69 deg horizontal FOV. **Deviation:** the real D435 is
  pitched 47.6 deg down (for walking); here it is pitched 0.12 rad (7 deg) down so seated
  students at 2-9 m fill the image. On the real robot this needs a second camera or a head mount.

## Phase 1 results (GTX 1650 Ti, Webots R2025a, fast mode)

Speed with the G1 head camera (960x540, 15 Hz) and the static camera (1280x720, 15 Hz)
rendering: **4.2x real time without students, 1.8x with all 30 students** (`results/sim_phase1/perf_*.json`).
The detailed models are fast enough for every student, so no lighter stand-ins are needed;
the main cost is the Supervisor updating student joints from Python (idle animation at 8 Hz).

Perception on rendered frames (`results/sim_phase1/feasibility.md`):

| check | result |
|---|---|
| persons (YOLOv8n-pose, 1280 px) | 75-81 % of visible students at 2-6 m, 50-60 % at 6-10 m, 22 % at 10-12 m, 0 % beyond; static front camera 14 / 30 |
| face keypoints (nose + both eyes) | 48-67 % at 2-6 m, 22-30 % beyond 8 m; only when the face is towards the camera (none from the back area) |
| head yaw | usable from the front (turned heads clearly differ from writing students); from behind not measurable |
| phone, YOLOv8n COCO | never detected in the hall frames; close-up test max 0.16 (3 m, side view) |
| phone, YOLO-World + CLIP | hall frames: none; close-up test 0.37-0.48 from the side at 3-5 m, never from the front; the simulated **calculator is called "cell phone" (0.61-0.70)** |

Conclusion: real detectors trained on photos find the simulated students (up to ~10 m) but not
the simulated phones (sim-to-real gap; the low-poly students are also often scored "teddy
bear"). The static camera misses half of the hall at this size, which motivates the patrol.
Phase 2 therefore implements both perception modes behind the same signals: `yolo` (real
pipeline, kept as a demonstrator) and `sim_sensor` (Webots Recognition + noise model), which
the decision-making experiments use.

## Phase 2: perception modes (`sim/perception.py`)

Both modes output PROCTA signals for the unchanged temporal policies; identity is the seat
(`R4S2`) or a sorted pair (`R2S5+R2S6`) for material exchange.

* `yolo`: camera frame -> procta `Detector` -> every person box gets the seat whose head,
  projected with the known camera pose, lies inside it -> procta `SignalExtractor` (re-calibrated
  at every observation point, because the viewpoint changes).
* `sim_sensor`: Webots `Recognition` on the head camera (`occlusion 2` = line of sight through
  people and furniture) reports students, heads, phones, calculators, paper sheets and the
  invigilator's staff badge. `NoiseModel` turns them into signals: person misses 10 % up to 3 m
  rising to 80 % at 12 m, object misses 15 % -> 95 % at 9 m, objects under 6 px never seen,
  head direction only when the face is towards the camera (noise grows with distance and when
  seen from the side), false-positive bursts (0.25 / min / student / event, ~0.8 s), confidence
  jitter, 12 % chance per frame that a calculator is reported as a phone. Paper held more than
  0.55 m sideways = exchange with that neighbour; paper next to the invigilator = exchange that
  the context mode logs as authorised. In context mode a head turn whose gaze hits the clock and
  a calculator are logged as notes instead of signals.

Check (`results/sim_phase2/perception_check.md`, scripted scene, 6 robot positions, 4 s each):
sim_sensor turned 7 target behaviours into sustained signals (phones in rows 1, 3 and 5, two
head turns seen from the front), produced no false signals, flagged the clock look as a head
turn without context and only noted it with context. yolo produced no signals (no phone
detections on rendered frames, and head yaw needs 30 calibration frames per position - the
check gave it 6). Recognition + both cameras: 0.9x real time.

## Phase 3: scripted scenarios (`sim/scenario.py`)

`python sim/scenario.py --seed 1 2 3` writes `scenario_<seed>.json` and `gt_<seed>.csv`;
the director plays the same scenario in Webots with run_config
`{"mode": "scenario", "seed": 1, "out": "results/sim_phase3", "quit_when_done": true}`
(`"photos": true` photographs events while they happen). A scenario is 240 s:

* 10 targets on random seats (>= 3 in rows 4-5): phone held above the desk (6-15 s), head turned
  towards a side neighbour's desk (4-9 s), paper passed across the gap to a side neighbour
  (2.5-4.5 s, both students lean and stretch)
* ~10 lookalikes: calculator in hand (permitted), looking at the wall clock, short glances
  (0.8-1.8 s, below the 3 s persistence), handing paper to the invigilator (who walks to the seat)
* challenges: the invigilator walks twice down an aisle and back (blocks the view), one 40 s
  period with the lights at 35 %, a bag dropped in one aisle (stays until the end)

One action per seat at a time (3 s apart). Ground truth = the scripted intervals exactly, in the
format `procta/evaluation.py` reads (`event_type,start_s,end_s,seat,note`; exchanges as seat pairs
`R1S3+R1S4`; lookalikes as `lookalike_*` rows, never targets). Seeds 1-5 are for tuning, 101-110
for the reported results. Students move into poses at 3.5 rad/s (no teleporting); playback with
both cameras and Recognition runs at ~0.9x real time.

## Phase 4: decision-making

Run one condition on one scenario (`sim/run_config.json`):
`{"mode": "scenario", "seed": 1, "condition": "C", "snapshots_s": 2, "out": "results/sim_phase4/C_s1", "quit_when_done": true}`
then `powershell -ExecutionPolicy Bypass -File sim\run_webots.ps1 -Batch` (or without `-Batch` to
watch it), and `python sim\tools\eval_run.py results\sim_phase4\C_s1`.

| condition | camera | decision |
|---|---|---|
| S static | static front camera only | PROCTA temporal confirmation + consolidation |
| A frame | robot patrols | alert on every detection (PROCTA FrameLevelAlerter) |
| B temporal | robot patrols | PROCTA ConfidenceAwareAlerter + EventConsolidator |
| C active | robot patrols | B + active re-observation |

* Patrol: loop P3 -> P1 -> P2 -> P5 -> P6 -> P4 (28 m) on the two main gaps; every permitted
  point faces the students (from behind neither head direction nor a held phone is visible);
  8 s dwell with a torso sweep (+-0.45 rad). Towards the front the robot walks **backwards**
  (0.4 m/s) so the camera keeps facing the students. Perception runs on every camera frame.
* Active re-observation (C, `active.py`): a candidate is an open episode not yet alerted and seen
  for >= 1 s (shorter blips are mostly false-positive bursts). It is uncertain when the mean
  confidence is < 0.55, the seat is > 7 m away, the seat dropped out of sight (occlusion), or it
  is unconfirmed when the robot wants to leave. While walking the robot stops and turns its torso
  to such a seat for 3.5 s; at a point it extends the dwell (torso to the seat, up to 6 s) or
  walks (<= 14 m, <= 3 times per loop) to the permitted point with the best view of the seat
  (`navigation.view_score`: close, in front, few people in between; 4 extra re-observation
  points R1-R4 on the outer gaps), then CONFIRMED (the temporal policy alerts) or REJECTED (not
  seen for 3.5 s / 8 s timeout). Never closer than 1 m to a student.
* Failures: an obstacle (the scenario's bag, recognised by the camera) within 2.6 m ahead marks
  that aisle edge blocked; the robot re-plans (turning back if needed) or skips the point, and
  logs it. The invigilator right in front (< 1.4 m) makes it wait (<= 6 s).
* Evidence: every new alert record goes to `results/alerts.db` (sim time, seat, event,
  confidence, robot pose + state in the context note, annotated evidence image, clip) and is shown
  by `scripts/dashboard.py`; robot observations (arrive, pause, re-observe, confirmed / rejected,
  blocked aisle, skipped point) go to the observation log.
* In-sim display (`hud.py`, Display devices `hud` 960x540 and `map` on the G1, `hud` on the
  static camera): camera view with seat ids and detection boxes, the 3 s temporal-confirmation
  progress bar of every open episode, state banner (PATROL / OBSERVE / RE-OBSERVE R4S2 /
  CONFIRMED / REJECTED / BLOCKED), the last alerts, and a top-down map with the robot, its view
  cone and route, candidate (yellow) and alerted (red) seats and blocked aisles.

Tuning on seed 1 (tuning set) showed two things that changed the design: (1) with misses
independent per frame, the PROCTA confirmation (on-time counted between consecutive positive
frames, >= 60 % of the episode) never fires at 50 % detection; real detectors miss in runs, so
`sim_sensor` misses are bursty (Markov chain, mean 0.4 s) as in the PROCTA noise simulation;
(2) a robot that sees each seat ~20 % of the time cannot confirm 4-8 s events, so targets last
10-25 s (phone) / 6-14 s (head turn). Seed 1 then: S 3/10 targets (precision 0.75), B 2/10 (1.0),
C 1/10 (1.0) - one seed, no conclusion; Phase 5 runs the test seeds.

## Phase 5: experiment

```powershell
python sim\tools\run_batch.py                 # test seeds 101-105 x S A B C (~45 min), resumable
python sim\tools\summarize_sim.py             # -> results\sim_eval\summary.md / summary.json
python sim\tools\sim_dashboard.py             # -> results\sim_eval\dashboard.html
```
Where the numbers live: every run writes `results/sim_eval/<cond>_s<seed>/` (`alerts.csv` with
robot pose per alert, `robot_metrics.json`, `gt_<seed>.csv`, `scenario_<seed>.json`); alerts also go
to `results/alerts.db` (`scripts/dashboard.py`). Batch runs switch the in-sim display, evidence
images and clips off (speed); the decisions are the same.

Results of the first (patrol) version on the test seeds 101-105 (5 exams x 10 target events per
condition, 240 s each; the current results are in the next section):

| condition | events caught | precision | false alerts / h | lookalike false alarms |
|---|---|---|---|---|
| S static camera | 8 / 50 (16 %) | 0.42 | 33 | 4 (clock) |
| A frame-level | 32 / 50 (64 %) | 0.31 | 1131 | 28 (+134 duplicates) |
| B temporal | 8 / 50 (16 %) | 0.89 | 3 | 0 |
| C active re-observation | 14 / 50 (28 %) | 0.93 | 3 | 0 |

* Temporal confirmation (A -> B) removes almost all false alerts (1131 -> 3 per hour) and every
  lookalike false alarm, but with a patrolling robot it only confirms events it watches for 3 s.
* Active re-observation (B -> C) catches 75 % more events (8 -> 14) at the same false-alarm rate:
  27 pauses, 4 dwell extensions, 4 walks to a better point. Per seed C >= B in 3 of 5 exams;
  5 exams is a small sample.
* The static camera sees the whole hall but from 5-11 m: it catches as much as B and raises
  false head-turn alerts at the clock (gaze direction is harder to judge from far away).
* History (kept in `results/sim_eval_v1`, `results/sim_eval_v2`): the first version of C paused
  only for far / low-confidence candidates (5 / 50 on the test seeds); the walking-pause rule
  ("leaving an unconfirmed candidate") was tuned on seeds 1-3, and A / B / C were re-run after a
  fix for re-detecting an already-known bag. A last change (one cheap look per candidate, then
  walk closer; found in the demo) left the test result unchanged (14 / 50).

Demo video (`results/sim_demo_v2/procta_demo_final.mp4`, 1920x1080, 3.5 min, not in git): the
scripted exam `sim/scenarios/showcase.json` (180 s, 7 cheating events, 4 allowed lookalikes, an
invigilator walk, dim light), condition C, overview strategy. Each frame: the robot's head camera
with PROCTA's boxes, 3 s confirmation bars and decision panel | the Webots 3D view; a caption for
every outcome; the map | every scripted event with a timeline (in view / detected / alert) and its
status - CAUGHT (how, delay), MISSED (why), correctly ignored, FALSE ALERT | score and decision log.
Intro and closing cards; the closing card compares the same exam in condition B.

| picked up well | struggled with |
|---|---|
| R1S4 phone, front row: looked, alert after 3 s | R3S2 head turn: robot was walking to R5S5 (in view 2 %) - B caught it |
| R5S5 phone, back row: walked 12 m to R4, alert after 32 s | R4S1 / R4S2 paper pass: 4 s, 10 m away, never in view |
| R4S4 head turn behind the walking invigilator: walked to P5, 8 s | R5S1 phone in dim light, 10 m away (in view 27 %) |
| R1S2 head turn: looked, 8 s | R3S5 looking at the clock: false alert after walking to R3 |
| calculator, short glance, sheet to the invigilator: not alerted | |

B on the same exam: 3 / 7 caught, 2 false alerts (C: 4 / 7, 1 false).
Record (Webots in its window, real time; `run_config.json`):
`{"mode": "scenario", "scenario": "sim/scenarios/showcase.json", "condition": "C", "snapshots_s": 0.25,
"movie": "<abs path>/results/sim_demo_v2/procta_demo.mp4", "out": "results/sim_demo_v2", "quit_when_done": true}`,
then `python sim\tools\compose_demo.py --dir results\sim_demo_v2 --compare results\sim_runs\showcase_B`
(B from `python sim\run.py --scenario sim\scenarios\showcase.json --condition B`). The older 100 s
demo (`results/sim_demo/`, patrol strategy) is kept.

## Strategy: overview first, then investigate (test seeds 101-105)

`robot.json` "strategy": **overview** (default) - the robot works like an invigilator at the front:

1. It starts at P0 (centre of the front aisle, facing the hall) and sweeps its torso +-1 rad, so
   every seat is in view most of the time (61-78 s of 240 s per seat, rows 1-5).
2. In C, every frame it checks the open, unconfirmed episodes (seen >= 0.5 s):
   * **near seat (<= 6 m): look** - the torso turns to the seat for 3.5 s (once per candidate);
   * **far seat, or the look did not confirm it: walk** - only for a convincing candidate (seen
     >= 1.2 s, mean confidence >= 0.4; false-positive bursts are short and weak) to the permitted
     point with the best view of the seat (`navigation.best_point_for`), through the aisles, never
     closer than 1 m to a student;
   * **while walking the camera stays on the target seat**, so the episode keeps accumulating; if
     the alert fires on the way the walk stops (CONFIRMED). Otherwise CONFIRMED / REJECTED at the point.
3. After an investigation it goes straight to the next convincing candidate, otherwise back to P0.

The in-sim display (window "G1: hud") shows this live: detection boxes, the 3 s confirmation bars,
the state banner and a **decision panel** (top left) with the last five decisions, e.g.
`13.0s R5S2 phone_in_hand: far seat -> walk to R2 (12 m)` / `R5S2 phone_in_hand: CONFIRMED after 9 s`.
The display is always drawn when Webots runs in its window; only fast batch runs switch it off.

**patrol** - the loop P3 -> P1 -> P2 -> P5 -> P6 -> P4 (results in `results/sim_eval_patrol/`).

Both strategies re-run with the same code (incl. head-direction tracking, `sensor.json`
"head_smoothing"); S is the same static camera in both:

| condition | overview: caught / precision / false per h | patrol: caught / precision / false per h |
|---|---|---|
| S static camera | 7 / 50, 0.50, 21 | (same) |
| A frame-level | 42 / 50, 0.52, 699 | 32 / 50, 0.58, 321 |
| B temporal | 9 / 50, 0.60, 18 | 12 / 50, 0.86, 6 |
| C active | **16 / 50, 0.80, 12** | 14 / 50, 0.82, 9 |

* Overview + C catches the most events of all temporal conditions (16 / 50; B from the same
  position 9 / 50) and has fewer false alerts than B (12 vs 18 per h): walking closer turns far,
  ambiguous head turns into confirmed or rejected ones. 11 looks, 17 walks (6 confirmed), 35 m.
* From the front alone (B) the back rows are 8-11 m away: frame-level detection sees 84 % of the
  events but the 3 s / 60 % confirmation fails and gaze is judged badly (more false head turns).
* Patrol B is the most precise (0.86) but sees each seat only 33-62 s; precision of C is similar in
  both strategies. 5 exams is a small sample: per seed C >= B in 4 of 5 (overview).
* Earlier versions are archived in `results/sim_archive/` (overview v1: C 11 / 50).

Watch it: `python sim\run.py --scenario sim\scenarios\example.json --condition C --watch`
(on this scenario: C 4 / 5 targets, 0 false; B 1 / 5).

## Component status

| component | status |
|---|---|
| exam hall (single desks, 1.25 m gaps), 30 students with 9 poses, invigilator, static camera | implemented & tested in simulation |
| G1 model, kinematic walking, torso turn, head camera | simulation only (kinematic; no balance / contact) |
| `RobotInterface` / `WebotsG1` | implemented & unit-tested (fake Supervisor) |
| scenario generator, ground truth, scenario playback (students, invigilator, lights, blocked aisle) | simulation only; unit-tested |
| perception `sim_sensor` (Recognition + noise model) | simulation only; unit-tested |
| perception `yolo` (seat by camera-pose projection) | implemented & tested; works on real camera frames, fails on simulated phones |
| patrol, conditions S/A/B/C, active re-observation, blocked-aisle recovery, in-sim display, alert log | simulation only; policy / navigation / pipeline unit-tested |
| `UnitreeG1Real` | stub: needs the physical robot (unitree_sdk2 loco + arm_sdk, D435, localisation) |
