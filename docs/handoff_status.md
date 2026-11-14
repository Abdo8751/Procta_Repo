# Handoff status (14 Nov 2026)

Status of each task in `docs/PROCTA_HANDOFF.md` against this repository.

## Tasks (handoff section 8)

| # | Task | Status |
|---|---|---|
| 1 | Pipeline on video file / Webots camera, B0-B3 switchable | **Mostly exists.** `scripts/live.py --video <file>` replays a video as the live camera (`--detections` for saved detections); the Webots robot runs the same rules (`sim/pipeline.py`). Switchable modes: `--mode frame / baseline / improved / context`. B2 (context without consolidation) does not exist yet, see below. |
| 2 | Common label format + adapters | **Done:** `procta/labels.py` (`student_id,event,start_s,end_s,lookalike_tag[,incident]`); `procta/adapters/procta_gt.py` (own labels and Webots ground truth); `procta/adapters/oep.py` (`gt.txt` parser). **Open:** `cheatomaly.py`, `hussein`: the annotation format is unknown until access is granted. |
| 3 | `evaluate.py` (section 6) | **Done:** `scripts/evaluate.py` + `procta/event_eval.py`: +-2 s overlap matching, each event matched once, precision, recall, false alerts / hour, duplicates / match, delay median + p90, per event and per dataset, 95 % bootstrap CI over sessions, look-alike breakdown. **Open:** FA/hour-vs-recall curve over the threshold (needs re-running the rules on saved detections per threshold), FPS. |
| 4 | Run B0-B3 on OEP and Webots | **Webots done** (2 datasets: `results/eval/results.md`). **OEP blocked:** the download needs a decision (see below). |
| 5 | Fine-tune YOLOv8n on SCB | Not started (public data; CPU training is slow - a few hours for a small run). |
| 6 | Cheatomaly / Hussein | Waiting for access; request emails drafted in `docs/dataset_requests.md`. |
| 7 | Preliminary results table | Webots numbers below; OEP to follow. |

## How the existing modes map to B0-B3

| Handoff | This repository | Difference |
|---|---|---|
| B0 basic | `frame` (sim: frame-level rule) | no 5 s cooldown: every frame alerts |
| B1 + temporal | `baseline` (3 s persistence) | positive share 60 % (handoff: 70 %), 1 s gap tolerance (handoff: 2 s hysteresis) |
| B2 + context | - | missing: context is only available together with consolidation |
| B3 full | `context` (sim: PROCTA rule) | the order differs: here consolidation is added before context (`improved` = temporal + consolidation) |

## Event definitions: where the code differs from section 4

* **E3 head direction:** the code alerts after **2** confirmed turns of >= 3 s within 60 s; the handoff asks for
  >= 3 deviations of >= 1 s within 30 s, or one >= 5 s. A single glance never alerts in either version.
* **E1 phone:** persistence 1.5 s in the robot experiment, 3 s in the live pipeline; the handoff says 3 s at 70 %.
* **E1b phone visible:** `phone_on_desk` exists as an event type, not yet as a low-priority notice.
* **Evidence packet:** alerts carry time, seat, event, confidence, still image and clips, and the dashboard shows
  the reason; `uncertainty_note` and 3 keyframes are not separate fields yet.

Changing E3 or the persistence values changes the rules behind the reported Webots experiment, so they should be
switched on as a new configuration and re-run on the tuning seeds first, not edited in place.

## Webots results in the handoff metrics (`results/eval/results.md`)

20 test exams each, 40 min of footage per run. Configurations as mapped above.

| Dataset | Config | Precision | Recall | False alerts / h | Duplicates / match | Delay median (s) |
|---|---|---|---|---|---|---|
| Webots, front panels | B0 frame-level | 0.00 | 0.76 | 24,059 | 7.85 | 2.7 |
| | temporal + consolidation | 0.57 | 0.26 | 24.0 | 0.00 | 11.4 |
| | B3 full PROCTA | 1.00 | 0.26 | 0.0 | 0.00 | 19.6 |
| Webots, open desks | B0 frame-level | 0.00 | 0.78 | 24,048 | 7.79 | 1.7 |
| | temporal + consolidation | 0.57 | 0.29 | 25.5 | 0.00 | 18.7 |
| | B3 full PROCTA | 0.95 | 0.24 | 1.5 | 0.00 | 19.6 |

Against the handoff hypothesis: false alerts / hour drop by far more than 50 %, but recall drops by about
50 points (not <= 10) and the median delay is ~20 s (not < 5 s). In the simulation the recall loss comes mainly
from what the single robot can see (docs/experiment.md, section 7), and the delay from the walk to the student.

## Decisions needed

1. **OEP download:** the Kaggle mirror is about 12 GB and needs a Kaggle account API key; the MSU page did not
   respond. The dataset's terms of use should be checked first (the mirror lists the licence as "unknown").
2. **E3 rule and B2:** add the handoff's E3 rule and a B2 configuration as new options (recommended), or replace
   the current rules.
