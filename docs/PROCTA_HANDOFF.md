# PROCTA – Handoff for Claude Code

Put this file in the project root (or paste it as your first message). It summarises where the thesis stands, what the supervisor asked for, and what to build next. Full literature review: https://claude.ai/artifact/9YrVLEeEuCisVRGxcP8vPB

Status of each task in this repository: see `docs/handoff_status.md`.

## 1. Project

- **Thesis:** PROCTA – Intelligent Robotic Exam Proctor for Suspicious Activity Detection (supervisor: Slim Abdennadher).
- **Robot:** Unitree humanoid. Work is done in **Webots** first, then on the real robot.
- **Existing code:** `procta_live_baseline.py` – live webcam pipeline: YOLOv8n detection (person, cell phone) + YOLOv8n-pose, ByteTrack via `model.track()`, phone-in-hand / phone-on-desk / body movement (velocity, px/s) / seat drift, 3 s persistence filter, CSV event log. A Webots simulation already exists in this workspace with first numbers.

## 2. What the supervisor wants for the next meeting

1. Comparison of the closest existing methods and the gap PROCTA addresses.
2. Dataset suitability table and a justified selection.
3. Working demo + preliminary comparison: **basic detector vs proposed method**.
4. Results with **event precision, event recall, false alerts per hour, duplicate reports, detection delay**.
5. Algorithm tested on **several datasets**, each with a clear score.
6. Focus events: **phone interaction, material exchange, gaze-related behaviour**. Gaze = **head direction**, not eye gaze. A single glance must never be an alert.
7. Every alert = timestamped evidence for an invigilator: reason + uncertainty.

## 3. Research question and contribution (agreed framing)

**RQ:** Can temporal confirmation, contextual information and consolidation of repeated detections reduce false alerts per hour while keeping useful event recall?

**Contribution:** not a new detector. A verification layer on top of YOLOv8 det + pose that turns noisy frame detections into few, reviewable evidence packets, measured at the event level across multiple datasets and on a robot.

**Gap:** robot-invigilator papers (Mubin 2020, Ahmad 2021, Ahmad & Refik 2022 – Nao) study deterrence/perception and never measure detection accuracy; vision papers (OEP, CHEESE, AutoOEP, Hussein 2022, Moyo 2023, Xu 2025, Cheatomaly 2026) report frame/clip accuracy, and only OEP reports false alarms over time (0.2 per cheat-free minute ≈ 12/hour at 80% instance recall).

## 4. Event definitions (implement exactly)

| Event | Fires when | Look-alikes to reject |
|---|---|---|
| E1 Phone interaction | Phone box within reach of a wrist keypoint of the same track, or head pitched down at a phone in lap zone; true in ≥70% of frames over 3 s | Calculator, phone untouched, watch |
| E1b Phone visible | Phone on desk, no wrist nearby, ≥10 s → low-priority notice, not an alert | Phone allowed face-down |
| E2 Material exchange | Wrists of two *student* tracks within threshold across the seat boundary ≥1 s, or object box crosses boundary | Invigilator handing paper, stretching, rearranging own papers |
| E3 Head-direction deviation | Head yaw points at a neighbour's desk zone: ≥3 deviations of ≥1 s within 30 s, or one ≥5 s | Clock, board, invigilator, neck stretch |

Evidence packet fields: `start, end, seat/track_id, event, rule_fired (reason), confidence, uncertainty_note, keyframes[3]`.

## 5. Configurations to compare (ablation)

| Config | Adds |
|---|---|
| B0 Basic | Per-frame rules, alert on any true frame (5 s cooldown per student) |
| B1 | + temporal confirmation (≥70% of frames over 3 s, 2 s hysteresis to close) |
| B2 | + context (seat zones, allowed-object list, direction target, invigilator exclusion) |
| B3 Full PROCTA | + consolidation (one open alert per student+event; repeats within 30 s extend it) |

Hypothesis: B3 cuts false alerts/hour ≥50% vs B0, recall loss ≤10 points, median delay <5 s.

