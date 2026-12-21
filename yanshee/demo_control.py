"""
PROCTA live-demo control panel - one page on the laptop that runs the whole demo.

  venv\\Scripts\\python demo_control.py            (or double-click demo.bat)
  -> opens http://localhost:8080 in the browser

It finds and checks the robot, starts the phone dashboard (QR code on the page), starts / stops / restarts the
detection session, shows the robot's live picture, the alerts as they happen, the session status and a log,
and makes the session report at the end. Only reachable from this laptop (127.0.0.1).
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from collections import deque
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_file

from procta_yanshee import thresholds as head_thr
from procta_yanshee.config import DetectionSettings

ROOT = Path(__file__).resolve().parent
PY = sys.executable
STOP_FILE = ROOT / ".demo_stop"
PREVIEW = ROOT / "live_preview.jpg"
THRESH_FILE = ROOT / "head_thresholds.json"   # left / right / down, read by launch.py every second
LOG = deque(maxlen=500)
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # localhost: never via a proxy
REQUEST_LINE = re.compile(r'"(GET|POST|PATCH|HEAD) [^"]* HTTP/1\.[01]" (2|3)\d\d')


def log(src, line):
    LOG.append("%s [%s] %s" % (time.strftime("%H:%M:%S"), src, line.rstrip()))


class Proc:
    """A child process whose output goes into the log (and is kept for parsing)."""

    def __init__(self, name, cmd, env=None):
        self.name, self.cmd, self.lines, self.t0 = name, cmd, deque(maxlen=400), time.time()
        log("panel", "start %s: %s" % (name, " ".join(str(c) for c in cmd[1:])))
        self.p = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding="utf-8", errors="replace", bufsize=1)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            if line.strip():
                self.lines.append(line.rstrip())
                if not REQUEST_LINE.search(line):      # the dashboard's per-request access lines: not shown
                    log(self.name, line)
        log("panel", "%s finished (exit code %s)" % (self.name, self.p.wait()))

    @property
    def running(self):
        return self.p.poll() is None

    def stop(self):
        if self.running:
            self.p.terminate()


# ---------------------------------------------------------------- state
S = {"robot_ip": None, "robot_ok": False, "robot_checked": None, "check_ok": None, "battery": None,
     "finding": False, "wifi": "", "laptop_ip": "", "session": None, "session_args": None, "dash": None,
     "action": None, "last_session_dir": None, "last_check_status": None, "report_running": None}
ARGS = None


def env():
    return dict(os.environ, PROCTA_DASHBOARD_URL="http://127.0.0.1:%d" % ARGS.dash_port, PYTHONUNBUFFERED="1")


def port_open(ip, port, timeout=0.6):
    import socket
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def wifi_info():
    try:
        out = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True,
                             timeout=5).stdout
        m = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.M)
        return m.group(1).strip() if m else "(not on Wi-Fi)"
    except Exception:
        return "?"


def background_monitor():
    """Wi-Fi name, laptop IP and whether the robot answers - refreshed every 5 s."""
    from run_experiment import lan_prefix
    while True:
        try:
            S["wifi"] = wifi_info()
            S["laptop_ip"] = lan_prefix()[0]
            if S["robot_ip"]:
                S["robot_ok"] = port_open(S["robot_ip"], 9090)
        except Exception as e:
            log("panel", "monitor: %s" % e)
        time.sleep(5)


def find_robot():
    from run_experiment import find_robot as scan
    S["finding"] = True
    log("panel", "looking for the robot on this network ...")
    try:
        hits = scan()
        if hits:
            S["robot_ip"] = hits[0]
            S["robot_ok"] = True
            log("panel", "robot found at %s%s" % (hits[0], "" if len(hits) == 1 else " (also %s)" % hits[1:]))
        else:
            log("panel", "NO robot found - laptop and robot must be on the same Wi-Fi; wake the robot up")
    finally:
        S["finding"] = False


def busy():
    a = S["action"]
    return (S["session"] is not None and S["session"].running) or (a is not None and a.running)


# ---------------------------------------------------------------- dashboard
def dash_get(path, timeout=1.5):
    with OPENER.open("http://127.0.0.1:%d%s" % (ARGS.dash_port, path), timeout=timeout) as r:
        return r.read()


def dash_status():
    up = port_open("127.0.0.1", ARGS.dash_port, 0.3)
    out = {"running": up, "url": None, "token": None, "alerts": 0, "pending": 0}
    if not up:
        return out
    try:
        tok = json.loads(dash_get("/host/token"))
        out.update(url=tok.get("url"), token=tok.get("token"), name=tok.get("name"))
        if tok.get("token"):
            a = json.loads(dash_get("/api/s/%s/alerts?limit=1" % tok["token"]))
            out.update(alerts=a.get("total", 0), pending=a.get("pending", 0))
    except Exception:
        pass
    return out


def start_dashboard():
    if port_open("127.0.0.1", ARGS.dash_port, 0.3):
        log("panel", "dashboard already running")
        return
    S["dash"] = Proc("dashboard", [PY, "-u", "-m", "procta_yanshee.dashboard", "--session",
                                   "PROCTA live demo %s" % time.strftime("%H:%M"), "--port", str(ARGS.dash_port)],
                     env())
    for _ in range(50):
        if port_open("127.0.0.1", ARGS.dash_port, 0.2):
            break
        time.sleep(0.2)


def new_dashboard_session():
    req = urllib.request.Request("http://127.0.0.1:%d/host/new" % ARGS.dash_port, method="POST",
                                 data=json.dumps({"name": "PROCTA live demo %s" % time.strftime("%H:%M")}).encode(),
                                 headers={"Content-Type": "application/json", "X-PROCTA": "1"})
    r = json.loads(OPENER.open(req, timeout=3).read())
    log("panel", "new dashboard session %s -> new QR code" % r.get("token"))


# ---------------------------------------------------------------- session
def session_dir():
    s = S["session"]
    if s is None:
        return None
    for line in s.lines:
        m = re.search(r"recording to (\S+)", line)
        if m:
            return ROOT / m.group(1)
    return None


def start_session(name, minutes, scan):
    if busy():
        raise RuntimeError("something is still running - stop it first")
    if not S["robot_ip"]:
        raise RuntimeError("no robot yet - press 'Find robot'")
    for p in (STOP_FILE, PREVIEW):
        if p.exists():
            p.unlink()
    if not port_open("127.0.0.1", ARGS.dash_port, 0.3):    # alerts only reach the phone if it runs first
        log("panel", "dashboard was not running - starting it before the session")
        start_dashboard()
    cmd = [PY, "-u", "launch.py", "--ip", S["robot_ip"], "--name", name, "--scan", scan, "--config", "B3",
           "--minutes", str(minutes), "--no-ask", "--split", "pilot", "--notes", "live demo",
           "--stop-file", str(STOP_FILE), "--preview", str(PREVIEW), "--thresholds", str(THRESH_FILE)]
    if scan in ("sweep", "adaptive"):
        cmd += ["--dwell", "8"]
    if scan == "focus":
        cmd += ["--dwell", "1.5"]
    S["session_args"] = (name, minutes, scan)
    S["session"] = Proc("session", cmd, env())
    S["session_started"] = time.time()


def stop_session(wait=True):
    s = S["session"]
    if s is None or not s.running:
        return
    STOP_FILE.write_text("stop")
    log("panel", "stopping the session (it saves everything first) ...")
    if wait:
        for _ in range(250):                        # up to 25 s for saving + the session check
            if not s.running:
                break
            time.sleep(0.1)
        if s.running:
            log("panel", "session did not stop in time - terminating it")
            s.stop()


def session_status():
    s = S["session"]
    d = session_dir()
    out = {"running": bool(s and s.running), "dir": str(d.name) if d else None, "alerts": [], "n_alerts": 0,
           "elapsed": None, "remaining": None, "fps": None, "stalled": False, "check": None}
    if s is None:
        return out
    name, minutes, scan = S["session_args"]
    out.update(name=name, scan=scan, minutes=minutes)
    if out["running"]:
        out["elapsed"] = int(time.time() - S["session_started"])
        if minutes:
            out["remaining"] = max(0, int(minutes * 60 - out["elapsed"]))
    recent = list(s.lines)[-30:]
    for line in reversed(recent):
        if "camera frames are back" in line:
            break
        if "no camera frames" in line:
            out["stalled"] = True
            break
    for line in s.lines:
        m = re.search(r"Session check: (\w+)", line)
        if m:
            out["check"] = m.group(1)
        m = re.search(r"battery (\d+)%", line)
        if m:
            S["battery"] = int(m.group(1))
    if d and d.exists():
        meta_t0 = S["session_started"]
        try:
            with open(d / "events_B3.csv", encoding="utf-8") as f:
                rows = [r for r in csv.DictReader(f) if r["action"] in ("open", "extend")]
            out["n_alerts"] = sum(r["action"] == "open" for r in rows)
            out["alerts"] = [{"t": time.strftime("%H:%M:%S", time.localtime(float(r["t"]))),
                              "event": {"E1_phone": "Phone in hand", "E3_head": "Head turned away"}.get(r["event"], r["event"]),
                              "who": r["seat"] or "id %s" % r["track_id"], "reason": r["reason"],
                              "action": r["action"]} for r in rows[-8:]][::-1]
        except (OSError, KeyError):
            pass
        try:
            with open(d / "health.csv", encoding="utf-8") as f:
                fps = [r["value"] for r in csv.DictReader(f) if r["kind"] == "proc_fps"]
            out["fps"] = fps[-1] if fps else None
        except OSError:
            pass
    return out


def steps(st):
    sess, dash = st["session"], st["dashboard"]
    hot = S["wifi"] and S["laptop_ip"].startswith("172.20.10.")
    return [
        {"label": "Laptop on the lab Wi-Fi (same as the robot)", "done": bool(S["wifi"]) and not hot,
         "hint": ("Connected to '%s' (%s). " % (S["wifi"], S["laptop_ip"])) +
                 ("That looks like a phone hotspot: switch to the lab Wi-Fi." if hot else "")},
        {"label": "Robot found", "done": bool(S["robot_ip"]) and S["robot_ok"],
         "hint": ("%s %s" % (S["robot_ip"], "answers" if S["robot_ok"] else "does NOT answer - wake it / check Wi-Fi"))
                 if S["robot_ip"] else "Press 'Find robot'"},
        {"label": "Robot checked (camera + head turn)", "done": bool(S["check_ok"]),
         "hint": "Press 'Check robot': the head turns left, centre, right" if not S["check_ok"] else
                 "OK at %s" % S["robot_checked"]},
        {"label": "Phone dashboard running - scan the QR code", "done": dash["running"],
         "hint": "Phone on the same Wi-Fi, scan the QR, keep the page open" if dash["running"] else
                 "Press 'Start dashboard'"},
        {"label": "Session running", "done": sess["running"],
         "hint": "Students sit and face their paper for the first 10 s (calibration)"},
        {"label": "Report made", "done": bool(S["last_session_dir"] and (Path(S["last_session_dir"]) / "report" /
                                                                          "report.html").exists()),
         "hint": "After the session: 'Make report'"},
    ]


# ---------------------------------------------------------------- web app
app = Flask(__name__)


@app.after_request
def no_cache(r):
    r.headers["Cache-Control"] = "no-store"
    return r


@app.get("/")
def page():
    return Response(PAGE, mimetype="text/html")


@app.get("/api/status")
def status():
    sess = session_status()
    if sess["dir"]:
        S["last_session_dir"] = str(ROOT / "sessions" / sess["dir"])
    a = S["action"]
    st = {"robot": {"ip": S["robot_ip"], "ok": S["robot_ok"], "finding": S["finding"], "battery": S["battery"],
                    "checked": S["robot_checked"], "check_ok": S["check_ok"]},
          "wifi": S["wifi"], "laptop_ip": S["laptop_ip"], "dashboard": dash_status(), "session": sess,
          "action": {"name": a.name, "running": a.running} if a else None,
          "busy": busy(), "last_session": Path(S["last_session_dir"]).name if S["last_session_dir"] else None,
          "report": bool(S["last_session_dir"] and (Path(S["last_session_dir"]) / "report" / "report.html").exists()),
          "log": list(LOG)[-80:]}
    st["steps"] = steps(st)
    return jsonify(st)


def ok(msg="ok"):
    return jsonify({"ok": True, "msg": msg})


def fail(msg, code=400):
    log("panel", "ERROR: " + msg)
    return jsonify({"ok": False, "msg": msg}), code


@app.post("/api/find")
def api_find():
    if S["finding"]:
        return ok("already looking")
    threading.Thread(target=find_robot, daemon=True).start()
    return ok("looking for the robot ...")


@app.post("/api/check")
def api_check():
    if busy():
        return fail("stop the session first")
    if not S["robot_ip"]:
        return fail("find the robot first")
    S["check_ok"] = None
    S["action"] = Proc("check", [PY, "-u", "launch.py", "--ip", S["robot_ip"], "--check"], env())

    def watch(p=S["action"]):
        p.p.wait()
        time.sleep(0.3)
        S["check_ok"] = any("check finished" in l for l in p.lines)
        S["robot_checked"] = time.strftime("%H:%M:%S")
        for l in p.lines:
            m = re.search(r"battery (\d+)%", l)
            if m:
                S["battery"] = int(m.group(1))
    threading.Thread(target=watch, daemon=True).start()
    return ok("checking the robot ...")


@app.post("/api/calibrate")
def api_calibrate():
    if busy():
        return fail("stop the session first")
    if not S["robot_ip"]:
        return fail("find the robot first")
    S["action"] = Proc("calibrate", [PY, "-u", "launch.py", "--ip", S["robot_ip"], "--calibrate"], env())
    return ok("calibrating (people in front of the robot keep still) ...")


@app.post("/api/dashboard/start")
def api_dash_start():
    threading.Thread(target=start_dashboard, daemon=True).start()
    return ok("starting the dashboard ...")


@app.post("/api/dashboard/new")
def api_dash_new():
    try:
        new_dashboard_session()
    except Exception as e:
        return fail("could not start a new dashboard session: %s" % e)
    return ok("new dashboard session: scan the new QR code")


@app.post("/api/session/start")
def api_start():
    b = request.get_json(silent=True) or {}
    name = re.sub(r"[^A-Za-z0-9_-]", "", b.get("name") or "") or "demo"
    try:
        start_session(name, float(b.get("minutes") or 0), b.get("scan") or "static")
    except Exception as e:
        return fail(str(e))
    return ok("session started")


def head_thresholds():
    """Values the next / running session uses: the panel's file over the config.py defaults."""
    ds = DetectionSettings()
    try:
        head_thr.apply(ds, head_thr.load(THRESH_FILE))
    except ValueError:
        pass
    return head_thr.current(ds)


