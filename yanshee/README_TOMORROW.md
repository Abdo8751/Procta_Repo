# PROCTA on Yanshee: what to do tomorrow

The robot stays still on a raised platform and only turns its head (servo `NeckLR`, 15°–165°, 90° = straight ahead). Your laptop does all the vision work. The two talk over the lab router:

```
 Yanshee  ── camera stream  http://<robot-ip>:8000/stream.mjpg ──▶  your laptop (launch.py)
          ◀── head commands  http://<robot-ip>:9090/v1/  (YanAPI) ──  YOLO + pose -> B0..B3 -> alerts
```

## Files

| File | What it does |
|---|---|
| `launch.py` | The only thing you run live: connects, checks, scans, detects, records |
| `procta_yanshee/yanshee_link.py` | Robot connection: battery, camera stream on/off, head servo, speech |
| `procta_yanshee/camera.py` | Reads the robot's camera stream (or a webcam/video for testing) |
| `procta_yanshee/head.py` | Head scanning: `static`, `sweep` or `adaptive` |
| `procta_yanshee/detector.py` | YOLOv8n phone detection + YOLOv8n-pose with ByteTrack, one tracker per view |
| `procta_yanshee/verifier.py` | Your contribution: frame-level (B0) vs temporal / context / consolidation (B1–B3) |
| `procta_yanshee/session.py` | Saves video, frames, alerts, ground truth, head log |
| `make_script.py` | Makes the timed behaviour script for the volunteers |
| `replay.py` | Re-runs a recorded session with B0, B1, B2, B3 on the same frames |
| `evaluate.py` | Event precision/recall, false alerts per hour, duplicates, delay, alerts per hour |

## Tonight at home (about 20 minutes)

1. Unzip into your PROCTA folder, open a terminal there, activate your venv, then run:
   ```
   pip install -r requirements_yanshee.txt
   ```
2. Test without the robot, using your webcam (a fake robot head):
   ```
   python launch.py --fake 0 --config B3 --scan static --name hometest --minutes 2
   ```
   Hold your phone for about 5 s and you should get one red alert. Press `q` to stop.
3. Print or open the volunteer scripts:
   ```
   python make_script.py --students 4 --cheaters 2 --minutes 15 --seed 1
   python make_script.py --students 4 --cheaters 2 --minutes 15 --seed 2
   python make_script.py --students 4 --cheaters 2 --minutes 15 --seed 3
   ```

## At uni: setup (45 minutes)

**Step 1: Robot IP.** Switch the robot on and connect your laptop to the same router. Find the robot's IP in the Yanshee app or on the router's device list (something like `192.168.1.23`). Check it with `ping 192.168.1.23`.

**Step 2: Get `YanAPI.py` from the robot (once).** It is UBTECH's library and lives on the robot at `/usr/lib/python3.5/YanAPI.py`. Copy it into `procta_yanshee/vendor/`:
```
scp pi@192.168.1.23:/usr/lib/python3.5/YanAPI.py procta_yanshee/vendor/
```
Ask the lab for the robot's SSH password. If SSH is closed, ask the lab staff for the file or the Yanshee SDK; any copy of `YanAPI.py` works. You don't need to install UBTECH's other packages: the launcher fills in what it doesn't use.

**Step 3: Check everything.** The robot turns its head left, centre, right and saves `check_frame.jpg`:
```
python launch.py --ip 192.168.1.23 --check
```
You can also open `http://192.168.1.23:8000/stream.mjpg` in a browser to see the camera.

**Step 4: Place the robot and the students.**
- Put the robot on the platform, about 1.2–1.8 m high, at the front, facing the desks.
- 4 students: 2 rows of 2, about 1.5–3 m from the robot.
- Make sure the robot's camera at 90° sees all 4 when you run `static`. For `sweep`, spread the seats so the views 60/90/120 each see one or two seats.

