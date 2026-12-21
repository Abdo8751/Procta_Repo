"""
PROCTA on Yanshee - live launcher (your laptop is the 'server', the robot is the eyes and the head).

  laptop                                   Yanshee (on the router, fixed on a raised platform)
  ------                                   -------
  launch.py ── REST :9090 (YanAPI) ──────▶ turn head (NeckLR), battery, speech
            ◀── MJPEG :8000/stream.mjpg ── camera frames
  YOLO det + pose  ->  verifier (B0..B3)  ->  alerts, recording, ground truth

Examples
  python launch.py --ip 192.168.1.23 --check                 # test connection, camera, head; no detection
  python launch.py --ip 192.168.1.23 --snapshots             # one picture per view, for seats.json
  python launch.py --ip 192.168.1.23 --name trial1 --config B3 --scan sweep --minutes 15
  python launch.py --fake 0 --config B3                      # no robot: webcam 0, fake head (test at home)
  python launch.py --ip 192.168.1.23 --name run1 --record-only   # just record; score B0..B3 later with replay.py
  python launch.py --ip 192.168.1.23 --calibrate             # once per robot/room: measure head turn vs image
  python launch.py --ip 192.168.1.23 --name f1 --scan focus --dwell 4 --minutes 15   # turn + zoom to a phone
"""
import argparse
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

import cv2

from procta_yanshee import focus
from procta_yanshee.camera import LocalCamera, YansheeCamera
from procta_yanshee.context import ExamContext
from procta_yanshee.dashboard.yanshee import YansheeDashboard
from procta_yanshee.config import (DetectionSettings, RobotSettings, ScanSettings, VerifierSettings,
                                   to_dict)
from procta_yanshee.draw import overlay, put
from procta_yanshee.head import HeadScanner
from procta_yanshee.health import HealthMonitor
from procta_yanshee.session import (CONDITION_KEYS, ConditionKeys, CsvLog, EventLog, GroundTruthKeys,
                                    ObservationLog, Session, load_seat_map, save_meta,
                                    write_alerts)
from procta_yanshee import thresholds as head_thr
from procta_yanshee.verifier import Verifier
from procta_yanshee.yanshee_link import FakeLink, YansheeError, YansheeLink


def parse():
    p = argparse.ArgumentParser(description="PROCTA live run on the Yanshee robot")
    p.add_argument("--ip", default=RobotSettings.ip, help="Yanshee IP address on the lab router")
    p.add_argument("--fake", metavar="SOURCE", help="no robot: webcam index (0) or a video file")
    p.add_argument("--config", default="B3", choices=["B0", "B1", "B2", "B3"])
    p.add_argument("--scan", default="sweep", choices=["static", "sweep", "adaptive", "focus"])
    p.add_argument("--focus-max", type=float, default=30.0, help="focus mode: max seconds of following before patrolling again")
    p.add_argument("--person-crops", action="store_true",
                   help="phone detector on a 2x zoom crop around every person (always on in focus mode)")
    p.add_argument("--calibrate", action="store_true", help="measure head turn vs image shift for focus mode")
    p.add_argument("--views", default="60,90,120", help="NeckLR angles of the views, e.g. 60,90,120")
    p.add_argument("--static-angle", type=int, default=90)
    p.add_argument("--dwell", type=float, default=8.0, help="seconds per view (sweep/adaptive); focus: pause after each small patrol step")
    p.add_argument("--name", default="session")
    p.add_argument("--minutes", type=float, default=0, help="stop automatically after N minutes (0 = until q)")
    p.add_argument("--seats", default="seats.json", help="seat map file (optional)")
    p.add_argument("--resolution", default="640x480")
    p.add_argument("--imgsz", type=int, default=416)
    p.add_argument("--record-only", action="store_true", help="record video + head log, no detection")
    p.add_argument("--no-record", action="store_true")
    p.add_argument("--speak", action="store_true", help="robot says a short reminder when an alert opens")
    p.add_argument("--no-dashboard", action="store_true",
                   help="don't send alerts to the phone dashboard (it is used only if one is running)")
    p.add_argument("--context", default="exam_context.json",
                   help="exam context for B2/B3: allowed look sides, ignore zones (optional, see context.py)")
    p.add_argument("--check", action="store_true", help="connection + camera + head test only")
    p.add_argument("--snapshots", action="store_true", help="save one image per view and exit")
    p.add_argument("--out", default="sessions")
    # evaluation-guide metadata
    p.add_argument("--split", default="test", choices=["pilot", "test"],
                   help="pilot/dev sessions are never pooled with held-out test sessions")
    p.add_argument("--lighting", default="normal", choices=["normal", "dim", "backlit"])
    p.add_argument("--position", default="pos1", help="robot position / viewpoint label, e.g. pos1, pos2")
    p.add_argument("--script", default="", help="the volunteers' script csv (copied into the session)")
    p.add_argument("--notes", default="", help="free text stored in meta.json")
    p.add_argument("--no-ask", action="store_true", help="don't ask for room / seat info (keep last answers)")
    p.add_argument("--stop-file", default="", help="end the session (and save) when this file appears (demo panel)")
    p.add_argument("--head-left", type=float, default=None,
                   help="head-turn threshold toward the image left (default: head_turn_ratio %.2f)"
                        % DetectionSettings.head_turn_ratio)
    p.add_argument("--head-right", type=float, default=None, help="same, toward the image right")
    p.add_argument("--head-down", type=float, default=None,
                   help="looking-down threshold (nose-height drop / shoulder width; 0 = off, the default)")
    p.add_argument("--thresholds", default="",
                   help="JSON file with left/right/down, re-read every second while running (demo panel)")
    p.add_argument("--preview", default="", help="write the annotated live picture to this JPEG once a second")
    return p.parse_args()


