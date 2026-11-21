# AI use log (Claude Code)

The thesis must disclose AI assistance. This log lists what Claude Code (Anthropic, model
Claude Opus 5.5, run inside VS Code) wrote or changed in this repository, per file. Design
decisions were proposed by the AI and accepted, checked and tested by the author; all numbers
in the report come from running the code on the author's own recordings.

Earlier work (before this log was started) was also AI-assisted: the week-2 refactor and the
week-5 patch were generated with an AI assistant and applied by the author; in Claude Code
sessions the AI added the head-turn event, the SQLite alert log + dashboard (incl. delete
buttons) and the webcam/pose-skeleton update (git history: a976cbb, acd7f8f, 1a4efea, ebfda62).

## 2026-10-28 - Phase 1: make the group video (Test_1) processable

| File | What the AI did |
|---|---|
| `scripts/convert_video.py` | New. Converts the 4K HEVC phone .MOV once to 1080p H.264 .mp4 with the ffmpeg bundled in `imageio-ffmpeg` (no system ffmpeg on the laptop); drops audio. |
| `scripts/extract_detections.py` | Added `--stride`, `--imgsz`, `--det-imgsz`, `--start`, `--seconds`; skipped frames are only grabbed and processed frames keep their real timestamps; prints speed and an estimate for the whole video. |
| `procta/config.py` | Added `det_imgsz` (separate object-detector input size) and `standing_ratio` (seat assignment). |
| `procta/detect.py` | Object detector uses `det_imgsz` when set. |
| `procta/seats.py` | New. Assigns each person a seat from normalised seat zones (box centre, best overlap, one person per seat); standing / outside-all-seats / invigilator-zone persons become `INV`. |
| `procta/signals.py` | Identity of a person = seat label when the observation point has seat zones, else the tracker id; the invigilator gets no examinee events; exposes `present` identities. |
| `procta/temporal.py` | `run_policy` passes the extractor's present identities to the policy (plumbing only; alerting logic unchanged). |
| `procta/events.py` | Consolidation only merges sightings of the same seat when identities are seats (previously type + point only, which would merge different students). |
| `procta/context.py` | `ObservationPoint` gained `seat_zones` and `on_route`. |
| `procta/alert_log.py` | New `seat` column; identity may be a seat label. |
| `procta/draw.py` | Draws seat zones and shows `seat (id n)` on each person. |
| `scripts/live.py` | Route cycles only `on_route` points (fixed viewpoints via `--start-point`); alerts, evidence names and the yaw overlay use the seat identity. |
| `scripts/define_seats.py` | New. Click/drag tool for seat zones, plus an automatic draft from YOLOv8-pose boxes (`--auto`). |
| `configs/exam_context.json` | Seats F1-F3/B1-B3 with rows and neighbours; new fixed point `T1` with the auto-drafted seat zones (to be checked by the author). |
| `tests/test_week5.py` | 4 tests: seat assignment + invigilator, standing person, seat identity across tracker id switches, consolidation keeps seats apart. |
| `README.md`, `requirements.txt` | Group-video workflow; `imageio-ffmpeg`. |

Measurements made by the AI on the author's laptop (CPU only): see the Phase 1 summary in the
commit message / chat (0.23 s per processed frame at pose 960, detector 1280, stride 2).

## 2026-10-28 - Replay controls and dismiss = delete evidence (author's requests)

| File | What the AI did |
|---|---|
| `scripts/live.py` | Video replay: `--stride`, `--det-imgsz`; keys space (pause), j/l (-/+10 s), ,/. (-/+2 s), +/- (speed = analyse every Nth frame). A jump ends running episodes, clears motion history and clip buffers, so re-watched behaviour merges into its existing event. |
| `procta/alert_log.py` | `purge_evidence()`: deletes an alert's still + clips (both formats) inside `results/` only and blanks the paths; the row and the decision stay. |
| `scripts/dashboard.py` | Dismiss and Delete purge the evidence files; dismissed rows are hidden (checkbox "Show dismissed"); "Seat / track" column. Design: dismissed decisions are kept (not deleted) so accuracy = confirmed / reviewed is not inflated to 100 %. |
| `tests/test_core.py` | Test: dismiss purges files, keeps the decision, never touches files outside `results/`. |

