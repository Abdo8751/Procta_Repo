"""
The whole experiment with one command (2 students, seats S1 and S2):

  venv\\Scripts\\python run_experiment.py
  venv\\Scripts\\python run_experiment.py --ip 192.168.1.6 --minutes 13 --only T1 T2   # optional

What it does, in order:
  1. finds the robot on the network (or uses --ip) and checks it (battery, camera, head)
  2. starts the phone dashboard and opens its QR page on the laptop
  3. runs the sessions one after another (pilot P0, then test T1..T5); before each it shows what to set up
     and waits for Enter. Each session records video, frames, observations, health, conditions,
     ground truth (your key presses) and the B3 alerts, and sends the alerts to the phone
  4. after each session: the session check (OK / WARN / REDO -> offer to record it again), then
     B0 B1 B2 B3 re-run on the same observations and a quick score
  5. at the end: the full evaluation of the test sessions (never pooled with the pilot), threshold sweep
     and plots, blinded review clips, the invigilator's phone decisions, and ONE report:
     experiments/<date-time>/REPORT.md (with every number the evaluation guide asks for)
Everything is also written to experiments/<date-time>/experiment_log.csv.
"""
import argparse
import csv
import json
import os
import socket
import subprocess
import sys
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable

# name, split, scan, lighting, position, minutes (None = --minutes), what to set up first
SESSIONS = [
    ("P0", "pilot", "static", "normal", "pos1", 3,
     "PILOT (not scored with the test sessions). Both students sit at their seats. Check that both have a box "
     "on screen and that the phone shows an alert when someone holds a phone for ~5 s."),
    ("T1", "test", "static", "normal", "pos1", None, "Normal lighting. Robot at position 1, head straight."),
    ("T2", "test", "static", "dim", "pos1", None, "DIM: switch the ceiling lights off / close the blinds now."),
    ("T3", "test", "static", "normal", "pos2", None,
     "VIEWPOINT: lights back on. Move or re-angle the robot to a 2nd position now (note the new distances)."),
    ("T4", "test", "sweep", "normal", "pos1", None, "SWEEP: robot back at position 1; the head turns 60/90/120."),
    ("T5", "test", "adaptive", "normal", "pos1", None, "ADAPTIVE: the head stays where something happens."),
]
KEYS = """Keys (click the video window first):
  ground truth : 1 or 2 (seat), then  p phone | h head turn | c look-alike | e exchange  - at the START and the END
  conditions   : o occlusion start/stop | v viewpoint change | l lighting change | x something unusual
  q            : ends the session early (only if needed)"""


def say(msg=""):
    print(msg, flush=True)


def banner(title):
    say("\n" + "=" * 72 + "\n  " + title + "\n" + "=" * 72)


def ask(prompt, auto):
    if auto:
        return ""
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return ""


# ---------------------------------------------------------------- robot
def lan_prefix():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip, ip.rsplit(".", 1)[0]


def port_open(ip, port, timeout=0.8):
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def find_robot():
    me, prefix = lan_prefix()
    say("Laptop %s - looking for the robot (port 9090) on %s.1-254 ..." % (me, prefix))
    ips = ["%s.%d" % (prefix, i) for i in range(1, 255) if "%s.%d" % (prefix, i) != me]
    with ThreadPoolExecutor(64) as ex:
        hits = [ip for ip, ok in zip(ips, ex.map(lambda ip: port_open(ip, 9090), ips)) if ok]
    return hits


# ---------------------------------------------------------------- dashboard
def start_dashboard(port, name, logdir, auto):
    if port_open("127.0.0.1", port, 0.3):
        say("[ OK ] a dashboard is already running on port %d - using it" % port)
        return None
    out = open(logdir / "dashboard.log", "w")
    proc = subprocess.Popen([PY, "-m", "procta_yanshee.dashboard", "--session", name, "--port", str(port)],
                            cwd=ROOT, stdout=out, stderr=subprocess.STDOUT)
    active = ROOT / "dashboard_sessions" / "active.json"
    for _ in range(50):
        if port_open("127.0.0.1", port, 0.2) and active.exists():
            break
        time.sleep(0.2)
    else:
        say("[WARN] the dashboard did not start (see %s) - the sessions run without it" % (logdir / "dashboard.log"))
        return proc
    url = json.loads(active.read_text()).get("url")
    say("[ OK ] phone dashboard running. Phone link (same Wi-Fi as the laptop): %s" % url)
    say("       QR code for the phone: http://localhost:%d/host (opening it now)" % port)
    say("       If Windows asks about the firewall: allow Python on PRIVATE networks.")
    if not auto:
        webbrowser.open("http://localhost:%d/host" % port)
    return proc


