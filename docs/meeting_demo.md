# Meeting demo - command sheet (PowerShell)

## 0. Before the meeting (once)
```powershell
cd "C:\Users\Ar\Downloads\procta_repo (1)\procta"
.\.venv\Scripts\Activate.ps1
python -m pytest -q                 # expect 35 passed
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
