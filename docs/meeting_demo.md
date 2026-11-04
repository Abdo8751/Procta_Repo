# Meeting demo - command sheet (PowerShell)

## 0. Before the meeting (once)
```powershell
cd "C:\Users\Ar\Downloads\procta_repo (1)\procta"
.\.venv\Scripts\Activate.ps1
python -m pytest -q                 # expect 77 passed
```
Optional clean slate: open http://localhost:8765 and use "Delete session" on old test sessions.

## 1. Terminal 1 - dashboard (leave it running)
```powershell
python scripts/dashboard.py         # -> http://localhost:8765
```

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


## 5. Robot simulation - Unitree G1 in Webots (live)

**Easiest: the scenario editor.** Double-click `sim_editor.bat` in the repo folder (or
`python sim\editor.py`). It opens with the showcase exam loaded.
1. Click a student in the hall plan (top = front of the hall; students face the front, so
   "look left" is towards the student on the left in the plan).
2. Pick what they do: phone / calculator / look left / look right / pass paper / look at the clock /
   short glance / hand sheet to invigilator. Set start + duration, **Add**. Delete or Clear in the list.
3. Optional situations: invigilator walk, dimmed lights, bag blocking an aisle.
4. **Run live in Webots** - saves `sim\scenarios\<name>.json`, validates it (problems are listed in red),
   closes the previous Webots window it opened, starts a new one in real time.
5. The right panel shows the score live: each event CAUGHT / MISSED (and why) / correctly ignored /
   FALSE ALERT, plus the robot's decisions. Change something, **Run live** again; **Stop simulation** closes it.
If Webots asks to save the world when you close it: **Don't save** (the editor regenerates it anyway).
6. Pick condition **B** in the Run box to show the same exam without the robot going to look.

Open the video / dashboard from PowerShell (a file path alone is not a command - use `start`):
```powershell
start results\sim_demo_v2\procta_demo_final.mp4
start results\sim_eval\dashboard.html
```

Command-line alternative:

Terminal 1 keeps the dashboard running (alerts from the robot appear there too, mode `sim_C`).

**Success + challenge in one run** (180 s, the exam from the demo video):
```powershell
python sim\run.py --scenario sim\scenarios\showcase.json --condition C --watch
```
Webots opens in real time. Arrange the windows: the 3D view, **"G1: hud"** (robot camera, boxes,
3 s confirmation bars, decision panel top left, alert list bottom left) and **"G1: map"**
(top-down: robot, route, yellow = candidate seat, red = alerted seat). Times = sim time in the HUD.

| sim time | what to point out | outcome |
|---|---|---|
| 0-6 s | robot at the front, torso sweeps the whole hall (OVERVIEW) | strategy: overview first |
| 6-9 s | R1S4 phone, front row: "look (3.5 s)" in the decision panel, bar fills | **CAUGHT** after 3 s |
| 10-55 s | R2S2 calculator | not alerted (permitted) |
| 18-21 s | R3S5 looks at the clock: robot walks to R3 and confirms | **false alert** (failure case) |
| 43-62 s | R5S5 phone, back row: "far seat -> walk to R4 (12 m)", camera stays on the seat while walking | **CAUGHT** at 62 s |
| 42-54 s | R3S2 head turn while the robot is walking to R5S5 | **MISSED** (out of view) - B catches it |
| 78-82 s | R4S1 -> R4S2 paper pass, 4 s, back row | **MISSED** (too short, far) |
| 88-92 s | R2S4 hands the sheet to the invigilator | not alerted (context) |
| 102-122 s | invigilator walks down aisle 2 in front of R4S4 (head turn): robot walks to P5 | **CAUGHT** at 112 s despite occlusion |
| 128-136 s | R1S2 head turn, front row: look | **CAUGHT** |
| 146-176 s | lights dimmed; R5S1 phone, 10 m away | **MISSED** (dim + far) |

Close the Webots window when done. Result: 4 / 7 caught, 1 false alert, 3 / 4 lookalikes ignored.

Shorter alternative (150 s, also has a blocked aisle the robot must route around):
```powershell
python sim\run.py --scenario sim\scenarios\example.json --condition C --watch
```

Same exam without the robot's active re-observation (baseline B, stays at the front):
```powershell
python sim\run.py --scenario sim\scenarios\showcase.json --condition B --watch
```

Make your own situation live (edit, check, run):
```powershell
notepad sim\scenarios\showcase.json          # change a seat / time / kind, add "dim_lights", "blocked_aisles"
python sim\run.py --check sim\scenarios\showcase.json
```

**Backup** (no live run possible): video `results\sim_demo_v2\procta_demo_final.mp4`,
results `results\sim_eval\summary.md`, dashboard `results\sim_eval\dashboard.html`.
