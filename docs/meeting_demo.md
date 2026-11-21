# Meeting demo - command sheet (PowerShell)

## Thesis meeting, week of 23 Nov 2026: running order (about 10 min)

Slides: the "PROCTA Thesis Meeting" deck (claude.ai). Before the meeting:
```powershell
cd "C:\Users\Ar\Downloads\procta_repo (1)\procta"
.\.venv\Scripts\Activate.ps1
python -m pytest -q                                   # expect 106 passed
```
1. **Video (4.5 min)** - `results\sim_video_v4\procta_demo_final.mp4`. Realistic exam (demo_v4): every flagged,
   missed and ignored instance is captioned; the closing card has the score and the frame-level comparison.
2. **Live robot + phone** - `python sim\editor.py` -> open `demo_v4.json` -> condition P -> **Run**. The browser
   opens http://localhost:8000/host with a NEW QR code for this run: scan it with the phone (same Wi-Fi; allow
   Python on private networks once). Alerts arrive on the phone with 3 frames; tap OK / Ignore. Every Run starts a
   new session; the old link shows "Session not found".
3. **Results** - report `results\report\PROCTA_report.html`, section 4.3 (experiment v4), or the deck.
4. **Backup** - if Webots or the Wi-Fi fails: the video + the report. Real video: section 2 below (Test_1).

Recreate the video (about 15 min): run demo_v4 with "movie" in run_config (see `results\sim_video_v4`), then
`python sim\tools\compose_demo.py --dir results\sim_video_v4 --compare results\sim_video_v4\frame_level`.

## 0. Before the meeting (once)
```powershell
cd "C:\Users\Ar\Downloads\procta_repo (1)\procta"
.\.venv\Scripts\Activate.ps1
python -m pytest -q                 # expect 85 passed
```
Clean slate: start the dashboard with `--fresh`, or click **Start fresh** on the page (the old log is
copied to `results/alerts_archive/`).

## 1. Terminal 1 - dashboard (leave it running)
```powershell
python scripts/dashboard.py --fresh   # -> http://localhost:8765, empty log
```
Click **Sound on** once (browsers only play sound after a click). Every new alert then raises the
alarm: red banner with event, student and time, flashing tab title and a beep; **Acknowledge** stops it.
The scenario editor starts the dashboard by itself (and opens the browser) if it is not running.

## 2. Terminal 2 - recorded video (Test_1)
Smooth replay from the saved detections (YOLO-World + CLIP), context mode:
```powershell
python scripts/live.py --mode context --video data/videos/Test_1.mp4 --start-point T1 --detections data/detections/Test_1_world.jsonl
```
Keys: `space` pause, `j` / `l` back / forward 10 s, `,` / `.` back / forward 1 s, `+` / `-` speed, `k` pose, `q` quit.

Alerts need 2 flags of the same student within 60 s (context mode); a single flag shows a
"flagged once" banner and is logged as an observation. `--min-flags 1` = old behaviour.

Moments to show:
| time | what | expected |
|---|---|---|
| 0:05 | F1 turns towards F2 | first flag, held (banner "flagged once") |
| 0:11 | F1 hands below desk | second flag -> both F1 alerts appear |
| 0:29 | F2 looks down at a phone under the table | looking_down (F2) |
| 0:40 | B2 phone | phone_in_hand (B2), correct |
| 1:15 | F2 phone for ~2 s | no alert - below the 3 s persistence (by design) |
| 2:57 | B1 + B3 pass paper | material_exchange |

Same video, other methods (to show why the temporal policy matters):
```powershell
python scripts/live.py --mode frame    --video data/videos/Test_1.mp4 --start-point T1 --detections data/detections/Test_1_world.jsonl
python scripts/live.py --mode baseline --video data/videos/Test_1.mp4 --start-point T1 --detections data/detections/Test_1_world.jsonl
```

Proof it runs the networks for real (slower, not real time on CPU):
```powershell
python scripts/live.py --mode context --video data/videos/Test_1.mp4 --start-point T1 --object-detector world --imgsz 640 --det-imgsz 1280 --det-skip 2 --stride 2
```

## 3. Terminal 2 - live webcam
```powershell
python scripts/live.py --mode context --camera 0 --start-point A
```
Try: hold a phone in hand > 3 s, turn the head to one side > 3 s, look down with hands under the desk.
If the laptop camera is not index 0, use `--camera 1`. Webcam uses the fast COCO detector by default;
`--object-detector world` separates phone / calculator but is slower on CPU.

## 4. Backup if something fails
- Numbers: `results/test_1/summary.md`
- Report: `docs/week6_report.html` (also the private claude.ai report page)


## 5. Robot simulation - the experiment (Unitree G1 in Webots)