`configs/exam_context.json`: seat zones redrawn by the author with `define_seats.py` (not AI).

## 2026-10-28 - Phase 2: new / improved detection

| File | What the AI did |
|---|---|
| `procta/verify.py` | New. CLIP (ViT-B/32) zero-shot crop classifier (smartphone / calculator / pencil case / pen / paper / hand), batched per frame, cached for boxes that did not move; `decide()` rule. |
| `procta/detect.py` | `object_detector="world"`: YOLO-World (yolov8s-worldv2, classes cell phone / calculator / sheet of paper / book) proposes objects, CLIP verifies every phone/calculator box; output `phones` (verified) + `objects`. `"coco"` unchanged. |
| `procta/config.py` | `object_detector`, `world_*`, `clip_phone_min`; `looking_down` and `material_exchange` thresholds; `seat_drift_rel`; `event_persistence_s` (exchange = 1 s) + `persistence_for()`; new EVENT_TYPES. |
| `procta/signals.py` | `looking_down` (ear-vs-eye pitch beyond the calibrated writing pose AND wrists hidden or lowered), `material_exchange` (wrists of two different seats meet between them; paper bonus; with the invigilator: note in context mode), calculators never give phone events (context: permitted-device note), seat drift relative to the calibrated box width. |
| `procta/temporal.py` | Persistence threshold looked up per event type (`cfg.persistence_for`); new neutral messages. Episode/alert logic unchanged. |
| `procta/alert_log.py`, `scripts/dashboard.py` | Names for the new events; observation kinds `permitted_device`, `authorised_exchange`. |
| `procta/draw.py`, `scripts/live.py` | Calculators drawn in orange; pitch readout under the yaw readout; `--object-detector`; context notes written to the observation log (max 1 per person and kind per 30 s); per-event progress bars. |
| `scripts/extract_detections.py` | `--object-detector`, `--det-skip`. |
| `docs/annotation_guide.md`, `docs/event_definitions.md` | Categories `looking_down`, `material_exchange`; group-session seats and lookalikes. |
| `tests/test_week5.py` | Tests: CLIP decision (calculator not a phone), calculator in hand gives no phone event (context: logged), writing pose not looking_down / lap look is, exchange between two seats alerts after 1 s, exchange with invigilator suppressed in context mode. |

Checks run by the AI on Test_1 (author to verify): YOLO-World alone labels calculators "cell phone"
(0.61-0.66); CLIP on crops: calculators 0.98-1.00, B2's phone 0.69, F2's phone 0.75. On a 30 s slice
(55-85 s) world+CLIP found only the two real phones and recognised all four calculators, where the
COCO detector produced 447 frames of "phone in hand" at F2. Normal writing (60-90 s): no
looking_down or material_exchange signal. Speed: 0.33 s per processed frame (~22 min whole video).

## 2026-10-28 - Fixes after the author's Test_1 review + Phase 3 code