@app.get("/api/thresholds")
def api_thresholds():
    return jsonify(values=head_thresholds(), defaults=head_thr.current(DetectionSettings()),
                   limits=head_thr.LIMITS)


@app.post("/api/thresholds")
def api_set_thresholds():
    b = request.get_json(silent=True) or {}
    if b.get("reset"):
        b = head_thr.current(DetectionSettings())
    try:
        head_thr.save(THRESH_FILE, {k: b[k] for k in ("left", "right", "down") if k in b})
    except ValueError as e:
        return fail(str(e))
    c = head_thresholds()
    log("panel", "head thresholds: left %.2f right %.2f down %s" % (c["left"], c["right"],
                                                                     "off" if not c["down"] else "%.2f" % c["down"]))
    running = S.get("session") is not None and S["session"].running
    return ok("thresholds saved - %s" % ("the running session uses them within 1 s" if running
                                         else "used from the next session"))


@app.post("/api/session/stop")
def api_stop():
    threading.Thread(target=stop_session, daemon=True).start()
    return ok("stopping ...")


@app.post("/api/session/restart")
def api_restart():
    if not S["session_args"]:
        return fail("no session to restart yet")

    def work():
        stop_session()
        name, minutes, scan = S["session_args"]
        try:
            start_session(name, minutes, scan)
        except Exception as e:
            log("panel", "ERROR restarting: %s" % e)
    threading.Thread(target=work, daemon=True).start()
    return ok("restarting the session ...")


