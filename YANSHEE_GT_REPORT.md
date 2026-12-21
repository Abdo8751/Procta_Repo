# Yanshee run3: frozen-gap limit, draft ground truth, evaluation, head-threshold sweep

Session: `run3_20261210-163639` (5 min 48 s, static head, one view, 2 volunteers S1 and S2).
Code: `yanshee/` in this repo. Commits are local only (not pushed).

> **The ground truth used below is a DRAFT that Claude made from the video. It has not been checked by a human.**
> Every recall, precision and false-alert figure in this report depends on it. Treat these figures as provisional
> until you have reviewed and corrected `yanshee/ground_truth/run3_ground_truth_DRAFT.csv` and re-run step 4.

---

## Summary

### What changed in the code

| Commit | Change |
|---|---|
| `4d242f8` Add maximum frozen-evidence gap (30 s) | `MAX_FROZEN_GAP_S = 30.0` in `config.py` (`VerifierSettings.max_frozen_gap_s`). If a view was not observed for more than 30 s, `verifier.py` closes its open alerts at the moment the view was last seen and discards its evidence: windows, head runs and counted deviations. Before this change, evidence stayed frozen for any length of time. Per-student head baselines are kept, because they are calibration, not evidence. 2 new tests. |
| `5ad3085` Add unique-alert precision | `evaluate.py` gains the metric `unique_precision` = first alert per event / all alerts (duplicates count as wrong), next to `precision` (duplicates count as correct). 1 new test. |
| `bca1ae7` sweep.py `--head-ratio` | `tools/sweep.py --head-ratio LO HI STEP` re-runs B1–B3 from `observations.csv` for each `head_turn_ratio` (on copies of the settings; `config.py` stays at 0.28). `replay.run_from_obs` takes an optional `detection=` argument. |
| `0021f9c` Editable left / right / down head thresholds | Added after your request. Separate thresholds for **left**, **right** and **down**, editable live in the demo panel. Details below. **The defaults do not change any result:** left = right = 0.28, down = off. 9 new tests. |

All tests: **55 passed** (43 before this work, plus 2 + 1 + 9 new).

### The new numbers (run3)

- **Alert counts are unchanged** with the frozen-gap limit: B0 = 58, B1 = 15, B2 = 14, B3 = 11. The longest stream gap in run3 is 17.6 s, which is below the 30 s limit, so the limit never triggered.
- **Draft-ground-truth evaluation** (all 16 labelled events; high- and low-confidence labels):

| Config | Recall | Alerts | Precision (dups correct) | Unique precision | Dups / event | False alerts / h |
|---|---|---|---|---|---|---|
| B0 | 15/16 = 0.94 | 58 | 0.47 | 0.26 | 0.80 | 320 |
| B1 | 10/16 = 0.62 | 15 | 0.67 | 0.67 | 0.00 | 52 |
| B2 | 10/16 = 0.62 | 14 | 0.71 | 0.71 | 0.00 | 41 |
| B3 | 8/16 = 0.50 | 11 | 0.73 | 0.73 | 0.00 | 31 |

- **Head threshold:** with this single session, 0.28 lies on a plateau. Depending on the configuration and the label set, the "best" value falls anywhere between 0.19 and 0.38. Neighbouring values differ by 1–3 alerts, and in 5.8 min one false alert is 10.3 per hour. This data gives no reason to change 0.28.

### Thesis sentences that need to change

The quotes below are from `PROCTA_Thesis_Full_Draft (2).docx`. The section numbers are those of that draft.

1. **Section 4.5.4 (Observed Time on a Moving Camera):** *"Evidence collected for a student before the robot turned away is frozen, neither reset nor counted as negative, and continues when the student is seen again."*
   → add: *"... for at most 30 s; if a view has not been observed for longer than that, its open alerts are closed at the moment it was last seen and its evidence is discarded."*
2. **Section 2.8.2, Eq. (2.4) (Precision):** the text defines only Precision = A_real / A (duplicates counted as correct).
   → add *"Unique-alert precision = TP / A, which counts duplicates as wrong"* and use it next to precision in the Yanshee table.
3. **Section 5.3, paragraph after Table 5.4:** *"No ground-truth keys were pressed in this session, so precision, recall, false alerts per hour and delay cannot be computed for it, and the reduction can be stated only as a reduction in review load."*
   → replace with a sentence saying that the ground truth was annotated afterwards from the video (by you, after reviewing the draft), followed by the reviewed numbers. With the current draft that would be: B3 recall 8/16 (Wilson 95% CI 0.28–0.72), precision 0.73, 31 false alerts per hour; B0 recall 15/16, precision 0.47 (unique 0.26), 320 false alerts per hour.