def connect(args, rs):
    link = FakeLink(rs) if args.fake is not None else YansheeLink(rs)
    try:
        batt = link.connect()
    except YansheeError as e:
        print("\n[FAIL] %s\n" % e)
        sys.exit(1)
    print("[ OK ] robot connected, battery %s%%" % batt)
    for n in link.notes:
        print("       note: %s" % n)
    if isinstance(batt, int) and 0 <= batt < 25:
        print("[WARN] battery below 25%% - charge before a long session")
    if args.fake is not None:
        cam = LocalCamera(args.fake)
    else:
        url = link.open_stream()
        print("       camera stream: %s  (you can also open this in a browser)" % url)
        cam = YansheeCamera(url)
    if not cam.start():
        print("[FAIL] no camera frames. Real robot: open the stream URL in a browser to check it; "
              "try again after 5 s (the stream needs a moment to start).")
        link.close_stream()
        sys.exit(1)
    time.sleep(1.0)
    print("[ OK ] camera running at ~%.1f fps" % cam.fps())
    return link, cam


def wait_frame(cam, timeout=3.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        f, t = cam.read()
        if f is not None:
            return f, t
        time.sleep(0.01)
    return None, None


def run_check(link, cam, scanner, rs):
    print("Turning head through the views (watch the robot)...")
    for i, a in enumerate(scanner.views):
        link.set_neck(a)
        time.sleep(rs.neck_runtime_ms / 1000.0 + rs.settle_s)
        print("  view %d -> NeckLR %d  (robot reports %s)" % (i, a, link.get_neck()))
    link.set_neck(rs.neck_center)
    f, _ = wait_frame(cam)
    if f is not None:
        cv2.imwrite("check_frame.jpg", f)
        print("[ OK ] frame %dx%d saved to check_frame.jpg" % (f.shape[1], f.shape[0]))
    print("[ OK ] check finished")


def run_snapshots(link, cam, scanner, rs):
    out = Path("snapshots")
    out.mkdir(exist_ok=True)
    for i, a in enumerate(scanner.views):
        link.set_neck(a)
        time.sleep(rs.neck_runtime_ms / 1000.0 + rs.settle_s + 0.5)
        f = None
        for _ in range(5):  # drop a few frames so the image is from after the turn
            f, _ = wait_frame(cam)
        if f is None:
            continue
        h, w = f.shape[:2]
        for k in range(1, 10):  # grid at 0.1 steps to read x0/x1 for seats.json
            x = int(w * k / 10)
            cv2.line(f, (x, 0), (x, h), (0, 255, 255), 1)
            put(f, "%.1f" % (k / 10), 14, (0, 255, 255), x=x + 2, scale=0.4)
        put(f, "view %d  NeckLR %d" % (i, a), h - 10)
        cv2.imwrite(str(out / ("view_%d.jpg" % i)), f)
        print("saved snapshots/view_%d.jpg" % i)
    link.set_neck(rs.neck_center)


def draw_group(shown, box):
    """Display only: cyan box around the group of students being followed, and the frame centre."""
    x0, y0, x1, y1 = [int(v) for v in box]
    cv2.rectangle(shown, (x0, y0), (x1, y1), (255, 255, 0), 2)
    cx, h = shown.shape[1] // 2, shown.shape[0]
    cv2.line(shown, (cx, h // 2 - 10), (cx, h // 2 + 10), (255, 255, 0), 1)


def run_calibrate(link, cam, rs):
    """Focus mode: measure how far the image moves per degree of NeckLR (and which way)."""
    def grab():
        f = None
        for _ in range(5):  # drop a few frames so the image is from after the turn
            f, _ = wait_frame(cam)
        return f

    print("Calibrating: the head turns 80 -> 100 -> 80 degrees. Keep people in front of the robot still.")
    try:
        calib = focus.calibrate(link, grab, rs)
    except RuntimeError as e:
        print("[FAIL] calibration: %s" % e)
        sys.exit(1)
    focus.save_calib(calib)
    print("[ OK ] image moved %.0f px for 20 deg: %.3f deg per pixel, field of view ~%.0f deg"
          % (calib["shift_px"], calib["deg_per_px"], calib["fov_deg"]))
    print("       (a student on the left of the picture -> NeckLR goes %s)"
          % ("up" if calib["deg_per_px"] > 0 else "down"))
    print("[ OK ] saved %s - focus mode can be used now" % focus.CALIB_FILE)


INFO_FILE = Path("last_session_info.json")
INFO_QUESTIONS = [
    ("room_size", "Room size (e.g. 8 x 6 m)", ""),
    ("platform_height_cm", "Platform height (cm)", ""),
    ("seat_distances_m", "Distance robot -> each seat in m (e.g. S1=2.0, S2=2.5, S3=2.2)", ""),
    ("participants", "Number of participants", "3"),
    ("participant_ids", "Participant IDs per seat, no names (e.g. S1=P1, S2=P2, S3=P3)", "S1=P1, S2=P2, S3=P3"),
]


def pairs(text):
    """'S1=2.0, S2=2.5' -> {'S1': '2.0', 'S2': '2.5'} (best effort; the raw text is kept too)."""
    out = {}
    for part in str(text).replace(";", ",").split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def ask_session_info(args):
    """Room / seat facts for meta.json. Enter keeps the last answer (last_session_info.json)."""
    last = json.loads(INFO_FILE.read_text()) if INFO_FILE.exists() else {}
    info = {k: last.get(k, d) for k, _, d in INFO_QUESTIONS}
    if not args.no_ask and sys.stdin.isatty():
        print("\nSession info for the evaluation (Enter keeps the value in [brackets]):")
        for k, q, _ in INFO_QUESTIONS:
            ans = input("  %s [%s]: " % (q, info[k])).strip()
            if ans:
                info[k] = ans
        INFO_FILE.write_text(json.dumps(info, indent=1))
    info["seat_distances"] = pairs(info["seat_distances_m"])
    info["participant_map"] = pairs(info["participant_ids"])
    return info


def main():
    args = parse()
    recording = not (args.check or args.snapshots or args.calibrate or args.no_record)
    session_info = ask_session_info(args) if recording else None
    rs = RobotSettings(ip=args.ip, stream_resolution=args.resolution)
    sc = ScanSettings(mode=args.scan, views=[int(v) for v in args.views.split(",")],
                      static_angle=args.static_angle, dwell_s=args.dwell)
    ds = DetectionSettings(imgsz=args.imgsz)
    vs = VerifierSettings(config=args.config)
    try:
        head_thr.apply(ds, {k: v for k, v in (("left", args.head_left), ("right", args.head_right),
                                              ("down", args.head_down)) if v is not None})
    except ValueError as e:
        print("[FAIL] %s" % e)
        sys.exit(1)

    link, cam = connect(args, rs)
    scanner = HeadScanner(link, sc, rs)

    if args.check:
        run_check(link, cam, scanner, rs)
        cam.stop(); link.close_stream()
        return
    if args.snapshots:
        run_snapshots(link, cam, scanner, rs)
        cam.stop(); link.close_stream()
        return
    if args.calibrate:
        run_calibrate(link, cam, rs)
        cam.stop(); link.close_stream()
        return

    focus_calib, controller = None, None
    if sc.mode == "focus":
        if args.record_only:
            print("[FAIL] focus mode needs live detection: don't use --record-only with it")
            cam.stop(); link.close_stream(); sys.exit(1)
        focus_calib = focus.load_calib()
        if focus_calib is None:
            print("[FAIL] focus mode needs a calibration first:  python launch.py --ip %s --calibrate" % args.ip)
            cam.stop(); link.close_stream(); sys.exit(1)
        controller = focus.FocusController(focus_calib["deg_per_px"], args.focus_max)
        args.person_crops = True
        print("[ OK ] focus mode: %.3f deg per pixel (field of view ~%.0f deg), phone zoom x%.1f"
              % (focus_calib["deg_per_px"], focus_calib["fov_deg"], 2.0))

    detector = None
    if not args.record_only:
        try:
            from procta_yanshee.detector import Detector
            detector = Detector(ds, scanner.n_trackers, person_crops=args.person_crops)
        except ImportError:
            print("[FAIL] ultralytics not installed (pip install ultralytics) - or use --record-only")
            sys.exit(1)

    seat_map = load_seat_map(args.seats)
    exam_context = ExamContext.load(args.context)
    if exam_context is not None:
        print("[ OK ] exam context: %s (%s) - used by B2/B3" % (args.context, exam_context.exam or "no name"))
    verifier = Verifier(vs, ds, exam_context=exam_context)
    session = None if args.no_record else Session(args.out, args.name, fps_hint=max(cam.fps(), 5.0))
    evlog = EventLog(session.dir / ("events_%s.csv" % vs.config)) if session else None
    gt = GroundTruthKeys(session.dir / "gt.csv") if session else None
    obslog = ObservationLog(session.dir / "observations.csv") if session and detector is not None else None
    health = HealthMonitor(session.dir / "health.csv", link, cam) if session else None
    cond = ConditionKeys(session.dir / "conditions.csv") if session else None
    thr_log = CsvLog(session.dir / "thresholds.csv", head_thr.COLS) if session else None
    live_thr = head_thr.LiveThresholds(args.thresholds, ds, thr_log)
    live_thr._check(force=True)   # the panel's saved values apply from the first frame
    if session and args.script:
        if Path(args.script).exists():
            shutil.copy(args.script, session.dir / "script.csv")
        else:
            print("[WARN] script %s not found - not copied" % args.script)
    meta = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "args": vars(args),
            "settings": to_dict(rs, sc, ds, vs), "battery_start": link.battery(),
            "focus_calib": focus_calib,
            "exam_context": exam_context.to_dict() if exam_context is not None else None,
            "split": args.split, "lighting": args.lighting, "position": args.position, "scan": sc.mode,
            "notes": args.notes, "script": args.script, "session_info": session_info}
    if session:
        print("[ OK ] recording to %s" % session.dir)

    scanner.start()
    t_begin = time.time()  # the script's 00:00 (the volunteers' script times count from here)
    meta["t_begin"] = t_begin
    c = live_thr.start(t_begin)
    meta["settings"]["DetectionSettings"] = to_dict(ds)["DetectionSettings"]   # incl. the panel's values
    print("[ OK ] head thresholds: left %.2f  right %.2f  down %s" % (
        c["left"], c["right"], "off" if not c["down"] else "%.2f" % c["down"]))
    if health:
        health.start(meta["battery_start"])
    dash = YansheeDashboard(vs, t_begin, has_seats=seat_map is not None, enabled=not args.no_dashboard)
    print("[ OK ] phone dashboard: %s" % dash.status if dash.on else "       phone dashboard %s" % dash.status)
    t_end = time.time() + args.minutes * 60 if args.minutes > 0 else None
    messages, observations, phone_boxes = [], [], []
    proc_stamps = []
    last_frame = None
    last_frame_wall = last_warn = last_reopen = time.time()
    last_stop_check = last_preview = 0.0

    def stop_requested():
        nonlocal last_stop_check
        if not args.stop_file or time.time() - last_stop_check < 0.5:
            return False
        last_stop_check = time.time()
        if os.path.exists(args.stop_file):
            print("Stop requested from the demo panel - saving the session ...")
            return True
        return False
    try:
      try:
        while True:
            frame, t = cam.read()
            if frame is None:
                time.sleep(0.005)
                now = time.time()
                if now - last_frame_wall >= 5 and now - last_warn >= 5:   # the camera stream stalled
                    last_warn = now
                    print("[WARN] no camera frames for %.0f s - robot asleep / off the Wi-Fi? Waiting and "
                          "retrying. Press q in the video window or Ctrl+C to stop (the session is saved)."
                          % (now - last_frame_wall))
                    if health:
                        health.row("%.3f" % now, "stream_stall", "%.1f" % (now - last_frame_wall), "no frames")
                    if args.fake is None and now - last_reopen >= 10:   # ask the robot to restart its stream
                        last_reopen = now
                        threading.Thread(target=link.open_stream, daemon=True).start()
                if t_end and time.time() > t_end:
                    break
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q") or stop_requested():
                    break
                continue
            if time.time() - last_frame_wall >= 5:
                print("[ OK ] camera frames are back")
            last_frame_wall = time.time()
            last_frame = frame
            view, angle, moving = scanner.update(time.time(), verifier.suspicious(scanner.view_idx))
            if session:
                session.write_frame(frame, t, view, angle, moving)
            processed = not moving and detector is not None
            if health:
                health.frame(time.time(), t, moving, processed, scanner)

            if moving:
                observations, phone_boxes = [], []
            elif detector is not None:
                if seat_map and verifier.seat_lookup is None:
                    w = frame.shape[1]
                    verifier.seat_lookup = lambda v, b, w=w: seat_map(v, b, w)
                verifier.frame_wh = (frame.shape[1], frame.shape[0])
                observations, phone_boxes = detector(frame, view)
                if obslog:
                    obslog.log(session.frame_idx - 1, t, observations, len(phone_boxes))
                dash.frame(t, frame, observations)
                thr_msg = live_thr.poll(t, time.time())
                if thr_msg:
                    print(thr_msg)
                    messages.insert(0, "%s %s" % (time.strftime("%H:%M:%S"), thr_msg))
                for action, a in verifier.update(t, view, observations):
                    if evlog:
                        evlog.log(t, action, a)
                    dash.alert(action, a)
                    if action != "close":
                        messages.insert(0, "ALERT %s %s view%d id%d%s: %s" % (
                            time.strftime("%H:%M:%S"), a.event, a.key[0], a.key[1],
                            (" " + a.seat) if a.seat else "", a.reason))
                        if session and action == "open":
                            session.save_keyframe(a, frame)
                        if args.speak and action == "open":
                            link.say("Please keep your eyes on your own exam.")
                proc_stamps = [s for s in proc_stamps if s > time.time() - 3] + [time.time()]

            if controller is not None:  # focus mode: follow the suspicious students in small steps
                msg = controller.update(time.time(), frame.shape, observations, moving,
                                        lambda k: focus.key_suspicious(verifier, k), scanner)
                if msg:
                    messages.insert(0, "%s %s" % (time.strftime("%H:%M:%S"), msg))
                    print("  %s %s  (NeckLR %d)" % (time.strftime("%H:%M:%S"), msg, scanner.angle))

            open_keys = {k for (k, _), st in verifier.streams.items() if st.open_alert is not None}
            el = int(time.time() - t_begin)
            header = "%02d:%02d | %s | %s scan | view %d NeckLR %d | cam %.1f fps | proc %.1f fps" % (
                el // 60, el % 60, vs.config, sc.mode, view, angle, cam.fps(), len(proc_stamps) / 3.0)
            if controller is not None and controller.active:
                header += " | TRACKING %s" % " ".join("id%d" % k[1] for k in controller.targets)
            lines = (gt.status() if gt else []) + (cond.status() if cond else []) + messages[:8] + ["head: " + e for e in scanner.errors[-2:]]
            shown = overlay(frame, observations, phone_boxes, open_keys, header, lines, moving)
            if controller is not None and controller.active and controller.targets:
                draw_group(shown, controller.group_box)
            cv2.imshow("PROCTA on Yanshee", shown)
            if args.preview and time.time() - last_preview >= 1.0:   # for the demo panel (cheap: 1 JPEG/s)
                last_preview = time.time()
                tmp = args.preview + ".tmp.jpg"
                if cv2.imwrite(tmp, shown, [cv2.IMWRITE_JPEG_QUALITY, 80]):
                    os.replace(tmp, args.preview)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q") or stop_requested():
                break
            if key != 255 and cond and chr(key) in CONDITION_KEYS:
                messages.insert(0, cond.key(chr(key), t))
            elif gt and key != 255:
                msg = gt.key(chr(key), t)
                if msg:
                    messages.insert(0, msg)
            if t_end and time.time() > t_end:
                break
      except KeyboardInterrupt:
        print("\nStopped with Ctrl+C - saving the session ...")
    finally:
        t_now = time.time()
        for action, a in verifier.finish(t_now):
            if evlog:
                evlog.log(t_now, action, a)
        cam.stop()
        cv2.destroyAllWindows()
        dash.close()
        if verifier.context_skips:
            print("Exam context suppressed: " + ", ".join("%s x%d" % kv for kv in verifier.context_skips.items()))
        if session:
            session.close()
            if detector is not None:
                write_alerts(session.dir / ("alerts_%s.csv" % vs.config), verifier.alerts)
            gt.finish(t_now)
            evlog.close()
            cond.close(t_now)
            health.close(t_now)
            if obslog:
                obslog.close()
            if thr_log:
                thr_log.close()
            with open(session.dir / "head_log.csv", "w") as f:
                f.write("t,view,angle,reason\n")
                for r in scanner.log:
                    f.write("%.3f,%d,%d,%s\n" % r)
            meta.update({"ended": time.strftime("%Y-%m-%d %H:%M:%S"),
                         "frames": session.frame_idx, "frame_size": getattr(session, "frame_size", None),
                         "camera_fps": cam.fps(), "battery_end": None,
                         "alerts": len(verifier.alerts), "head_errors": scanner.errors,
                         "context_skips": dict(verifier.context_skips)})
            save_meta(session.dir, meta)   # saved BEFORE talking to the robot again (it may be unreachable)
            print("\nSaved session to %s" % session.dir)
            print("Alerts (%s): %d   ground-truth events: %d" % (vs.config, len(verifier.alerts), len(gt.rows)))
            try:
                from tools.check_session import check, banner
                banner(check(session.dir))
            except Exception as e:  # the check must never lose a recorded session
                print("[WARN] session check could not run: %s" % e)
            print("Next: python replay.py \"%s\" --configs B0 B1 B2 B3   then   python evaluate.py \"%s\""
                  % (session.dir, session.dir))
        robot_goodbye(scanner, link, meta, session)


def robot_goodbye(scanner, link, meta, session):
    """Centre the head, close the stream, read the battery - in a thread, at most a few seconds, so an
    unreachable robot never blocks the end of a session (everything is already saved)."""
    done = {}

    def work():
        scanner.center()
        link.close_stream()
        done["battery"] = link.battery()

    th = threading.Thread(target=work, daemon=True)
    th.start()
    try:
        th.join(6.0)
    except KeyboardInterrupt:
        return
    if "battery" not in done:
        print("[WARN] the robot did not answer at the end (head not centred). Everything is saved.")
    elif session:
        meta["battery_end"] = done["battery"]
        save_meta(session.dir, meta)


if __name__ == "__main__":
    main()