| File | What the AI did |
|---|---|
| `procta/detect.py`, `procta/config.py`, `scripts/live.py` | `async_objects`: in live.py the object detector runs in a background thread (newest frame only), so world+CLIP no longer blocks pose/display; `--sync-objects` to disable. |
| `scripts/live.py` | `--detections`: replays detections saved by extract_detections.py instead of running the networks (smooth real-time demo, identical input to the offline evaluation); paced playback, +/- = speed 0.25x-16x; evidence still only rendered when an alert fires. |
| `procta/signals.py`, `procta/config.py` | `looking_down` rule changed after the author reported a miss (F2 looking at a phone under the table at 29 s): Test_1 data showed the head does not go lower than when writing but the hands drop 0.3-0.4 shoulder widths. New rule: hands below the desk (hidden or > 0.2 shoulder widths below the writing position) AND head not raised. Writing position = rolling 60 s median (the first 2 s contained a look-around for F1). |
| `procta/context.py`, `procta/signals.py`, `configs/exam_context.json` | Per-viewpoint threshold overrides (`thresholds`); point T1 uses `head_yaw_thr` 0.12 because F1's real head turn at 3-12 s gave yaw offsets 0.15-0.2 in the wide room view (missed at 0.25). Tuned on Test_1 by inspection; to be validated on a held-out session. |
| `scripts/label_video.py` | Rewritten for groups: seat selection (click or [ ] / - =), keys 6-0 for looking_down, material_exchange and lookalikes, GT format `event_type,start_s,end_s,seat,note`. |
| `scripts/draft_labels.py` | New. Draft GT from a group protocol, shifted by the video second of the hand raise. |
| `procta/evaluation.py`, `scripts/run_offline.py`, `scripts/evaluate_sessions.py` | Seat-aware matching (type AND seat; pairs order-free; type-only when GT has no seat), per-event persistence for targets, lookalike rows never targets, `evaluate_per_seat`, `alert_rows`. |
| `scripts/check_and_run.ps1`, `scripts/check_and_run.sh` | Run tests, start the dashboard, replay Test_1 with the current code. |
| `tests/test_week5.py` | Tests: seat-aware evaluation, draft-label shift, hands in lap with head raised is not looking_down, per-point threshold override. |
| `scripts/summarize_session.py` | New. All four methods x both object detectors on one session -> `results/<name>/summary.md` (+ json); with `--gt` adds per-event and per-seat metrics. |
| `docs/week6_report.html` | New. Week-6 progress report for the supervisor meeting (published as a private claude.ai artifact); numbers from `results/test_1/summary.md` and eye checks of the cited frames. |
| `scripts/dashboard.py` | Priority for repeat activity: per student (seat/track) and session, activity = alerts + repeated sightings (dismissed excluded, exchanges count for both students); 2 = Elevated, 3+ = High; priority pill and row stripe on each alert, 'Students needing attention' table, 'Sort by priority' option. |
| `scripts/metrics_report.py` | New. One HTML metrics sheet (`results/<name>/metrics_report.html`): definitions (TP/FP/FN/precision/recall/F1/FP per hour/delay; why no accuracy), all methods x both detectors, per event and seat, head-yaw threshold before/after, spot checks, simulation, dashboard reviews; with `--gt` fills precision/recall/TP/FP/FN. |
| `results/test_1/manual_checks.json` | Spot checks of Test_1 alerts and moments (outcomes from the eye checks done during Phase 2-4). |
| `docs/meeting_demo.md` | Command sheet for the meeting demo (recorded replay, other methods, live webcam). |
| `procta/events.py` (`RepeatFlagGate`), `procta/config.py`, `procta/temporal.py`, `scripts/live.py`, `scripts/dashboard.py` | Context mode: alert about a student only after 2 confirmed flags (any event type, exchanges count for both seats) within 60 s; a single flag is logged as a `single_flag` observation and its evidence is deleted when it expires. `--min-flags` in live.py, `min_flags` in `run_policy`; clips now follow the episode instead of the event. |
| `tests/test_week5.py` | Tests for the repeat-flag gate (hold, release, pair exchange, expiry) and context vs improved with one head turn. |

## Webots simulation, Phase 1 (2026-11-03)