**Step 5: Snapshots and seat map.**
```
python launch.py --ip 192.168.1.23 --snapshots
```
This saves `snapshots/view_0.jpg`, `view_1.jpg` and `view_2.jpg`, each with grid lines at 0.1 steps. Copy `seats_example.json` to `seats.json` and set where each seat is in each view, using the grid numbers. Seat names must match the script (S1–S4). With a seat map, results are matched per student; without one, by time and event type only (still OK, but weaker).

## At uni: the experiment

One person is the **operator** at the laptop and follows the printed script. At each line, press the seat number, then `p` (phone), `h` (head) or `c` (look-alike). Press them **when it starts and again when it ends**. That is the ground truth. The elapsed time is shown top-left of the window.

| # | Command | Why (research question) | Script |
|---|---|---|---|
| 1 | `python launch.py --ip IP --name static1 --config B3 --scan static --minutes 15` | RQ1: B0 vs B3 with a full view | seed 1 |
| 2 | `python launch.py --ip IP --name sweep1 --config B3 --scan sweep --dwell 8 --minutes 15` | RQ3: fixed head sweep | seed 2 |
| 3 | `python launch.py --ip IP --name adapt1 --config B3 --scan adaptive --dwell 8 --minutes 15` | RQ3: dwell on suspicious views | seed 3 |
| 4–6 (if time) | repeat 1–3 with seeds 4–6, other students cheating | more data; a confidence interval needs ≥ 2 sessions per mode | seeds 4–6 |

- Start the script stopwatch when the terminal prints `recording to ...`: that moment is 00:00 on the overlay.
- The first minute has no scripted events, so every student gets calibrated.
- Students write normally all the time. Look-alikes and short glances are on purpose: PROCTA must not alert on them.
- Check the battery between sessions; the launcher prints it. Charge below 25%.
- Take photos of the setup (robot on the platform, room, seats) for Chapter 4/5.
- Write down: room size, platform height, robot-to-desk distances, number of students, who cheated (the script says it), and the lighting.

If the laptop is slow (proc fps under 4 in the header), record instead and analyse later:
```
python launch.py --ip IP --name static1 --record-only --scan static --minutes 15
```
Adaptive mode needs live detection, so don't use `--record-only` for it.

## After each session (or at home): scores

```
python replay.py sessions/static1_<time> --configs B0 B1 B2 B3
python evaluate.py sessions/static1_*
python evaluate.py sessions/static1_* sessions/static2_*      # several sessions together
```
`results.md` holds the table for the thesis:
- recall, precision and duplicates per event
- false alerts per hour
- look-alike false alerts
- detection delay
- alerts per hour, i.e. how much the invigilator has to review

For RQ3, compare B3 between the static, sweep and adaptive sessions: recall and delay.

## If something goes wrong

| Problem | Fix |
|---|---|
| `YanAPI.py not found` | Step 2: the file must be in `procta_yanshee/vendor/` |
| `did not answer on port 9090` | Wrong IP, not on the same router, or robot off/asleep. Ping it |
| `no camera frames` | Open the stream URL in a browser; wait 5 s and run again. Another program may hold the camera: reboot the robot |
| Head doesn't move | Run `--check` and look for `head:` errors on screen. The robot may be in a motion/app mode: close the Yanshee app |
| Window doesn't react to keys | Click on the video window first |
| Everything is slow | `--imgsz 320`, or `--record-only` and `replay.py` later |
| Students not detected | Robot too far or too low. Move closer or raise the platform; check `check_frame.jpg` |

## What you can write in the thesis from this

- **Implemented:** robot–laptop architecture, MJPEG streaming, head-scan policies (static / sweep / adaptive), per-view tracking, the B0–B3 verification layer, session recording with live ground truth, event-level evaluation.
- **Evaluated:** B0 vs B1 vs B2 vs B3 on identical recorded frames (RQ1); static vs sweep vs adaptive scanning (RQ3); alerts per hour as the review-load measure (RQ2's system side).
- **Be honest about:** small scale (4 students, about 15-minute sessions), staged behaviour, a single room, ground truth typed live by one operator (±1–2 s), and no per-student matching unless `seats.json` was made.