@app.post("/api/report")
def api_report():
    d = S["last_session_dir"]
    if not d:
        return fail("no finished session yet")
    if S["session"] is not None and S["session"].running:
        return fail("stop the session first")
    S["action"] = Proc("report", [PY, "-u", "tools/make_report.py", d], env())
    return ok("making the report (about 30 s) ...")


@app.get("/report")
def open_report():
    d = S["last_session_dir"]
    p = Path(d) / "report" / "report.html" if d else None
    if not p or not p.exists():
        return Response("No report yet: press 'Make report' after the session.", mimetype="text/plain")
    return send_file(p)


@app.get("/preview.jpg")
def preview():
    if not PREVIEW.exists():
        return Response(status=204)
    try:
        return Response(PREVIEW.read_bytes(), mimetype="image/jpeg")
    except OSError:
        return Response(status=204)


@app.get("/qr.png")
def qr():
    try:
        return Response(dash_get("/host/qr.png", 2), mimetype="image/png")
    except Exception:
        return Response(status=204)


PAGE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>PROCTA demo control</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#f4f5f7;--card:#fff;--ink:#16181d;--mut:#5d6470;--ok:#0d8a4e;--bad:#c62f2f;--warn:#b86e00;--acc:#1f4e8c;--line:#dfe2e7}
*{box-sizing:border-box} body{margin:0;font-family:Segoe UI,Arial,sans-serif;background:var(--bg);color:var(--ink)}
header{background:var(--acc);color:#fff;padding:10px 18px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
header h1{font-size:19px;margin:0} .pill{background:rgba(255,255,255,.16);padding:4px 10px;border-radius:12px;font-size:14px}
main{display:grid;grid-template-columns:330px 1fr 340px;gap:12px;padding:12px}
@media(max-width:1200px){main{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
h2{font-size:15px;margin:0 0 8px;text-transform:uppercase;letter-spacing:.04em;color:var(--mut)}
.step{display:flex;gap:10px;padding:7px 0;border-bottom:1px solid var(--line)} .step:last-child{border:0}
.dot{width:22px;height:22px;border-radius:50%;flex:none;display:grid;place-items:center;color:#fff;font-weight:700;font-size:13px;background:#b9bec7}
.dot.on{background:var(--ok)} .step b{display:block;font-size:14px} .step span{font-size:12.5px;color:var(--mut)}
button{font:inherit;font-size:14px;padding:9px 12px;border-radius:8px;border:1px solid var(--line);background:#fff;cursor:pointer;margin:3px 0;width:100%;text-align:left}
button.pri{background:var(--acc);color:#fff;border-color:var(--acc)} button.go{background:var(--ok);color:#fff;border-color:var(--ok)}
button.stop{background:var(--bad);color:#fff;border-color:var(--bad)} button:disabled{opacity:.45;cursor:not-allowed}
.row{display:flex;gap:6px} .row>*{flex:1} label{font-size:12.5px;color:var(--mut)}
input,select{font:inherit;width:100%;padding:7px;border:1px solid var(--line);border-radius:7px;margin:2px 0 6px}
#preview{width:100%;background:#111;border-radius:8px;min-height:300px;object-fit:contain;display:block}
.big{font-size:28px;font-weight:700} .stat{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:10px 0}
.stat div{background:var(--bg);border-radius:8px;padding:8px} .stat small{color:var(--mut);display:block;font-size:12px}
.stat b{font-size:20px} .alert{border-left:4px solid var(--bad);background:#fff4f4;padding:6px 10px;margin:6px 0;border-radius:4px}
.alert.ext{border-color:var(--warn);background:#fff8ec} .alert b{display:block} .alert span{font-size:12.5px;color:var(--mut)}
#qr{width:100%;max-width:260px;display:block;margin:6px auto;image-rendering:pixelated}
#url{font-size:12px;word-break:break-all;color:var(--mut);text-align:center}
#log{font-family:Consolas,monospace;font-size:12px;background:#111;color:#d6e2d6;height:230px;overflow:auto;padding:8px;border-radius:8px;white-space:pre-wrap}
.thr{display:grid;grid-template-columns:64px 1fr 62px;gap:6px;align-items:center}
.thr input[type=range]{padding:0;margin:0} .thr b{font-size:13px}
.banner{padding:10px 14px;border-radius:8px;margin-bottom:10px;font-weight:600;display:none}
.banner.bad{background:#fde5e5;color:var(--bad);display:block} .banner.warn{background:#fff1d6;color:var(--warn);display:block}
.banner.good{background:#ddf3e7;color:var(--ok);display:block}
#toast{position:fixed;bottom:16px;left:50%;transform:translateX(-50%);background:#16181d;color:#fff;padding:8px 14px;border-radius:8px;display:none}
</style></head><body>
<header><h1>PROCTA &middot; Yanshee live demo</h1>
<span class="pill" id="h-wifi">Wi-Fi ?</span><span class="pill" id="h-robot">robot ?</span>
<span class="pill" id="h-dash">dashboard ?</span><span class="pill" id="h-sess">no session</span></header>
<main>
<section>
 <div class="card"><h2>Steps</h2><div id="steps"></div></div>
 <div class="card" style="margin-top:12px"><h2>Robot</h2>
  <button class="pri" id="b-find" onclick="post('/api/find')">1 &middot; Find robot</button>
  <button class="pri" id="b-check" onclick="post('/api/check')">2 &middot; Check robot (head turns)</button>
  <button id="b-cal" onclick="post('/api/calibrate')">Calibrate focus mode (only for 'focus')</button>
 </div>
 <div class="card" style="margin-top:12px"><h2>Session</h2>
  <div class="row"><div><label>Name</label><input id="name" value="demo"></div>
  <div><label>Minutes (0 = until Stop)</label><input id="minutes" type="number" value="5" min="0" step="1"></div></div>
  <label>Head mode</label><select id="scan"><option value="static">static - looks straight (recommended)</option>
  <option value="sweep">sweep - turns 60 / 90 / 120</option><option value="adaptive">adaptive - stays where something happens</option>
  <option value="focus">focus - follows suspicious students (calibrate first)</option></select>
  <button class="go" id="b-start" onclick="startSession()">4 &middot; Start session</button>
  <button class="stop" id="b-stop" onclick="post('/api/session/stop')">Stop session (saves everything)</button>
  <button id="b-restart" onclick="post('/api/session/restart')">Restart session</button>
  <button id="b-report" onclick="post('/api/report')">5 &middot; Make report of the last session</button>
  <button id="b-open" onclick="window.open('/report','_blank')">Open report</button>
 </div>
 <div class="card" style="margin-top:12px"><h2>Head thresholds</h2>
  <div style="font-size:12.5px;color:var(--mut);margin-bottom:6px">How far the head may move before it counts as
   <b>turned</b>, as a fraction of the shoulder width. Lower = more sensitive (more alerts). Left / right as seen in
   the camera picture. Changes reach a running session within a second.</div>
  <div id="thr"></div>
  <div class="row"><button class="pri" onclick="saveThr()">Apply</button><button onclick="post('/api/thresholds',{reset:true}).then(loadThr)">Defaults</button></div>
  <div style="font-size:12px;color:var(--mut)">Tip: the live picture shows <b>h</b> (sideways, 0 = straight) and
   <b>up</b> (nose height above the shoulders) for every student.</div>
 </div>
</section>
<section>
 <div id="banner" class="banner"></div>
 <div class="card"><h2>Robot camera (live)</h2><img id="preview" alt="">
  <div class="stat"><div><small>Status</small><b id="s-state">idle</b></div><div><small>Time</small><b id="s-time">-</b></div>
  <div><small>Alerts</small><b id="s-alerts">0</b></div><div><small>Speed</small><b id="s-fps">-</b></div></div>
 </div>
 <div class="card" style="margin-top:12px"><h2>Alerts (PROCTA, B3)</h2><div id="alerts"><span style="color:var(--mut)">No alerts yet.</span></div></div>
 <div class="card" style="margin-top:12px"><h2>Log</h2><div id="log"></div></div>
</section>
<section>
 <div class="card"><h2>3 &middot; Phone dashboard</h2>
  <button class="pri" id="b-dash" onclick="post('/api/dashboard/start')">Start dashboard</button>
  <img id="qr" alt=""><div id="url"></div>
  <div class="stat" style="grid-template-columns:1fr 1fr"><div><small>Alerts on phone</small><b id="d-alerts">0</b></div>
  <div><small>Not yet decided</small><b id="d-pending">0</b></div></div>
  <button id="b-newqr" onclick="post('/api/dashboard/new')">New dashboard session (new QR)</button>
  <p style="font-size:12.5px;color:var(--mut)">Phone on the same Wi-Fi as the laptop, mobile data off. Tap <b>OK</b> or <b>Ignore</b> on every alert.</p>
 </div>
 <div class="card" style="margin-top:12px"><h2>Battery &amp; robot</h2><div id="robotinfo" style="font-size:14px"></div></div>
 <div class="card" style="margin-top:12px"><h2>Keys in the video window</h2><div style="font-size:13px;line-height:1.6">
  Click the video window first.<br><b>1/2/3</b> then <b>p</b> phone, <b>h</b> head, <b>c</b> look-alike (start + end)<br>
  <b>o</b> occlusion &middot; <b>x</b> something unusual &middot; <b>q</b> stop</div></div>
</section></main><div id="toast"></div>
<script>
let qrToken=null, lastLogLen=0;
function toast(m){const t=document.getElementById('toast');t.textContent=m;t.style.display='block';clearTimeout(t._h);t._h=setTimeout(()=>t.style.display='none',3500)}
async function post(u,body){try{const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});
 const j=await r.json();toast(j.msg||'');}catch(e){toast('panel not reachable')} setTimeout(refresh,300)}
const THR=[['left','Left',''],['right','Right',''],['down','Down','0 = off']];
async function loadThr(){let j;try{j=await (await fetch('/api/thresholds')).json()}catch(e){return}
 document.getElementById('thr').innerHTML=THR.map(([k,l,n])=>{const [lo,hi]=j.limits[k];return `<div class="thr"><b>${l}</b>
  <input type="range" id="r-${k}" min="${lo}" max="${Math.min(hi,0.8)}" step="0.01" value="${j.values[k]}" oninput="document.getElementById('t-${k}').value=this.value">
  <input type="number" id="t-${k}" min="${lo}" max="${hi}" step="0.01" value="${j.values[k]}" oninput="document.getElementById('r-${k}').value=this.value"></div>
  <div style="font-size:11.5px;color:var(--mut);margin:-2px 0 4px 70px">default ${j.defaults[k]}${n?' ('+n+')':''}</div>`}).join('')}
function saveThr(){const b={};THR.forEach(([k])=>b[k]=document.getElementById('t-'+k).value);post('/api/thresholds',b).then(loadThr)}
function startSession(){post('/api/session/start',{name:document.getElementById('name').value,
 minutes:document.getElementById('minutes').value,scan:document.getElementById('scan').value})}
function mmss(s){if(s==null)return'-';return String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')}
function esc(s){return String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
async function refresh(){let s;try{s=await (await fetch('/api/status')).json()}catch(e){return}
 const R=s.robot,D=s.dashboard,X=s.session;
 document.getElementById('h-wifi').textContent='Wi-Fi: '+(s.wifi||'?');
 document.getElementById('h-robot').textContent=R.finding?'looking for robot...':(R.ip?('robot '+R.ip+(R.ok?' ✓':' ✗')):'robot not found');
 document.getElementById('h-dash').textContent=D.running?'dashboard ✓':'dashboard off';
 document.getElementById('h-sess').textContent=X.running?('RECORDING '+(X.name||'')):(s.last_session?('last: '+s.last_session):'no session');
 document.getElementById('steps').innerHTML=s.steps.map((st,i)=>`<div class="step"><div class="dot ${st.done?'on':''}">${st.done?'✓':i+1}</div><div><b>${esc(st.label)}</b><span>${esc(st.hint)}</span></div></div>`).join('');
 const act=s.action&&s.action.running?s.action.name:null;
 document.getElementById('s-state').textContent=X.running?'recording':(act||'idle');
 document.getElementById('s-time').textContent=X.running?(mmss(X.elapsed)+(X.remaining!=null?' / -'+mmss(X.remaining):'')):'-';
 document.getElementById('s-alerts').textContent=X.n_alerts||0;
 document.getElementById('s-fps').textContent=X.fps?(Number(X.fps).toFixed(1)+' fps'):'-';
 const b=document.getElementById('banner');
 if(X.stalled){b.className='banner bad';b.textContent='No camera frames from the robot - it may be asleep or off the Wi-Fi. Wake it; the session continues by itself.'}
 else if(R.ip&&!R.ok){b.className='banner bad';b.textContent='The robot at '+R.ip+' does not answer. Wake it up / check the Wi-Fi, then press Find robot.'}
 else if(X.check){b.className='banner '+(X.check==='REDO'?'bad':X.check==='WARN'?'warn':'good');b.textContent='Last session check: '+X.check+(X.check==='REDO'?' - record it again':'')}
 else{b.className='banner'}
 const busy=s.busy;
 document.getElementById('b-find').disabled=R.finding||X.running;
 document.getElementById('b-check').disabled=busy||!R.ip; document.getElementById('b-cal').disabled=busy||!R.ip;
 document.getElementById('b-start').disabled=busy||!R.ip; document.getElementById('b-stop').disabled=!X.running;
 document.getElementById('b-restart').disabled=!X.name; document.getElementById('b-report').disabled=busy||!s.last_session;
 document.getElementById('b-open').disabled=!s.report; document.getElementById('b-dash').disabled=D.running;
 document.getElementById('b-newqr').disabled=!D.running||X.running;
 if(D.running&&D.token!==qrToken){qrToken=D.token;document.getElementById('qr').src='/qr.png?'+Date.now()}
 if(!D.running){qrToken=null;document.getElementById('qr').removeAttribute('src')}
 document.getElementById('url').textContent=D.url||'';
 document.getElementById('d-alerts').textContent=D.alerts||0; document.getElementById('d-pending').textContent=D.pending||0;
 document.getElementById('robotinfo').innerHTML=`IP: <b>${esc(R.ip||'-')}</b><br>Answers: <b>${R.ok?'yes':'no'}</b><br>Battery: <b>${R.battery!=null?R.battery+'%':'-'}</b>${R.battery!=null&&R.battery<25?' <span style="color:var(--bad)">charge it!</span>':''}<br>Last check: <b>${R.check_ok===true?'OK':R.check_ok===false?'FAILED':'-'}</b> ${esc(R.checked||'')}`;
 document.getElementById('alerts').innerHTML=(X.alerts&&X.alerts.length)?X.alerts.map(a=>`<div class="alert ${a.action==='extend'?'ext':''}"><b>${esc(a.t)} &middot; ${esc(a.event)} &middot; ${esc(a.who)}${a.action==='extend'?' (seen again)':''}</b><span>${esc(a.reason)}</span></div>`).join(''):'<span style="color:var(--mut)">No alerts yet.</span>';
 const L=document.getElementById('log'); const atEnd=L.scrollTop+L.clientHeight>=L.scrollHeight-20;
 L.textContent=s.log.join('\n'); if(atEnd)L.scrollTop=L.scrollHeight;
 if(X.running){document.getElementById('preview').src='/preview.jpg?'+Date.now()}}
setInterval(refresh,1000);refresh();loadThr();
</script></body></html>"""


def main():
    global ARGS
    ap = argparse.ArgumentParser(description="PROCTA live-demo control panel")
    ap.add_argument("--ip", default=None, help="robot IP (default: find it automatically)")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--dash-port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    ARGS = ap.parse_args()
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)   # no line per poll in the terminal
    for p in (STOP_FILE, PREVIEW):
        if p.exists():
            p.unlink()
    threading.Thread(target=background_monitor, daemon=True).start()
    if ARGS.ip:
        S["robot_ip"] = ARGS.ip
    else:
        threading.Thread(target=find_robot, daemon=True).start()
    url = "http://localhost:%d" % ARGS.port
    print("\nPROCTA demo control panel: %s  (keep this window open; Ctrl+C to quit)\n" % url, flush=True)
    if not ARGS.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        app.run(host="127.0.0.1", port=ARGS.port, threaded=True, use_reloader=False)
    finally:
        stop_session()
        if S["dash"] is not None:
            S["dash"].stop()


if __name__ == "__main__":
    main()