| file | AI-written change |
|---|---|
| `sim/hall_layout.py` | New. Hall geometry (seats R1S1..R5S6, pairs, aisles, observation points, static camera, clock), student pose table measured with the pose test. |
| `sim/geometry.py` | New. Look-at / axis-angle helpers and pinhole projection in the Webots camera convention. |
| `sim/tools/build_world.py` | New. Generates `sim/worlds/exam_hall.wbt` (walls, windows, doors, ceiling, lights, 30 desks + chairs + students, invigilator, board, clock, G1, static camera, director). |
| `sim/protos/SeatedStudent.proto`, `sim/protos/textures/*` | New. Seated student from the Webots Pedestrian meshes with head/arm joints, face, hair, phone (procedural textures) / calculator / paper in the hand. |
| `sim/tools/build_g1_proto.py`, `sim/tools/fetch_g1.py`, `sim/protos/G1.proto` | New. Official Unitree G1 URDF (pinned commit) -> urdf2webots -> kinematic proto with head camera at the D435 mount. |
| `sim/robot_interface.py` | New. `RobotInterface`, kinematic `WebotsG1`, documented stub `UnitreeG1Real`. |
| `sim/simcfg.py`, `sim/run_webots.ps1` | New. Run configuration, per-controller log files, launcher using the repo venv. |
| `sim/controllers/{g1_patrol,hall_director,static_camera,pose_test}` | New. Phase-1 feasibility route, student poses + speed measurement + screenshots, static camera, pose tuning. |
| `sim/tools/feasibility.py` | New. YOLOv8n-pose + PROCTA phone detectors on the saved frames with projected seat positions; per row / distance report. |
| `sim/worlds/pose_test.wbt`, `sim/README.md`, `pytest.ini`, `.gitignore` | New / changed. Pose-test world, run instructions and results, tests limited to `tests/`, simulation outputs and G1 meshes not in git. |
| `tests/test_sim_phase1.py` | New. Layout, clearances, projection, G1 speed/turn limits and torso limits with a fake Supervisor. |
| `sim/hall_layout.py`, `sim/tools/build_world.py`, `sim/protos/SeatedStudent.proto`, `sim/controllers/*`, `tests/test_sim_phase1.py`, `sim/README.md` | Bigger hall (18 x 16 m) with single desks and 1.25 m clear gaps (user request); every gap a walkable aisle; torso-lean joint so paper can be passed across the gap; idle animation at 8 Hz; tests for the gaps. |

## Webots simulation, Phase 2 (2026-11-03)

| file | AI-written change |
|---|---|
| `sim/perception.py` | New. `yolo` mode (procta Detector + seat by projecting the known seat heads with the camera pose + procta SignalExtractor) and `sim_sensor` mode (Webots Recognition -> NoiseModel -> PROCTA signals, with context notes). |
| `sim/protos/SeatedStudent.proto`, `sim/tools/build_world.py` | Recognition models (student, head; phone/calculator/paper already), invigilator staff badge, Recognition nodes on the G1 and static cameras (`occlusion 2`; `TRUE` made Webots reject the world). |
| `sim/configs/exam_context_sim.json` | New. Exam rules and observation points for the simulated exam. |
| `sim/controllers/g1_patrol/g1_patrol.py`, `sim/controllers/hall_director/hall_director.py` | `perception_check` mode: both perception modes at the feasibility positions, annotated frames. |
| `sim/tools/perception_report.py` | New. Both modes vs the scripted behaviour. |
| `sim/run_webots.ps1` | Batch mode prints the controller logs while running and warns when no controller starts (world failed to load). |
| `tests/test_sim_perception.py` | New. Distance-dependent misses, tiny/hidden objects, head from behind, clock look with/without context, calculator confusion, exchanges (neighbour, invigilator), false-positive rate, seat by projection. |

## Webots simulation, Phase 3 (2026-11-03)

| file | AI-written change |
|---|---|
| `sim/scenario.py` | New. Seeded scenario generator (targets, lookalikes, invigilator walks and hand-overs, dimmed lights, blocked aisle), ground truth in the procta format, invigilator pose along its path, tuning / test seed ranges. |
| `sim/controllers/hall_director/hall_director.py` | Rewritten. Scenario playback: student poses blended at 3.5 rad/s with held objects, invigilator walking with a gait, light dimming, the bag imported into an aisle, event photos; writes scenario + ground truth. |
| `tests/test_sim_scenario.py` | New. Determinism, disjoint seed sets, counts / durations / back rows, one action per seat, side-neighbour exchanges, GT read by procta evaluation (perfect alerts = 1.0, lookalike alert = false alarm), invigilator paths in the aisles, challenges. |