4. **Section 5.1.2:** *"The Yanshee thresholds were fixed before the session was recorded."* This is still true. If you report the sweep, add: *"A post-hoc sweep of the head-turn threshold on the same session (Appendix / Figure X) is indicative only, because it is tuned and tested on the same data; the threshold was not changed."*
5. **Section 5.3, sentence about the alerts:** *"PROCTA (B3) raised 11 alerts, 81% fewer than the frame-level rule"* and the counts 58 / 15 / 14 / 11 stay correct. No change is needed.
6. **New limitation, for the discussion of the Yanshee results:** with consolidation, B3 extends an open alert when a student repeats a behaviour. The evaluation (Section 2.8.1) matches alerts by *opening* time. Two clear head turns (S1 at 48–60 s and S2 at 312–320 s) are inside extended B3 alerts, yet they count as missed. Under an overlap-based match, B3 recall would be 10/16. Suggested sentence: *"Because alerts are matched by their opening time, behaviour that falls inside an alert extended by consolidation counts as missed, which understates the recall of B3."*
7. **Table 4.2, "Head-turn threshold: Deviation from baseline > 0.28":** still correct as the default. Mention the left/right/down options only if you describe the demo panel. The optional "head down" rule was **not** used for any result.

---

## Step 1 – Maximum frozen-evidence gap

**Implementation** (`yanshee/procta_yanshee/verifier.py`, `config.py`):
- `update()` checks the gap since the view was last observed. If it exceeds `max_frozen_gap_s` (30 s), it calls `_expire_view()`:
  - every stream of that view is removed
  - an open alert is closed with `close_t` set to the last time the view was seen
  - `frozen_expired` is incremented
- The next observation then starts from empty evidence. Gaps up to 30 s behave exactly as before: the evidence is frozen and then resumes.

**Tests** (`yanshee/tests/test_verifier.py`):
- `test_frozen_evidence_older_than_max_gap_is_discarded`:
  - away for 8 s: the evidence resumes, and the alert opens no later than 14.8 s
  - away for 40 s: the evidence is discarded, and the alert needs a fresh window (it opens at least 2.3 s after the return); `frozen_expired == 1`
- `test_open_alert_closed_at_last_sighting_when_view_unobserved_too_long`: B2, away for 45 s. The first alert closes at about 9.9 s (the last sighting), and the student gets a new alert after the return.

**Result:** `pytest`: 45 passed at this commit; 55 passed after all later commits.

## Step 2 – Re-run of run3

`python replay.py sessions/run3_20261210-163639 --from-obs` with the new code:

| | B0 | B1 | B2 | B3 |
|---|---|---|---|---|
| Before | 58 | 15 | 14 | 11 |
| After the frozen-gap limit | **58** | **15** | **14** | **11** |

The counts are unchanged:
- `frozen_expired` = 0 in every configuration.
- run3 used one view only (static head). Its longest gap between processed frames is 17.6 s, at about 215–232 s, when the camera dropped out. That is less than 30 s.
- The limit can only matter for scanning sessions or longer dropouts.

Cross-check: a full replay with YOLO re-detection on `video.mp4` gives 59 / 12 / 13 / 9. It differs because it re-detects on the compressed video, and ByteTrack hands out different identities. The `--from-obs` numbers repeat exactly what the live run saw and are the ones to report. After the check, the alert files were restored to the `--from-obs` version.

## Step 3 – Draft ground truth (DRAFT, needs your review)

**Files:**
- `yanshee/ground_truth/run3_ground_truth_DRAFT.csv` (committed; seat labels only, no personal data)
- the same file inside the session as `ground_truth_DRAFT.csv`, and as `gt.csv` so that `evaluate.py` reads it (git-ignored)

**Format:** the `evaluate.py` columns `seat, event, start_t, end_t` (epoch seconds = `t_begin` + seconds), plus:
- `label_id`
- `start_s`, `end_s` (seconds from the start of the recording)
- `confidence` (high / low)
- `evidence`: what was seen, with the timestamps used
- `track_ids`

`evaluate.py` ignores the extra columns.

**Frames to check:** `yanshee/sessions/run3_20261210-163639/gt_draft_frames/<label>.jpg`. There is one strip per label, showing the start, middle and end frame, with the label, confidence and evidence printed on it. These contain faces: they are git-ignored and must stay on the laptop.

**How the labels were made:**
- I went through contact sheets of the video: every 6 s overall, then denser around candidates.
- Each candidate was cross-checked against the raw `head_ratio` in `observations.csv`.
- Labels are not derived from the alerts.