# ---------------------------------------------------------------- sessions
def newest_session(name, after):
    cands = [p for p in (ROOT / "sessions").glob("%s_*" % name) if p.is_dir() and p.stat().st_mtime >= after - 1]
    return max(cands, key=lambda p: p.stat().st_mtime) if cands else None


def run_session(spec, args, env, first):
    name, split, scan, lighting, position, minutes, _ = spec
    cmd = [PY, "launch.py", "--ip", args.ip, "--name", name, "--split", split, "--scan", scan,
           "--lighting", lighting, "--position", position, "--config", "B3",
           "--minutes", str(args.pilot_minutes if split == "pilot" else (minutes or args.minutes)),
           "--notes", "run %s" % args.run]
    if scan in ("sweep", "adaptive"):
        cmd += ["--dwell", str(args.dwell)]
    if args.auto or not (first or position != "pos1"):
        cmd.append("--no-ask")            # room/seat questions: first session and after the robot moved
    t0 = time.time()
    rc = subprocess.call(cmd, cwd=ROOT, env=env)
    return rc, newest_session(name, t0)


def after_session(d, args, env):
    """Session check + B0..B3 on the same observations + quick score."""
    from tools.check_session import check
    res = check(d, min_minutes=args.min_minutes)
    if (d / "observations.csv").exists():
        subprocess.call([PY, "replay.py", str(d), "--from-obs", "--configs", "B0", "B1", "B2", "B3"],
                        cwd=ROOT, env=env)
        subprocess.call([PY, "evaluate.py", str(d), "--configs", "B0", "B3",
                         "--results", str(args.outdir / "per_session" / d.name)], cwd=ROOT, env=env)
    return res