## Webots simulation, Phase 4 (2026-11-03)

| file | AI-written change |
|---|---|
| `sim/navigation.py` | New. Aisle graph (shortest path, blocked edges, temporary node), occluders on the line of sight, view score, best permitted point for a seat. |
| `sim/pipeline.py` | New. Conditions S/A/B/C on the unchanged PROCTA alerters + consolidation; alerts.db records with robot pose, evidence image, clip; alerts.csv; robot metrics. |
| `sim/active.py` | New. Active re-observation policy: uncertainty reasons, extend / walk to the best point / leave, confirm or reject, budget per loop. |
| `sim/brain.py` | New. G1 patrol state machine (PATROL / OBSERVE / RE-OBSERVE / CONFIRMED / REJECTED / BLOCKED), pause-and-look, blocked-aisle re-routing, waiting for the invigilator, backward walking, trace + per-frame signal log, display snapshots. |
| `sim/hud.py` | New. In-sim display (camera + boxes + progress bars + alerts + state) and map, pasted into Webots Displays. |
| `sim/hall_layout.py`, `sim/robot_interface.py`, `sim/perception.py`, `sim/scenario.py` | Points face the students, re-observation points R1-R4, patrol order; `move_to(..., backward)`; bursty misses + retuned noise (seed 1); longer target events. |
| `sim/controllers/*`, `sim/tools/build_world.py` | Scenario mode runs the brain (A/B/C) or the static pipeline (S); static camera display; recognisable bag. |
| `sim/tools/eval_run.py`, `sim/tools/signal_coverage.py` | New. Score a run with procta/evaluation.py; per-event signal coverage. |
| `tests/test_sim_decision.py` | New. Edge clearance, routing around a blocked aisle, best view, uncertainty reasons, extend-then-walk with budget, confirm / reject, pipeline B (one alert after 3 s, consolidation, robot pose in alerts.db) and A (every onset). |

## Webots simulation, Phase 5 (2026-11-03)

| file | AI-written change |
|---|---|
| `sim/tools/run_batch.py`, `sim/tools/summarize_sim.py`, `sim/tools/sim_dashboard.py`, `sim/tools/compose_demo.py` | New. Resumable batch runner, summary with procta/evaluation.py (per condition / event / lookalike / robot / seed), one-page dashboard, demo video composition. |
| `sim/brain.py`, `sim/active.py` | Forward walking with sideways torso look (user request), pause when leaving an unconfirmed candidate (tuned on seeds 1-3), one cheap look per candidate then walk closer, already-known bag not re-detected, pause count. |
| `sim/scenario.py`, `sim/controllers/*`, `sim/robot_interface.py` | Demo scenario, follow-cam movie recording, start point / teleport for the demo, display switch for batch runs. |
| `sim/tools/build_world.py` | Grey floor (user request). |
| `tests/test_sim_decision.py` | One cheap look per candidate, drop for 30 s when nothing better is reachable. |

## Webots simulation, editable + overview strategy (2026-11-03)

| file | AI-written change |
|---|---|
| `sim/settings.py`, `sim/configs/{hall,robot,sensor}.json` | New. Editable settings with defaults and typo checks; hall layout, robot (strategy, start point, speeds, camera, sweeps, active thresholds) and sensor noise read from them. |
| `sim/hall_layout.py` | Derived from hall.json (any rows / seats / gap); overview point P0; points derived from the layout. |
| `sim/scenario_files.py`, `sim/scenarios/example.json`, `sim/scenarios/demo.json`, `sim/scenario.py` | New. Hand-editable scenario files (validated, ground truth derived, save from a generated seed); `resolve()` used by all controllers. |
| `sim/run.py` | New. One command: run / watch / compare conditions on a scenario file or seed, create or check scenario files, rebuild the world after hall / robot changes. |
| `sim/brain.py`, `sim/hud.py`, `sim/controllers/*`, `sim/robot_interface.py`, `sim/perception.py`, `sim/active.py`, `sim/tools/build_world.py` | Overview strategy (OVERVIEW state: sweep from the front, look, investigate, return), settings plumbing, scenario files in the controllers. |
| `sim/tools/summarize_sim.py`, `sim/tools/sim_dashboard.py`, `sim/README.md` | Strategy in the summary, overview-vs-patrol table in the dashboard, editing guide, why the camera catches little. |
| `tests/test_sim_editable.py` | New. Settings merge / typos, example scenario, every scenario-file error reported, round trip, resolve, a 4 x 4 hall. |