Who is who:
- **S1** is the man: tracker ids 1 → 5 (an identity switch at about 133 s), seen during 0–349 s.
- **S2** is the woman: tracker id 12; she enters at about 270 s and sits down at about 280 s.
- The third identity in `meta.json` was a data-entry mistake (as you said) and is ignored.
- A person walking through the picture at 133–134 s was not labelled.

**Events (16): E1 phone = 7, E3 head = 9. High confidence: 8.**

| id | seat | event | s | conf | evidence |
|---|---|---|---|---|---|
| E1-01 | S1 | phone | 24.8–26.2 | low | phone raised to the face for ~1 s (25.3 s) |
| E1-02 | S1 | phone | 41.0–48.5 | high | phone held in both hands (43.5, 46.2 s) |
| E1-03 | S1 | phone | 79.5–103.0 | high | phone in hands, looking down at it (80, 88.8, 94.5, 100.2 s) |
| E1-04 | S1 | phone | 118.5–147.0 | high | phone in hands (119.6, 122.4, 136.4–146.2 s); leaning out of view 127–131 s |
| E1-05 | S1 | phone | 162.0–174.0 | low | dark object (phone?) held in the lap (162–172 s); never detected as a phone |
| E1-06 | S1 | phone | 296.0–301.0 | high | phone in hand (297.5, 299.8 s) |
| E1-07 | S2 | phone | 301.5–309.5 | high | phone held up / in hands (302, 305, 308 s) |
| E3-01 | S1 | head | 10.5–14.0 | low | turned to his left (12–13.5 s); no neighbour seated yet |
| E3-02 | S1 | head | 19.5–24.0 | low | turned down to his right (21.5–23 s) |
| E3-03 | S1 | head | 27.0–32.0 | low | turned to the side, looking down |
| E3-04 | S1 | head | 36.0–38.5 | low | clear but short turn (36.5–37.8 s) |
| E3-05 | S1 | head | 48.5–60.0 | high | sustained turn to his left (50.8, 54.5, 58.2 s) |
| E3-06 | S1 | head | 71.5–76.0 | low | turn to his right (73.2 s) |
| E3-07 | S1 | head | 126.0–131.0 | low | leaning with head turned (127–131 s) |
| E3-08 | S1 | head | 306.0–313.5 | high | head turned toward S2 (308.5, 313 s) |
| E3-09 | S2 | head | 311.5–320.0 | high | head turned toward S1 (313, 317.5 s) |

**Look-alikes (6, all low confidence):**
- LA-01: S1 short glance, 168.8–170
- LA-02: S1 glance / slight turn, 194–198
- LA-03: S1 close to the robot, looking down, 226–264
- LA-04: S2 arriving and sitting down, 278–285
- LA-05: S1 hand at the chin, 293–296
- LA-06: S2 looking toward the window while the camera view changes, 326–334

**What you should decide when reviewing:**
- Before S2 arrives (about 270 s) there is no neighbour, so S1's early head turns are "toward an empty seat". The volunteers acted the behaviours, so I labelled clear turns as E3, but most are low confidence. Whether they count as E3 is your decision.
- E1-05 (phone in the lap, poor light) is likely real phone use but cannot be confirmed from the video.
- Start and end times are accurate to about ±1 s.
- There was no seat map, so alerts have no seat, and matching is by time + event only (see step 4).

## Step 4 – Evaluation with the draft ground truth

Run with `python evaluate.py sessions/run3_20261210-163639`. Footage: 5.8 min, so **one false alert = 10.3 per hour**.

Matching:
- same event type, alert opening between start − 2 s and end + 2 s
- seat not used, because the alerts have no seat (no seat map)

### All 16 labels (high + low confidence)

