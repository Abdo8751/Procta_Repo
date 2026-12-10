# TOMORROW: experiment day, exact commands in order

Open **PowerShell**. Replace `<ROBOT-IP>` with the robot's address (e.g. `192.168.1.23`). Thresholds are frozen: never edit `config.py`.

| # | Step | Command / action |
|---|---|---|
| 0 | Go to the folder, activate the venv | `cd C:\Users\Ar\Downloads\procta_yanshee\procta_yanshee` then `venv\Scripts\Activate.ps1` (the prompt now starts with `(venv)`) |
| 1 | Find the robot IP | Robot on and awake, laptop on the **same router** (lab: `Vodafone_VDSL_4FBD`, robot was `192.168.1.12`). Run `powershell -ExecutionPolicy Bypass -File find_robot.ps1` and use the line marked `<-- probably the YANSHEE` |
| 2 | YanAPI.py: **not needed** | The launcher uses its built-in REST client (no SSH, no password). Only if you ever get UBTECH's `YanAPI.py`, put it in `procta_yanshee\vendor\` and it is used instead |
| 3 | Check robot, camera, head | `python launch.py --ip <ROBOT-IP> --check` (the head turns left/centre/right, `check_frame.jpg` is saved) |
| 4 | Snapshots, then seat map | `python launch.py --ip <ROBOT-IP> --snapshots`, then `copy seats_example.json seats.json` and `notepad seats.json`. Set x0/x1 per seat from the yellow grid in `snapshots\view_0..2.jpg` (seat names S1–S4) |
| 5 | Pilot: 3 min, check framing | `python launch.py --ip <ROBOT-IP> --name pilot --config B3 --scan static --minutes 3`. All 4 students visible with a box? If not, move the robot or desks, **not** thresholds |
| 6 | Session A (script **seed 1**) | `python launch.py --ip <ROBOT-IP> --name static1 --config B3 --scan static --minutes 15` |
| 7 | Session B (script **seed 2**) | `python launch.py --ip <ROBOT-IP> --name sweep1 --config B3 --scan sweep --dwell 8 --minutes 15` |
| 8 | Session C (script **seed 3**, guide tests) | `python launch.py --ip <ROBOT-IP> --name adapt1 --config B3 --scan adaptive --dwell 8 --minutes 15` |
| 8b | Optional session D: **focus** (live tracker: patrols in 6° steps, follows ALL suspicious students in small steps, phone detector also zooms on every person) | Once per room: `python launch.py --ip <ROBOT-IP> --calibrate` (people still). Then `python launch.py --ip <ROBOT-IP> --name focus1 --config B3 --scan focus --dwell 1.5 --minutes 15` |
| 9 | After each session: replay, then evaluate | Copy the two commands the launcher prints at the end, or run, e.g.: `python replay.py sessions\static1_<time> --configs B0 B1 B2 B3` (press **Tab** to complete the folder name), then `python evaluate.py sessions\static1_*` |
| 10 | Write down / photograph | See the list below |

**Operator during a session:** click the video window first. Start the stopwatch when the terminal prints `recording to ...`. At every script line, press the **seat number**, then **p** phone / **h** head / **c** look-alike / **e** exchange, at the start **and** at the end. Don't press **q** (it ends the session). Nothing is scripted in the first 60 s (calibration).

**Phone dashboard (invigilator) + exam context, before step 6:**
- Exam context, once per room (optional, used by B2/B3 only): `copy exam_context_example.json exam_context.json`, `notepad exam_context.json`. Set the side of the clock/board per view (`allowed_look_sides`) and the invigilator's desk / door (`ignore_zones`, fractions read off `snapshots\view_N.jpg`). Delete the file to switch it off.
- Second terminal, leave it running: `python -m procta_yanshee.dashboard --session "Room B204"`. Scan the QR code (or open http://localhost:8000/host) with the invigilator's phone, on the **same Wi-Fi as the laptop**. Allow Python through the Windows firewall on private networks if asked.
- Run the session as usual (`--config B3`): its alerts appear on the phone with 3 frames, seat, reason and uncertainty. Tap **OK** (valid, checking) or **Ignore** (false alarm). The phone shows only B2/B3, never B0.
- Afterwards: `python decision_summary.py` (% OK / % Ignore, false alarms per hour) and step 9 for B0 vs B3 on the same recording.

**Write down (step 10):** room size (m × m); platform height (m); robot-to-desk distance for each seat (m); which seat each volunteer sat in (no names needed); lighting (windows/blinds, ceiling lights on/off, time of day); battery at the start and end of every session (the launcher prints it; charge below 25%); anything unusual (someone walked through, a script line was skipped or done late).
**Photos:** robot on the platform; the whole room from behind the robot; the seats from the front; the laptop screen during a session.

## If something goes wrong

| Problem | What to do |
|---|---|
| `Activate.ps1 cannot be loaded` | Run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, answer `Y`, try again |
| Robot doesn't connect (`did not answer on port 9090`) | Same router? `ping <ROBOT-IP>`. Robot awake (press a button)? Close the Yanshee app on the phone. Check the IP again |
| Robot was found, but now doesn't answer | It fell asleep or changed network: wake it, run `find_robot.ps1` again (the IP can change), use the new IP |
| No camera (`no camera frames`) | Open `http://<ROBOT-IP>:8000/stream.mjpg` in a browser. Wait 5 s and run again. Still nothing: reboot the robot |
| Head doesn't move | Run step 3 and look for `head:` errors. Close the Yanshee app (it can hold the servos). Battery low? Reboot the robot |
| Window doesn't react to keys | Click on the video window. Caps Lock must be **off** |
| Very slow (`proc` under 4 fps in the header) | Add `--imgsz 320`. For static/sweep only: `--record-only`, then score later with step 9 (adaptive needs live detection) |