## Webots simulation, smart overview strategy + live HUD (2026-11-03)

| file | AI-written change |
|---|---|
| `sim/brain.py`, `sim/active.py` | Overview first: look at near candidates (<= 6 m), walk to far or unconfirmed ones only when convincing (seen >= 1.2 s, conf >= 0.4); camera kept on the target while walking, early CONFIRMED; chain to the next candidate before returning to P0; decision log. |
| `sim/perception.py`, `sim/settings.py`, `sim/configs/*.json` | Head-direction tracking (exponential smoothing), new active / sensor settings. |
| `sim/hud.py`, `sim/controllers/g1_patrol/g1_patrol.py`, `sim/controllers/static_camera/static_camera.py` | Decision panel on the in-sim display; display always drawn when Webots is not in fast mode (black HUD fix). |
| `sim/tools/run_batch.py`, `sim/tools/sim_dashboard.py`, `sim/README.md` | `--strategy` option, archive path, re-run results for both strategies. |
| `tests/test_sim_decision.py`, `tests/test_sim_perception.py` | Walks only for convincing candidates; tracked head direction flickers less. |

## Webots simulation, annotated demo video (2026-11-04)

| file | AI-written change |
|---|---|
| `sim/scenarios/showcase.json` | New. Demo exam with easy and hard cases (near / far, short exchange, occlusion by the invigilator, dim light, simultaneous events, lookalikes). |
| `sim/tools/compose_demo.py` | Rewritten: 1920x1080 video with camera HUD, 3D view, outcome captions, map, per-event timeline and status with miss reasons, score, decision log, intro and closing card with a B comparison. |
| `sim/brain.py` | Writes `decisions.tsv` (every decision) and, in snapshot runs, `view.tsv` (seats in view per frame). |
| `sim/controllers/hall_director/hall_director.py` | Follow camera kept inside the hall. |
| `sim/README.md` | Demo section: what it picked up well / struggled with, how to record. |

## Webots simulation, scenario editor (2026-11-04)

| file | AI-written change |
|---|---|
| `sim/editor.py`, `sim_editor.bat` | New. Tkinter editor: hall plan, per-student actions, situations, save + validate, start / stop Webots, live per-event result and decision log. |
| `tests/test_sim_editor.py` | New. Every editor action is a valid scenario kind. |
| `docs/meeting_demo.md`, `sim/README.md` | Editor and file-opening instructions. |

## Project overview (4 Nov 2026)

| file | AI-written change |
|---|---|
| `docs/project_overview.md` | New. All runs and tests so far (webcam, noise simulation, Test_1, Webots), what each tested, the results copied from the results files, and how they answer the research question; open gaps. |

## Experiment: frame-level vs temporal vs PROCTA on one robot run (7 Nov 2026)