# ---------------------------------------------------------------- final report
def read(p):
    if not Path(p).exists():
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def table(rows, cols, title=None):
    if not rows:
        return ["(none)"]
    out = ["| " + " | ".join(title or cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return out


def num(v, nd=2):
    try:
        f = float(v)
        return "-" if f != f else ("%.*f" % (nd, f))
    except (TypeError, ValueError):
        return v if v not in (None, "") else "-"


def final_report(args, log_rows, env):
    out = args.outdir
    test = [r["session_dir"] for r in log_rows if r["split"] == "test" and r["status"] != "skipped" and r["session_dir"]]
    pilot = [r["session_dir"] for r in log_rows if r["split"] == "pilot" and r["session_dir"]]
    banner("FINAL EVALUATION (%d test sessions, %d pilot)" % (len(test), len(pilot)))
    if test:
        subprocess.call([PY, "evaluate.py", *test, "--split", "test", "--results", str(out / "results")], cwd=ROOT, env=env)
        subprocess.call([PY, "tools/sweep.py", *test, "--out", str(out / "plots")], cwd=ROOT, env=env)
        for d in test:
            subprocess.call([PY, "tools/export_clips.py", d, "--config", "B3", "B0"], cwd=ROOT, env=env)
    if pilot:
        subprocess.call([PY, "evaluate.py", *pilot, "--split", "pilot", "--results", str(out / "results")],
                        cwd=ROOT, env=env)
    tok = args.dash_token
    if tok:
        subprocess.call([PY, "decision_summary.py", "--sessions", tok, "--out", str(out / "decisions_summary")],
                        cwd=ROOT, env=env)

    R = out / "results" / "test"
    res = read(R / "results.csv")
    allrows = [r for r in res if r["event"] == "ALL"]
    b0 = next((r for r in allrows if r["config"] == "B0"), None)
    b3 = next((r for r in allrows if r["config"] == "B3"), None)
    md = ["# PROCTA on Yanshee - experiment report", "",
          "Run %s, robot %s. Test sessions: %s. Pilot (reported separately, never pooled): %s." % (
              args.run, args.ip, ", ".join(Path(d).name for d in test) or "-",
              ", ".join(Path(d).name for d in pilot) or "-"),
          "Thresholds frozen before the test sessions (config.py: 3 s window, 70% positive frames, 30 s "
          "consolidation). Every configuration is scored on the IDENTICAL recorded observations.", ""]
    if b0 and b3:
        def drop(a, b):
            try:
                a, b = float(a), float(b)
                return "%.0f%%" % (100 * (a - b) / a) if a else "-"
            except ValueError:
                return "-"
        md += ["## Headline: frame-level baseline (B0) vs PROCTA (B3)", "",
               "| Metric | B0 single frame | B3 temporal + context + dedup |", "|---|---:|---:|",
               "| Event recall | %s | %s |" % (num(b0["recall"]), num(b3["recall"])),
               "| Event precision | %s | %s |" % (num(b0["precision"]), num(b3["precision"])),
               "| False alerts per exam hour | %s | %s (%s fewer) |" % (num(b0["false_per_h"], 1),
                                                                    num(b3["false_per_h"], 1),
                                                                    drop(b0["false_per_h"], b3["false_per_h"])),
               "| Duplicates per detected event | %s | %s |" % (num(b0["dup_per_event"]), num(b3["dup_per_event"])),
               "| Detection delay median / p90 (s) | %s / %s | %s / %s |" % (
                   num(b0["delay_med_s"], 1), num(b0["delay_p90_s"], 1), num(b3["delay_med_s"], 1),
                   num(b3["delay_p90_s"], 1)),
               "| Alerts per hour (review burden) | %s | %s |" % (num(b0["alerts_per_h"], 1),
                                                                 num(b3["alerts_per_h"], 1)),
               "| Look-alike false alerts | %s | %s |" % (b0["lookalike_false"], b3["lookalike_false"]), ""]
    md += ["## Per event type (B0, B1, B2, B3)", ""]
    floats = ("recall", "precision", "false_per_h", "dup_per_event", "delay_med_s", "delay_p90_s", "alerts_per_h")
    md += table([{k: num(v) if k in floats else v for k, v in r.items()} for r in res],
                ["config", "event", "events", "detected", "recall", "alerts", "precision", "false_per_h",
                 "dup_per_event", "delay_med_s", "delay_p90_s", "alerts_per_h"])
    bd = [r for r in read(R / "breakdown.csv") if r["config"] in ("B0", "B3")]
    md += ["", "## Per condition: session, scan mode (robot value), lighting, viewpoint", ""]
    md += table([{k: num(v) if k in ("recall", "precision", "false_per_h", "delay_med_s") else v
                  for k, v in r.items()} for r in bd],
                ["factor", "value", "config", "events", "recall", "precision", "false_per_h", "delay_med_s"])
    tc = [r for r in read(R / "by_tag_condition.csv") if r["config"] in ("B0", "B3")]
    md += ["", "## Recall under occlusion / viewpoint / lighting markers (o / v / l keys)", ""]
    md += table([{k: num(v) if k in ("recall", "delay_med_s") else v for k, v in r.items()} for r in tc],
                ["kind", "value", "config", "events", "detected", "recall", "delay_med_s"])
    md += ["", "## Robot value: observation coverage per seat", ""]
    md += table(read(R / "coverage.csv"), ["session", "scan", "seat", "participant", "seen_s", "session_s", "pct"])
    md += ["", "## Identity stability (track-ID switches)", ""]
    md += table(read(R / "track_ids.csv"), ["session", "view", "track_ids", "participants", "id_switches"])
    md += ["", "## Stream / robot health (interrupted streams, gaps, head errors, battery)", ""]
    md += table(read(R / "health.csv"), ["session", "frame_gaps", "longest_gap_s", "reconnects", "head_errors",
                                          "proc_fps_mean", "skipped_moving", "battery_start", "battery_end"])
    err = read(R / "errors.csv")
    md += ["", "## Error table (B3): every false alert and missed event", ""]
    md += table([e for e in err if e["config"] == "B3"],
                ["session", "kind", "seat", "event", "start_s", "tag", "conditions", "alert_id"])
    dec = out / "decisions_summary.md"
    md += ["", "## Evidence usability / review burden: invigilator decisions on the phone (B3)", ""]
    md += dec.read_text(encoding="utf-8").splitlines()[2:] if dec.exists() else \
        ["(no phone decisions recorded - tap OK / Ignore on the phone during the sessions)"]
    md += ["", "## Files", "",
           "- Plots: `plots/pr_vs_threshold.png`, `plots/false_per_hour_vs_window.png`, "
           "`plots/delay_b0_vs_b3.png`, `plots/trace_*.png` (raw frame -> observation -> rule -> clip -> alert)",
           "- Full results: `results/test/` (results.md, delays.csv, errors.csv, coverage.csv, ...); pilot: "
           "`results/pilot/`",
           "- Blinded review: each session's `clips/` folder + `review_sheet.csv` (key: `review_key_PRIVATE.csv`)",
           "- Session log: `experiment_log.csv`; raw data: `sessions/<name>_<time>/`"]
    (out / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    banner("REPORT: %s" % (out / "REPORT.md"))
    if b0 and b3:
        say("B0: recall %s precision %s false/h %s   |   B3: recall %s precision %s false/h %s" % (
            num(b0["recall"]), num(b0["precision"]), num(b0["false_per_h"], 1),
            num(b3["recall"]), num(b3["precision"]), num(b3["false_per_h"], 1)))


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="run the whole PROCTA experiment")
    ap.add_argument("--ip", default=None, help="robot IP (default: find it automatically)")
    ap.add_argument("--minutes", type=float, default=13.0, help="length of each test session")
    ap.add_argument("--pilot-minutes", type=float, default=3.0, help="length of the pilot session")
    ap.add_argument("--dwell", type=float, default=8.0, help="sweep / adaptive: seconds per view")
    ap.add_argument("--only", nargs="*", help="run only these sessions, e.g. --only T1 T2")
    ap.add_argument("--dash-port", type=int, default=8000)
    ap.add_argument("--no-dashboard", action="store_true")
    ap.add_argument("--auto", action="store_true", help="no Enter between sessions (for the fake test)")
    ap.add_argument("--min-minutes", type=float, default=1.0, help="shorter sessions are flagged REDO")
    args = ap.parse_args()
    args.run = time.strftime("%Y%m%d-%H%M%S")
    args.outdir = ROOT / "experiments" / args.run
    args.outdir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PROCTA_DASHBOARD_URL="http://127.0.0.1:%d" % args.dash_port)
    info = ROOT / "last_session_info.json"
    if not info.exists():   # sensible defaults for 2 students; you can change them at the first session
        info.write_text(json.dumps({"room_size": "", "platform_height_cm": "", "seat_distances_m": "S1=2.0, S2=2.0",
                                    "participants": "2", "participant_ids": "S1=P1, S2=P2"}, indent=1))

    banner("PROCTA experiment %s (2 students: seats S1, S2)" % args.run)
    if not args.ip:
        hits = find_robot()
        if not hits:
            say("[FAIL] no robot found. Laptop and robot must be on the SAME Wi-Fi (the lab router, not the "
                "phone hotspot). Wake the robot up and run this again.")
            sys.exit(1)
        args.ip = hits[0]
        say("[ OK ] robot found at %s%s" % (args.ip, "" if len(hits) == 1 else " (also: %s)" % ", ".join(hits[1:])))
    if subprocess.call([PY, "launch.py", "--ip", args.ip, "--check"], cwd=ROOT, env=env) != 0:
        say("[FAIL] robot check failed - fix it (see TODAY.md troubleshooting) and run again")
        sys.exit(1)

    dash = None
    args.dash_token = None
    if not args.no_dashboard:
        dash = start_dashboard(args.dash_port, "PROCTA %s" % args.run, args.outdir, args.auto)
        active = ROOT / "dashboard_sessions" / "active.json"
        args.dash_token = json.loads(active.read_text()).get("token") if active.exists() else None
        if args.dash_token:
            env["PROCTA_SESSION_TOKEN"] = args.dash_token

    plan = [s for s in SESSIONS if not args.only or s[0] in args.only]
    log_rows = []
    log_path = args.outdir / "experiment_log.csv"
    try:
        for i, spec in enumerate(plan):
            name, split, scan, lighting, position, minutes, setup = spec
            while True:
                banner("SESSION %s  (%d/%d)  %s | %s | %s light | %s | %.0f min" % (
                    name, i + 1, len(plan), split.upper(), scan, lighting, position,
                    args.pilot_minutes if split == "pilot" else (minutes or args.minutes)))
                say(setup)
                say(KEYS)
                a = ask("\nPress Enter to START %s  (s = skip, q = stop the experiment): " % name, args.auto)
                if a == "q":
                    raise KeyboardInterrupt
                if a == "s":
                    log_rows.append(dict(session=name, split=split, scan=scan, lighting=lighting, position=position,
                                         status="skipped", session_dir="", start="", end=""))
                    break
                start = time.strftime("%H:%M:%S")
                rc, d = run_session(spec, args, env, first=(i == 0))
                if d is None:
                    say("[FAIL] %s did not record anything (exit code %s)." % (name, rc))
                    if ask("Try %s again? [Y/n] " % name, args.auto) != "n":
                        continue
                    break
                res = after_session(d, args, env)
                say("\nSession %s: %s" % (name, res["status"]))
                log_rows.append(dict(session=name, split=split, scan=scan, lighting=lighting, position=position,
                                     status=res["status"], session_dir=str(d), start=start,
                                     end=time.strftime("%H:%M:%S")))
                if res["status"] == "REDO" and ask("%s must be recorded again. Redo now? [Y/n] " % name,
                                                   args.auto) != "n":
                    log_rows[-1]["status"] = "redone"
                    continue
                break
            with open(log_path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["session", "split", "scan", "lighting", "position", "status",
                                                  "start", "end", "session_dir"])
                w.writeheader()
                w.writerows(log_rows)
    except KeyboardInterrupt:
        say("\nExperiment stopped - evaluating what was recorded so far.")
    final_report(args, [r for r in log_rows if r["status"] not in ("redone",)], env)
    if dash is not None and args.auto:
        dash.terminate()
    elif dash is not None:
        say("The phone dashboard keeps running so the invigilator can finish deciding. Close it with Ctrl+C "
            "in this window when done.")
        try:
            dash.wait()
        except KeyboardInterrupt:
            dash.terminate()


if __name__ == "__main__":
    main()
