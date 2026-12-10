# TODAY: the experiment, step by step (2 students, seats S1 and S2)

Everything runs from ONE command. It finds the robot, checks it, starts the phone dashboard, records every
session with full logs, scores B0 vs B3 after each one, and writes one report at the end.

## Before you start (10 min)

1. **Same Wi-Fi for everything:** laptop, robot and the invigilator's phone on the lab Wi-Fi
   **Vodafone_VDSL_4FBD**, NOT the phone hotspot. (If the robot is not found, this is almost always why.)
2. Robot on the platform, switched on and awake. The two students sit **1.5-3 m** from the robot:
   S1 on the robot's left of the picture, S2 on the right.
3. Consent forms signed (`docs\consent_form.html`, one per student).
4. Decide in your head who "cheats" in each session, and swap between sessions.

## Run the experiment

Open **cmd** and type:
```
cd C:\Users\Ar\Downloads\procta_yanshee\procta_yanshee
venv\Scripts\python run_experiment.py
```
What happens:
1. It finds the robot (`[ OK ] robot found at ...`), turns the head left / centre / right.
2. A browser page opens with a **QR code**: scan it with the invigilator's phone. Allow Python through the
   Windows firewall (private networks) if asked.
3. For each session it shows what to set up, then waits for **Enter**:

| Session | What it is | Set up before pressing Enter |
|---|---|---|
| P0 | pilot, 3 min (kept separate, not in the test results) | both students visible? an alert reaches the phone? |
| T1 | static, normal light, 13 min | nothing |
| T2 | static, DIM, 13 min | lights off / blinds closed |
| T3 | static, 2nd robot position, 13 min | lights on; move or re-angle the robot |
| T4 | sweep (head 60/90/120), 13 min | robot back at position 1 |
| T5 | adaptive (head stays where something happens), 13 min | nothing |

At the first session (and after the robot moves) it asks for room size, platform height, the distance to each
seat and the participant IDs: type `S1=P1, S2=P2` for the IDs and `2` for the number of participants.
Enter keeps the value shown.

## During each session (click the video window first)

| Key | Meaning |
|---|---|
| `1` or `2`, then `p` | phone use at seat 1 / 2 - press at the START and again at the END |
| `1` or `2`, then `h` | head turn towards the neighbour (start and end) |
| `1` or `2`, then `c` | look-alike: calculator, clock, stretch, dropped pen (start and end) |
| `1` or `2`, then `e` | passing paper / an object (start and end) |
| `o` | occlusion start / stop (something blocks the view) |
| `v` | viewpoint change (you move / re-angle the robot) |
| `l` | lighting change |
| `x` | something unusual happened (one press) |
| `q` | ends the session early - only if needed |

These key presses are the ground truth: without them there is no recall. A good 13-minute session has about
8-12 events per student: phone uses (5-20 s), head turns (one long, or 3 short ones), look-alikes, and short
glances under 1 s (do NOT press keys for those - PROCTA must not alert on them).

On the phone: tap **OK** (valid, checking) or **Ignore** (false alarm) for every alert as it comes.

## After each session (automatic)

The terminal shows **OK / WARN / REDO** in big letters. REDO -> it offers to record the session again (Enter).
Then it re-runs B0 B1 B2 B3 on the same observations and prints a short score.
Between sessions you can type `s` to skip one, or `q` to stop and go straight to the report.

## At the end (automatic)

It evaluates the test sessions T1-T5 (never pooled with the pilot), makes the plots and the blinded review clips,
adds the phone decisions, and writes:

**`experiments\<date-time>\REPORT.md`** - with:
- B0 vs B3: event recall, event precision, false alerts per exam hour, duplicates, detection delay (median / p90),
  alerts per hour (review burden), look-alike false alerts
- per event type (B0, B1, B2, B3)
- per condition: session, scan mode, lighting, viewpoint; recall under occlusion / viewpoint / lighting markers
- robot value: seconds and % each seat was in view, per scan mode
- identity stability (track-ID switches), stream health (gaps, reconnects, head errors, battery)
- error table: every false alert and missed event
- evidence usability / review burden: % OK vs Ignore on the phone, time to decide, false alarms per hour
- plots in `plots\`: precision-recall vs threshold, false alerts/hour vs window, delay B0 vs B3, example trace

The dashboard keeps running after the report so the invigilator can finish; close it with Ctrl+C.

## Write down / photograph
Room size, platform height, distances, who sat where (P1/P2 only), lighting per session, anything unusual.
Photos: robot on the platform, the room from behind the robot, the seats, the laptop screen during a session.

## If something goes wrong

| Problem | Fix |
|---|---|
| `no robot found` | laptop not on the lab Wi-Fi, or robot asleep: wake it, check the Wi-Fi, run again |
| Phone can't open the dashboard | phone on the same Wi-Fi as the laptop; allow Python in the firewall |
| A session went wrong | answer `Y` to redo, or just run `venv\Scripts\python run_experiment.py --only T3` later |
| Laptop too slow (proc fps < 4 in the header) | close other programs |
| Want only some sessions | `venv\Scripts\python run_experiment.py --only T1 T2` |