| file | AI-written change |
|---|---|
| `sim/experiment.py` | New. Exam generator: fixed roles (4 cheaters incl. repeated behaviour, 6 innocent lookalikes), 4 categories, seats dealt like cards, separate tuning / test seeds, 120 s. |
| `sim/pipeline.py` | Condition P: the same frames go to three rules (frame-level, temporal only, PROCTA = temporal + context with head-turn repeat rule); one alerts file per rule; "hands below the desk" cue tracker for the robot. |
| `sim/perception.py` | Raw and context-filtered detections in one pass; desk objects mistaken for a phone; context memory of recognised desk objects; hidden lap phone; hands-below-desk cue. |
| `sim/hall_layout.py` | Lap poses, side points beside every student, desk / front-panel line-of-sight check, lap visibility rule, desk objects. |
| `sim/active.py`, `sim/brain.py`, `sim/robot_interface.py` | Robot: walk beside the student for a hidden phone, camera tilt at the lap, keep watching after a first head turn, settle after a decision, repeat looks. |
| `sim/navigation.py`, `sim/scenario.py`, `sim/scenario_files.py`, `sim/settings.py`, `sim/configs/robot.json` | Side points in the aisle graph; exam metadata; new kinds (hidden phone, hands in lap, single look); new sensor / robot settings. |
| `sim/protos/SeatedStudent.proto`, `sim/tools/build_world.py`, `sim/worlds/pose_test.wbt`, `sim/controllers/pose_test/pose_test.py` | Hand marker, desk objects, desk front panels; lap visibility test. |
| `sim/tools/run_batch.py`, `sim/tools/summarize_exp.py`, `sim/tools/exp_report.py` | Batch mode `--experiment`; scoring (incidents, false alerts, innocents, chance hits, 95 % CI); HTML report. |
| `sim/editor.py`, `sim/tools/compose_demo.py`, `sim/scenarios/showcase_exp.json` | Editor actions and condition P; demo exam for the experiment. |
| `tests/test_sim_experiment.py`, `tests/test_sim_decision.py` | New experiment tests; decision tests pinned to the condition-C parameters, graph test updated for side points. |
| `docs/experiment.md` | New. Experiment design, robot behaviour, scoring, results. |

## Dashboard alarm and fresh start (7 Nov 2026)

| file | AI-written change |
|---|---|
| `scripts/dashboard.py` | Alarm on every new alert (banner, flashing title, beep after "Sound on"); `--fresh` and a "Start fresh" button (old log archived to `results/alerts_archive/`). |
| `sim/editor.py` | Starts the dashboard and opens the browser when a simulation is launched, if it is not running. |
| `sim/controllers/g1_patrol/g1_patrol.py`, `sim/tools/run_batch.py` | Batch runs keep their alert log in their own folder, not on the live dashboard. |
| `tests/test_week5.py`, `.gitignore` | Fresh-start test; alert archive and per-run logs never go to git. |
| `sim/tools/build_world.py`, `sim/worlds/exam_hall.wbt` | Desks: white table top, black legs, frame and front panel (8 Nov 2026). |

## Open desks, calculator under the desk, new demo (8 Nov 2026)

| file | AI-written change |
|---|---|
| `sim/hall_layout.py`, `sim/tools/build_world.py`, `sim/worlds/exam_hall.wbt` | Front panels removed (`FRONT_PANELS = False`); the lap is hidden by the desk top and the body (side rule unchanged). |
| `sim/scenario_files.py`, `sim/editor.py` | New lookalike kind `calculator_lap` (calculator held under the desk); editor opens `demo_exam`. |
| `sim/scenarios/demo_exam.json` | New demo exam: 240 s, 6 cheaters, 8 lookalikes. |
| `sim/tools/compose_demo.py` | Calculator-under-desk labels; "checked from the side" only when the robot walked there. |
| `tests/test_sim_editor.py` | Seat formula fits 16 editor actions. |
| `docs/meeting_demo.md`, `sim/README.md` | New demo timeline and paths. |
| `docs/experiment.md`, `results/sim_exp_v2/` | Rerun of the 20 test exams with open desks (robustness check) and its analysis. |

## Handoff: common labels, adapters, evaluate.py (14 Nov 2026)