| Config | Event | Events | Detected | Recall | Alerts | Precision | Unique precision | Dups/event | False/h | Delay median (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 | E1 | 7 | 6 | 0.86 | 11 | 1.00 | 0.55 | 0.83 | 0 | 0.6 |
| B0 | E3 | 9 | 9 | 1.00 | 47 | 0.34 | 0.19 | 0.78 | 320 | 0.4 |
| **B0** | **ALL** | 16 | 15 | **0.94** | 58 | **0.47** | **0.26** | **0.80** | **320** | 0.5 |
| B1 | E1 | 7 | 5 | 0.71 | 5 | 1.00 | 1.00 | 0 | 0 | 7.7 |
| B1 | E3 | 9 | 5 | 0.56 | 10 | 0.50 | 0.50 | 0 | 52 | 5.0 |
| **B1** | **ALL** | 16 | 10 | **0.62** | 15 | **0.67** | **0.67** | **0** | **52** | 5.3 |
| B2 | E1 | 7 | 5 | 0.71 | 5 | 1.00 | 1.00 | 0 | 0 | 7.7 |
| B2 | E3 | 9 | 5 | 0.56 | 9 | 0.56 | 0.56 | 0 | 41 | 4.5 |
| **B2** | **ALL** | 16 | 10 | **0.62** | 14 | **0.71** | **0.71** | **0** | **41** | 4.7 |
| B3 | E1 | 7 | 5 | 0.71 | 5 | 1.00 | 1.00 | 0 | 0 | 7.7 |
| B3 | E3 | 9 | 3 | 0.33 | 6 | 0.50 | 0.50 | 0 | 31 | 5.0 |
| **B3** | **ALL** | 16 | 8 | **0.50** | 11 | **0.73** | **0.73** | **0** | **31** | 5.1 |

Wilson 95% intervals for recall:
- B0: 15/16, 0.72–0.99
- B1 and B2: 10/16, 0.39–0.82
- B3: 8/16, 0.28–0.72

The intervals overlap heavily, so with 16 events the recall differences between B1, B2 and B3 are not significant.

### High-confidence labels only (8 events: 5 E1, 3 E3)

| Config | Recall | Alerts | Precision | Unique precision | Dups/event | False/h |
|---|---|---|---|---|---|---|
| B0 | 8/8 = 1.00 | 58 | 0.31 | 0.14 | 1.25 | 413 |
| B1 | 7/8 = 0.88 | 15 | 0.47 | 0.47 | 0 | 83 |
| B2 | 8/8 = 1.00 | 14 | 0.57 | 0.57 | 0 | 62 |
| B3 | 6/8 = 0.75 | 11 | 0.55 | 0.55 | 0 | 52 |

The ordering is the same with both label sets:
- B0 finds almost everything, but most of its alerts are duplicates or false (unique precision 0.14–0.26).
- B1–B3 raise no duplicates and 6–10× fewer false alerts per hour.
- All phone alerts of B1–B3 point at real phone use (E1 precision 1.00).

### B3 errors (all labels)

False alerts (3, all E3, each overlapping a look-alike label):
- **199.7 s:** S1, short glance (LA-02)
- **254.3 s:** S1 sitting close to the robot, looking down (LA-03)
- **281.8 s:** S2 arriving and sitting down (LA-04). This alert was later extended until 338 s by S2's real head turns (see below).

Missed (8):

| Label | Confidence | What it was | Why missed |
|---|---|---|---|
| E1-01 | low | 1.4 s phone | too short for the 3 s window |
| E1-05 | low | phone in the lap | never detected as a phone |
| E3-01, E3-03, E3-04, E3-06 | low | short or moderate turns | below the episode rule |
| E3-05 | high | S1, 48.5–60 s | inside B3 alert 1 (opened 24.0 s, extended at 60.4 s) |
| E3-09 | high | S2, 311.5–320 s | inside B3 alert 8 (opened 281.8 s, open until 338 s) |

For E3-05 and E3-09, the evaluation matches by *opening* time, so an extended alert does not count for a later event (see thesis item 6).

Phone delays are long for E1-03 (22 s) and E1-04 (26 s). The labels start when a phone is visible in the video, but the detector only found the phone near a wrist much later.

Outputs:
- the full tables: `yanshee/docs/gt_report/run3_results_all_labels.csv`, `run3_results_high_conf.csv`
- every error: `run3_errors_all_labels.csv`

## Step 5 – Head-turn threshold sweep (0.15 – 0.40, step 0.01)

`python tools/sweep.py sessions/run3_20261210-163639 --head-ratio 0.15 0.40 0.01` re-runs B1, B2 and B3 from `observations.csv` with each threshold.

**Best value:** the highest E3 F1 of recall and unique precision. Ties go to the value closest to 0.28.

![sweep](yanshee/docs/gt_report/head_ratio_sweep_all_labels.png)

| Label set | Config | Best ratio | E3 recall / false h at best | E3 recall / false h at 0.28 | F1 best vs 0.28 |
|---|---|---|---|---|---|
| all 16 | B1 | 0.19 | 0.67 / 72 | 0.56 / 52 | 0.55 vs 0.53 |
| all 16 | B2 | 0.25 | 0.67 / 31 | 0.56 / 41 | 0.67 vs 0.56 |
| all 16 | B3 | 0.33 | 0.33 / 10 | 0.33 / 31 | 0.46 vs 0.40 |
| high only | B1 | 0.38 | 0.67 / 41 | 0.67 / 83 | 0.44 vs 0.31 |
| high only | B2 | 0.32 | 1.00 / 31 | 1.00 / 62 | 0.67 vs 0.50 |
| high only | B3 | 0.32 | 0.33 / 21 | 0.33 / 52 | 0.33 vs 0.22 |

B3 over the whole range, all labels:
- **0.15–0.23:** recall 0.22, 41 false/h
- **0.24–0.29:** recall 0.33, 21–31 false/h (0.28 is here)
- **0.30–0.36:** recall 0.22–0.33, 10–31 false/h
- **≥ 0.37:** no E3 event detected

The curve is not monotonic. Lower thresholds make more turns positive, and consolidation then merges them into fewer, longer alerts, which opening-time matching counts as fewer detections.

**Where 0.28 falls:**
- 0.28 is inside the range where B3 reaches its highest recall.
- Slightly higher values (0.32–0.33) remove 2 false alerts in 5.8 min (about 21 fewer per hour) without losing a detection.
- The "best" value moves between 0.19 and 0.38 depending on the configuration and the label set.
- Each step on the curve is one or two alerts.

> **Caveat (important):** this is one session of 5.8 min, with 9 (or 3, high-confidence only) head events and a
> draft ground truth. The threshold is tuned and tested on the same data, so these numbers are optimistic and
> only **indicative**. They do not justify changing 0.28, which was fixed before the session. A real choice
> needs separate tuning sessions (e.g. the pilot split) and testing on other sessions.

Outputs:
- `yanshee/docs/gt_report/head_ratio_sweep_all_labels.{png,csv}`
- `yanshee/docs/gt_report/head_ratio_sweep_high_conf.{png,csv}`

## Extra – Left / right / down thresholds in the demo panel (your request during this work)

- **Demo panel** (`demo.bat` → http://localhost:8080): the new card **"Head thresholds"** has a slider and a number box for **Left**, **Right** and **Down**, plus **Apply** and **Defaults** buttons.
  - The values are saved to `yanshee/head_thresholds.json` (git-ignored).
  - A running session picks them up within one second; the log shows `head thresholds now ...`.
  - Otherwise they apply from the next session.
- **Left / right** are as seen in the camera picture: the nose moves toward the image left or right, measured from the student's straight-ahead position, as a fraction of the shoulder width. The default for both is 0.28, which is the current behaviour.
- **Down** is a new measure, `head_pitch`: the nose height above the shoulder line divided by the shoulder width.
  - "Looking down" means this value drops more than the threshold below the student's own baseline (the median of the first 15 frames).
  - It then counts as an E3 deviation with the reason "Head down for … s".
  - **Default 0 = off**, so no thesis result changes.
  - The live picture now shows `up0.47` (and `h+0.05`) next to each student, so you can see the values while tuning.
- **On the command line:** `launch.py --head-left 0.3 --head-right 0.25 --head-down 0.1`, or `--thresholds file.json`.
- **Reproducibility:**
  - `meta.json` records the thresholds in force at the start.
  - Every change is logged in `thresholds.csv`.
  - `replay.py --from-obs` repeats these changes at the same moments; a smoke test confirmed that live and replay alerts are identical.
  - `observations.csv` has a new `head_pitch` column. Older sessions don't have it, so "down" cannot be replayed on run3.

**Measured on run3 video:** I re-ran pose detection on every 3rd frame (not saved in the session). S1's `head_pitch` is about 0.50 when upright and 0.37–0.40 while looking at the phone (79–103 s, 162–174 s) or sitting looking down (232–264 s). That is a drop of only about 0.10–0.13.
- **Suggested starting value:** about **0.10**, untested. Higher values (> 0.15) would rarely fire on this camera height.
- **Caveat:** in run3, S1's first seconds were looking down (pitch 0.31). A baseline taken then makes "down" never fire for that student. This fails safe (no false alarms), but such a student is not checked for looking down.

## Notes

- The local Yanshee repository (`Downloads/procta_yanshee/procta_yanshee`) does not have these four commits. They exist only in this repo's `yanshee/` folder. Sync it later if you keep working there.
- Nothing was pushed.
- Not committed, because they contain faces or volunteer data: all files in `yanshee/sessions/`, including:
  - the working copy of run3
  - `run3_high_only`
  - the `_eval_*` and `_sweep_*` outputs
  - `gt_draft_frames/`

  The original run3 in the local Yanshee repo was not modified.