**What to say first (30 s).** The research question compares *decision rules*, not cameras. The robot
watches an exam once; every camera frame goes to three rules side by side: **frame-level** (baseline: alert
as soon as one frame shows it), **temporal only**, and **PROCTA** (temporal + exam context). Full design and
results: `docs\experiment.md`.

Open the material (a file path alone is not a command - use `start`):
```powershell
start results\sim_exp\report.html                      # results page: tiles, charts, tables, one exam in detail
start results\sim_demo_exp\procta_demo_final.mp4       # 3 min annotated video of the demo exam
code docs\experiment.md                                # design, robot behaviour, results, analysis
```

**Headline (20 test exams, never used for tuning, 80 cheaters, 150 innocent students):**

| | caught | false alerts / exam | innocents flagged | alerts per caught cheater |
|---|---|---|---|---|
| frame-level | 61/80 | 806 | 149/150 | 7.4 |
| temporal only | 21/80 | 0.8 | 9/150 | 1.0 |
| PROCTA | 21/80 | **0.0** | **0/150** | **1.0** |

Frame-level's 61 is mostly luck: it gives an honest, writing student a phone alert in 70 % of all 20 s
windows. PROCTA's misses are mostly *observation*: 47 of 59 were never or only briefly in the robot's view
(one robot, 30 students, phones hidden in laps); 10 are head turns it saw once, not twice.

**Live demo: the scenario editor.** Double-click `sim_editor.bat` (or `python sim\editor.py`). It opens
with the demo exam `demo_exam` and condition **P** (the experiment).
1. Click a student; pick an action (phone hidden in the lap, look left / right, one look, pass paper,
   calculator, calculator under the desk, hands in the lap, clock, glance, hand-in); start + duration, **Add**.
2. **Run live in Webots**. Watch the windows **"G1: hud"** (robot camera, decisions top left, alerts
   bottom left) and **"G1: map"**. The editor's right panel shows the score live and the alert count of all
   three rules on the same frames.
   Each PROCTA alert appears on the dashboard (http://localhost:8765) and raises its alarm there.
3. Change something, **Run live** again; **Stop simulation** closes it. If Webots asks to save: **Don't save**.

Command-line alternative (Terminal 1 keeps the dashboard running):
```powershell
python sim\run.py --scenario sim\scenarios\demo_exam.json --condition P --watch
```

What happens in the demo exam `demo_exam` (240 s, 6 cheaters, 8 lookalikes; times = sim time in the HUD).
Desks: white top, black legs, open front - a phone in the lap is still hidden by the desk top and the student's body.

| sim time | what to point out | outcome |
|---|---|---|
| 6-40 s | R2S5 phone **hidden in the lap**; from the front only "hands below desk" -> walks to the aisle beside R2S5, tilts the camera down | **CAUGHT** at 30 s |
| 10-40 s | R1S2 calculator on the desk (plus pencil cases, rulers, bottles on every desk) | ignored (frame-level: hundreds of alerts) |
| 46-64 s | R3S3 **calculator under the desk**: hands below the desk -> robot walks beside, sees a calculator | ignored - REJECTED at 66 s |
| 72-80 s | R1S3 looks at the neighbour's desk: "head turned once -> keep watching" | held, not yet an alert |
| 74-79 s | R1S5 looks sideways once | ignored (a single look is allowed) |
| 90-98 s | R1S3 looks again | **CAUGHT** at 93 s (the repeat) |
| 102-106 s | R2S3 hands the sheet to the invigilator | ignored (context) |
| 110-145 s | R4S2 phone in the lap, row 4: walks 9 m to beside R4S2 | **CAUGHT** at 137 s |
| 120 s | R2S6 short glance | ignored (< 3 s) |
| 150-171 s | R3S1 looks at the neighbour twice; the robot only sees the 2nd look | **MISSED** (failure case: repeat rule needs both) |
| 176-181 s | R2S2 passes a sheet to R2S3 | **CAUGHT** at 181 s |
| 178-183 s | R4S1 looks at the clock | ignored (context) |
| 186-198 s | R4S4 hands in the lap, no phone | ignored |
| 200-236 s | lights dimmed; R5S5 phone in the back row: walks 13 m | **CAUGHT** at 231 s |
| 205-230 s | R3S6 calculator on the desk | ignored |

Result: 5 of 6 cheaters, 0 false alerts, 8 of 8 lookalikes ignored. Frame-level on the same frames: 1529
alerts (1522 false). Video: `results\sim_demo_v3\procta_demo_final.mp4` (4.5 min).

Rerun the whole experiment (about 30 min, fast mode):
```powershell
python sim\tools\run_batch.py --experiment; python sim\tools\summarize_exp.py; python sim\tools\exp_report.py
```

**Backup** (no live run possible): video `results\sim_demo_v3\procta_demo_final.mp4`, results
`results\sim_exp\summary.md` and `report.html`. Earlier phase (conditions S/A/B/C): `results\sim_eval\`.