| file | AI-written change |
|---|---|
| `docs/PROCTA_HANDOFF.md` | The handoff, saved as given (plus a pointer to the status file). |
| `procta/labels.py`, `procta/adapters/procta_gt.py`, `procta/adapters/oep.py` | Common label format; adapters for PROCTA / Webots ground truth and OEP `gt.txt`. |
| `procta/event_eval.py`, `scripts/evaluate.py` | Handoff metrics: event precision / recall, false alerts per hour, duplicates, delay median / p90, per event and dataset, bootstrap CI, look-alike breakdown. |
| `tests/test_event_eval.py` | Matching, duplicates, look-alike attribution, bootstrap, label files, OEP parser. |
| `results/eval/` | Webots experiments scored with the handoff metrics. |
| `docs/handoff_status.md`, `docs/dataset_requests.md` | Task status, mapping of B0-B3 to the existing modes, deviations; access request drafts. |
| `scripts/eval_mendeley_headpose.py`, `results/eval/mendeley/summary.md` | Head-direction check on the Mendeley online-exam dataset (15,048 frames, 3 subjects). |
| `docs/external_evidence.md` | Report on external datasets (D1 Mendeley) and studies (S1 Ahmad & Refik 2022), with the design table. |
| `scripts/eval_hussein.py`, `scripts/hussein_clip.py`, `results/eval/hussein/*.md` | Hussein et al. (2022) dataset: frame-level vs temporal, split by participant; explainer clip kept local. |
| `sim/experiment.py`, `sim/hall_layout.py`, `sim/controllers/hall_director/hall_director.py`, `sim/perception.py`, `sim/pipeline.py`, `sim/brain.py`, `sim/scenario*.py`, `sim/editor.py`, `sim/tools/*`, `sim/scenarios/demo_v3.json` | Experiment v3: everyday movements + small continuous motion, detector confusions, peek cheater, Ahmad & Refik rule, PROCTA peek path, multiview robot strategy, 180 s exams (17 Nov 2026). |
| `scripts/make_report.py` (hall/robot table) | Reasoning for student count, desk spacing, layout, lighting, robot speed, viewpoints and camera, backed by JCQ ICE 2026-27, Bohannon 1997, Unitree G1 and Intel D435i specifications (15 Nov 2026). |
| `scripts/make_report.py` (study comparison) | Study-by-study table (setting, students, cheating share, session length, camera, conditions, look-alikes) and reasoning for student count, cheater count, behaviours, durations, look-alikes, exam length and conditions, each citing the studies used (15 Nov 2026). |
| `sim/hall_layout.py`, `sim/experiment.py`, `sim/scenario*.py`, `sim/editor.py`, hall_director, g1_patrol, `sim/tools/run_batch.py`, `summarize_exp.py`, `confusion_exp.py`, test | Editable student count: fewer students leave desks empty (occupied_seats), same five cheaters; editor "students" box; `run_batch --students N` (15 Nov 2026). |
| `sim/tools/miss_breakdown.py`, `scripts/make_report.py` (section 4.2), `docs/experiment.md` section 10 | 15-student experiment: scoring of misses, report section with 30 vs 15 comparison and confusion matrices (15 Nov 2026). |
| `scripts/make_report.py` (section 4.2 rewrite), `sim/editor.py` (start file, everyday-movements checkbox), `sim/scenarios/demo_15_students.json` | Clearer 15-student section with background, seat maps, glossary; editor opens a given scenario and keeps everyday movements (15 Nov 2026). |
| `procta/dashboard/*` (server, store, frames, client, hook, templates, static), `scripts/fake_alerts.py`, `scripts/decision_summary.py`, `scripts/phone_screenshots.py`, `tests/test_mobile_dashboard.py`, hooks in `sim/pipeline.py` and `scripts/live.py`, README "Phone dashboard" | Mobile invigilator dashboard: QR join, alerts only (3 frames, seat, OK / Ignore), decisions.csv and B0 vs B3 summary (21 Nov 2026). |
| `sim/protos/SeatedStudent.proto`, `sim/tools/build_world.py`, `sim/hall_layout.py`, `sim/controllers/hall_director/hall_director.py`, `sim/scenario*.py`, `sim/perception.py`, `sim/settings.py`, `sim/brain.py`, `sim/pipeline.py`, `sim/editor.py`, `sim/tools/compose_demo.py`, `sim/scenarios/demo_v4.json`, tests | Environment v4: clothes / hair variety, human-like motion, realistic cheating (phone between the knees, cheat sheet, peeks), new false alarms (restless looker, borrowing a pen), head-down cue (21 Nov 2026). |