## 6. Metrics (write `evaluate.py`)

- Match: alert = TP if it overlaps a GT interval of same student + event, ±2 s tolerance; each GT matched at most once.
- Event precision = matched alerts / all alerts. Event recall = matched GT / all GT.
- **False alerts per hour** = unmatched alerts / footage hours (primary).
- Duplicates = extra alerts on already-matched GT / matched GT.
- Delay = alert time − GT start (median, p90).
- Report per event type and **per dataset, never pooled**; FA/hour-vs-recall curve over the main threshold; 95% bootstrap CI over sessions; look-alike breakdown; FPS.

## 7. Datasets – what to do with each

| Dataset | Use | Access | Notes |
|---|---|---|---|
| **OEP** (MSU) | Temporal metrics benchmark (E1, E3) | Public: https://cvlab.cse.msu.edu/oep-dataset.html (Kaggle mirror `raajanwankhade/oep-dataset`) | 24 subjects, ~17 min each, webcam+wearcam 640×480 25 fps, `gt.txt` with start/end/type per cheat instance (5 types). Use webcam stream only. Only phone instances are rare (~4%). |
| **Cheatomaly** | In-person E1/E2 cross-dataset test | On request: elmehdi.alaouimrani@usmba.ac.ma | 94 classroom CCTV videos 1080p 30 fps; frame-level intervals on 46 test videos; labels per video, not per student. |
| **Hussein et al. 2022** | Fallback in-person E1–E3 | On request from authors (Hashemite Univ.) | 37 short staged sequences, 8 actors, 5 classes. |
| **SCB-Dataset** | Fine-tune YOLOv8 phone / head-turn at classroom angles | Public: https://github.com/Whiffe/SCB-dataset | Images only, YOLO labels. |
| **Mendeley Cheating Scenario** | Sanity-check head-direction module | Public CC BY 4.0: https://data.mendeley.com/datasets/mjrfmvsh7d/1 | 3 subjects, 15k images. |
| **Own staged mock exams** | Main test set (robot viewpoint + look-alikes) | Record | 4–6 people, 30–40 min sessions; scripts for E1×50, E2×40, E3×50, calculator×30, papers×30, clock/board×40, stretch×30, invigilator×15, ≥2 h normal. Per-student interval labels, two annotators. |

## 8. Tasks for Claude Code, in order

1. **Refactor** `procta_live_baseline.py` so the pipeline runs on a video file or Webots camera, not just the webcam, and so B0–B3 are switchable flags.
2. **Common label format** (`labels/<session>.csv`: `student_id,event,start_s,end_s,lookalike_tag`) and **adapters**: `adapters/oep.py` (parse `gt.txt`, map "Search Phone"/"Call friend" → E1, "Ask friend" → E3 proxy), `adapters/cheatomaly.py`, `adapters/staged.py`.
3. **`evaluate.py`** implementing section 6, outputting one results table per dataset (CSV + markdown).
4. **Run B0–B3 on OEP** (download now) and on the Webots sessions; fill the results table.
5. **Fine-tune YOLOv8n on SCB** phone class; re-run and report the difference.
6. Add Cheatomaly/Hussein runs once access arrives.
7. Paste numbers into the "Preliminary results" table of the doc.

## 9. Research still to do

- Draft access-request emails to the Cheatomaly and Hussein authors.
- Look for more in-person exam datasets with per-student temporal labels and more robot/social-robot invigilation work (Hoffman 2015, Petisca 2020/2022 on robot presence and honesty).
- Find head-pose estimators that work at 2–4 m (e.g. from pose keypoints vs face landmarks) and justify the choice.
- Keep the thesis claim narrow: PROCTA reports observable behaviour for human review; it never labels a student as cheating.

## 10. Environment notes

- Windows; use `py` to create the venv (`py -m venv venv`, `venv\Scripts\Activate.ps1`), then `python` works inside it.
- Laptop CPU: use `imgsz=416`, run detection every 2nd frame, pose every frame.
