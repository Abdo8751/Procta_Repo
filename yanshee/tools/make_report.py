"""
Write a self-contained report of one session, with frames and figures (for the thesis).

  python tools/make_report.py sessions/run3_20261210-163639
  python tools/make_report.py sessions/run3_... --no-blur        # only with the volunteers' permission
  python tools/make_report.py sessions/run3_... --trace-event E3_head --trace-alert 11   # head-turn trace

Creates  <session>/report/report.html  (all images embedded: open it, print it, copy from it)
         <session>/report/report.pdf   (if Microsoft Edge is installed)
         <session>/report/img/*.png    (every figure and frame separately, to paste into Word)
Faces are blurred by default (the consent form promises it): the top 45% of each student's box.
Uses only the recorded files (video, frames, observations, alerts); B0-B3 are re-run from the
observations if their alert files are missing.
"""
import argparse
import base64
import csv
import html
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

CONFIGS = ["B0", "B1", "B2", "B3"]
NAMES = {"B0": "B0 frame-level baseline", "B1": "B1 + temporal", "B2": "B2 + context", "B3": "B3 PROCTA (+ dedup)"}
EV = {"E1_phone": "Phone in hand", "E3_head": "Head turned away", "E2_exchange": "Exchange"}
ORANGE = (40, 170, 255)


def read(p):
    if not Path(p).exists():
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def mmss(s):
    s = max(0, int(round(s)))
    return "%02d:%02d" % (s // 60, s % 60)


class Video:
    def __init__(self, d):
        self.cap = cv2.VideoCapture(str(d / "video.mp4"))
        self.ts = np.array([float(r["t"]) for r in read(d / "frames.csv")])

    def at(self, t):
        i = int(np.argmin(np.abs(self.ts - t)))
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, img = self.cap.read()
        return (i, img) if ok else (i, None)


def blur_heads(img, boxes):
    """Blur the top ~45% of every person box (where the face is)."""
    h, w = img.shape[:2]
    for b in boxes:
        x1, y1, x2, y2 = [int(v) for v in b]
        hy = y1 + int(0.45 * (y2 - y1))
        x1, x2, y1, hy = max(0, x1), min(w, x2), max(0, y1), min(h, hy)
        if x2 - x1 > 4 and hy - y1 > 4:
            roi = img[y1:hy, x1:x2]
            k = max(15, ((x2 - x1) // 3) | 1)
            img[y1:hy, x1:x2] = cv2.GaussianBlur(roi, (k, k), 0)
    return img


def annotate(img, box, label, sub, blur, all_boxes):
    img = img.copy()
    if blur:
        blur_heads(img, all_boxes)
    if box is not None:
        x1, y1, x2, y2 = [int(v) for v in box]
        cv2.rectangle(img, (x1, y1), (x2, y2), ORANGE, 3)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        y = max(0, y1 - th - 12)
        cv2.rectangle(img, (x1, y), (x1 + tw + 10, y + th + 10), ORANGE, -1)
        cv2.putText(img, label, (x1 + 5, y + th + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (20, 20, 20), 2)
    cv2.putText(img, sub, (10, img.shape[0] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
    cv2.putText(img, sub, (10, img.shape[0] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    return img


def save_png(path, img):
    cv2.imwrite(str(path), img)
    return path


def b64(path):
    return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode()


def main():
    ap = argparse.ArgumentParser(description="session report with frames and figures")
    ap.add_argument("session")
    ap.add_argument("--no-blur", action="store_true", help="show faces (only with the volunteers' permission)")
    ap.add_argument("--max-alerts", type=int, default=30)
    ap.add_argument("--trace-event", default="E1_phone", choices=["E1_phone", "E3_head"],
                    help="event of the example trace: the first B3 alert of this event (default E1_phone)")
    ap.add_argument("--trace-alert", type=int, default=None, help="B3 alert id for the example trace")
    a = ap.parse_args()
    d = Path(a.session)
    meta = json.loads((d / "meta.json").read_text()) if (d / "meta.json").exists() else {}
    t0 = meta.get("t_begin") or float(read(d / "frames.csv")[0]["t"])
    out = d / "report"
    img_dir = out / "img"
    img_dir.mkdir(parents=True, exist_ok=True)
    blur = not a.no_blur

    # alerts of every configuration (re-run from observations if missing)
    if any(not (d / ("alerts_%s.csv" % c)).exists() for c in CONFIGS) and (d / "observations.csv").exists():
        from replay import replay_from_obs
        replay_from_obs(d, CONFIGS)
    alerts = {c: read(d / ("alerts_%s.csv" % c)) for c in CONFIGS}
    frames = read(d / "frames.csv")
    ts = [float(r["t"]) for r in frames]
    length = ts[-1] - ts[0] if ts else 0.0
    hours = length / 3600 if length else float("nan")
    obs = read(d / "observations.csv")
    boxes_at = {}
    for o in obs:
        boxes_at.setdefault(int(o["frame_idx"]), []).append(
            ((int(o["view"]), int(o["track_id"])), [float(o[k]) for k in ("x1", "y1", "x2", "y2")]))
    health = read(d / "health.csv")
    gaps = [float(r["value"]) for r in health if r["kind"] == "frame_gap"]
    fps = [float(r["value"]) for r in health if r["kind"] == "proc_fps"]
    gt = read(d / "gt.csv")
    ids = {k for v in boxes_at.values() for k, _ in v}
    info = meta.get("session_info") or {}

    # ---------------- figures
    counts = {c: {ev: sum(x["event"] == ev for x in alerts[c]) for ev in ("E1_phone", "E3_head")} for c in CONFIGS}
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    x = np.arange(len(CONFIGS))
    ph = [counts[c]["E1_phone"] for c in CONFIGS]
    hd = [counts[c]["E3_head"] for c in CONFIGS]
    ax.bar(x, ph, 0.6, label="phone in hand", color="#1f77b4")
    ax.bar(x, hd, 0.6, bottom=ph, label="head turned away", color="#ff7f0e")
    for i, c in enumerate(CONFIGS):
        ax.text(i, ph[i] + hd[i] + 0.5, str(ph[i] + hd[i]), ha="center", fontweight="bold")
    ax.set_xticks(x, [NAMES[c] for c in CONFIGS], fontsize=8)
    ax.set_ylabel("alerts in the session")
    ax.set_title("Alerts the invigilator must review: same recording, same detections")
    ax.legend()
    fig.tight_layout()
    f_bar = img_dir / "fig_alerts_per_config.png"
    fig.savefig(f_bar, dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 3.2))
    for row, c in enumerate(["B3", "B2", "B1", "B0"]):
        for al in alerts[c]:
            s = float(al["open_t"]) - t0
            e = max(float(al.get("close_t") or al["last_t"]) - t0, s + 1.5)
            ax.barh(row, e - s, left=s, height=0.6, color="#1f77b4" if al["event"] == "E1_phone" else "#ff7f0e",
                    edgecolor="k", linewidth=0.3)
    for g in gt:
        s = float(g["start_t"]) - t0
        ax.axvspan(s, float(g["end_t"]) - t0, color="green", alpha=0.12)
    ax.set_yticks(range(4), ["B3", "B2", "B1", "B0"])
    ax.set_xlabel("session time (s)")
    ax.set_title("When each configuration raised alerts (blue = phone, orange = head; green = ground truth)")
    ax.set_xlim(0, length)
    fig.tight_layout()
    f_time = img_dir / "fig_timeline.png"
    fig.savefig(f_time, dpi=140)
    plt.close(fig)

    # ---------------- evidence frames for every B3 alert
    vid = Video(d)
    window = (meta.get("settings", {}).get("VerifierSettings", {}) or {}).get("window_s", 3.0)
    cards = []
    for al in alerts["B3"][:a.max_alerts]:
        ot = float(al["open_t"])
        key = (int(al["view"]), int(al["track_id"]))
        behave = 5.0 if al["event"] == "E3_head" else window
        shots = []
        for k, (tt, what) in enumerate([(ot - behave, "behaviour starts"), (ot - behave / 2, "being confirmed"),
                                        (ot, "ALERT raised")]):
            i, img = vid.at(tt)
            if img is None:
                continue
            here = boxes_at.get(i, [])
            box = next((b for kk, b in here if kk == key), None)
            label = "%s id%d" % (EV.get(al["event"], al["event"]), key[1])
            img = annotate(img, box, label, "%s  t=%s" % (what, mmss(tt - t0)), blur, [b for _, b in here])
            p = save_png(img_dir / ("alert%02d_%d.png" % (int(al["alert_id"]), k + 1)), img)
            shots.append(p)
        cards.append((al, shots))

    # ---------------- example trace (raw frame -> observation -> rule -> clip -> alert)
    trace_png = None
    try:
        from tools import sweep
        from replay import run_from_obs
        vers, _ = run_from_obs(d, {"B3_%s_%s" % sweep.FROZEN: sweep.settings_grid()[("B3",) + sweep.FROZEN]},
                               record=True)
        names = {("B3",) + sweep.FROZEN: "B3_%s_%s" % sweep.FROZEN}
        b3 = vers[names[("B3",) + sweep.FROZEN]].alerts
        print("B3 (%.0f s, %.1f) alerts for the trace:" % sweep.FROZEN)
        for x in b3:
            print("  id %2d  %-8s  view%d id%-3d  open %6.1f s  close %s" % (
                x.alert_id, x.event, x.key[0], x.key[1], x.open_t - t0,
                "-" if x.close_t is None else "%.1f s" % (x.close_t - t0)))
        if a.trace_alert is not None:
            pick = a.trace_alert
        else:
            pick = next((x.alert_id for x in b3 if x.event == a.trace_event), None) or \
                (b3[0].alert_id if b3 else None)
        print("trace: B3 alert %s (%s)" % (pick, a.trace_event if a.trace_alert is None else "--trace-alert"))
        if pick is not None:
            trace_png = sweep.trace(str(d), pick, vers, names, img_dir, blur=blur)
    except Exception as e:   # the report must not fail because of the trace
        print("trace skipped: %s" % e)

    # ---------------- HTML
    e = html.escape
    b0n, b3n = len(alerts["B0"]), len(alerts["B3"])
    red = 100 * (b0n - b3n) / b0n if b0n else 0
    rows = "".join(
        "<tr><td>%s</td><td>%d</td><td>%d</td><td>%d</td><td>%.0f</td></tr>" % (
            e(NAMES[c]), len(alerts[c]), counts[c]["E1_phone"], counts[c]["E3_head"],
            len(alerts[c]) / hours if hours == hours else 0) for c in CONFIGS)
    alert_rows = "".join(
        "<tr><td>%s</td><td>%s</td><td>id%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            mmss(float(al["open_t"]) - t0), mmss(float(al.get("close_t") or al["last_t"]) - t0), al["track_id"],
            e(EV.get(al["event"], al["event"])), e(al["reason"]), al["confidence"]) for al in alerts["B3"])
    card_html = "".join(
        "<div class='card'><h3>Alert %s &middot; %s &middot; student id%s &middot; %s</h3><p>%s</p>"
        "<div class='shots'>%s</div></div>" % (
            al["alert_id"], e(EV.get(al["event"], al["event"])), al["track_id"], mmss(float(al["open_t"]) - t0),
            e(al["reason"]), "".join("<img src='%s'>" % b64(p) for p in shots)) for al, shots in cards)
    gt_note = ("%d ground-truth events were logged." % len(gt)) if gt else (
        "No ground-truth keys were pressed in this session, so event recall, precision, false alerts per hour "
        "and detection delay cannot be computed; the numbers below compare how many alerts each configuration "
        "raised on the identical recording (review burden).")
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>PROCTA session report</title>
<style>
body{{font-family:Arial,Helvetica,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#111;line-height:1.45}}
h1{{font-size:24px}} h2{{font-size:19px;border-bottom:2px solid #333;padding-bottom:3px;margin-top:30px}}
h3{{font-size:15px;margin:4px 0}} table{{border-collapse:collapse;width:100%;margin:8px 0}}
td,th{{border:1px solid #999;padding:4px 8px;text-align:left;font-size:14px}} th{{background:#eee}}
img{{max-width:100%}} .shots{{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}}
.card{{border:1px solid #bbb;padding:8px 10px;margin:12px 0;break-inside:avoid}} .note{{background:#f4f4f4;padding:8px 12px}}
.big{{font-size:20px;font-weight:bold}} figure{{margin:10px 0;break-inside:avoid}} figcaption{{font-size:13px;color:#444}}
</style></head><body>
<h1>PROCTA on the Yanshee robot - session report</h1>
<p>Session <b>{e(d.name)}</b>, recorded {e(str(meta.get('started', '')))} to {e(str(meta.get('ended', '')))}.
Report generated {time.strftime('%Y-%m-%d %H:%M')}. {'Faces are blurred.' if blur else ''}</p>

<h2>1. Summary</h2>
<p class="big">On the same recording, PROCTA (B3) raised {b3n} alerts where the frame-level baseline (B0) raised {b0n}:
{red:.0f}% fewer alerts for the invigilator to review.</p>
<p class="note">{e(gt_note)}</p>

<h2>2. Setup</h2>
<table><tr><th>Item</th><th>Value</th></tr>
<tr><td>Robot</td><td>UBTECH Yanshee, head servo NeckLR, camera 640x480 at {meta.get('camera_fps', 0):.1f} fps</td></tr>
<tr><td>Head scan mode</td><td>{e(str(meta.get('scan', meta.get('args', {}).get('scan', ''))))}</td></tr>
<tr><td>Live configuration</td><td>{e(str(meta.get('args', {}).get('config', 'B3')))} (B0-B2 re-run afterwards on the same observations)</td></tr>
<tr><td>Session length</td><td>{mmss(length)} ({len(frames)} frames)</td></tr>
<tr><td>Participants</td><td>{e(str(info.get('participants', '')))} {e(str(info.get('participant_ids', '')))}</td></tr>
<tr><td>Room / platform / distances</td><td>{e(str(info.get('room_size', '')))} / {e(str(info.get('platform_height_cm', '')))} cm / {e(str(info.get('seat_distances_m', '')))}</td></tr>
<tr><td>Lighting / position</td><td>{e(str(meta.get('lighting', '')))} / {e(str(meta.get('position', '')))}</td></tr>
<tr><td>Detectors</td><td>YOLOv8n (phone) + YOLOv8n-pose with ByteTrack, image size {meta.get('args', {}).get('imgsz', 416)}</td></tr>
<tr><td>Frozen rules (B3)</td><td>phone: near a wrist in &ge;70% of frames over 3 s; head: one turn &ge;5 s, or 3 turns &ge;1 s within 30 s; repeats within 30 s merged</td></tr>
</table>

<h2>3. Alerts per configuration</h2>
<table><tr><th>Configuration</th><th>Alerts</th><th>Phone</th><th>Head</th><th>Alerts per hour</th></tr>{rows}</table>
<figure><img src="{b64(f_bar)}"><figcaption>Figure 1. Alerts per configuration on the identical recording.</figcaption></figure>
<figure><img src="{b64(f_time)}"><figcaption>Figure 2. Alert timeline: the frame-level baseline fires on every
short glance and flicker; the temporal and contextual rules (B1-B3) keep only sustained behaviour.</figcaption></figure>

<h2>4. PROCTA (B3) alerts</h2>
<table><tr><th>From</th><th>To</th><th>Student</th><th>Event</th><th>Rule that fired</th><th>Confidence</th></tr>{alert_rows}</table>

<h2>5. Evidence frames</h2>
<p>For every B3 alert: the start of the behaviour, the middle of the confirmation window, and the moment the
alert was raised. The orange box is the student the alert refers to.</p>
{card_html}

<h2>6. From detection to alert (example trace)</h2>
{('<figure><img src="%s"><figcaption>Figure 3. One alert end to end: raw frame, tracked observation per frame, '
  'the temporal rule (positive fraction over the last 3 s vs the 70%% threshold), the evidence clip window and the '
  'alert.</figcaption></figure>' % b64(trace_png)) if trace_png else '<p>(no trace available)</p>'}

<h2>7. Stream and robot health</h2>
<table><tr><th>Item</th><th>Value</th></tr>
<tr><td>Processing speed</td><td>{(np.mean(fps) if fps else 0):.1f} frames per second</td></tr>
<tr><td>Camera gaps &gt; 0.5 s</td><td>{len(gaps)} (longest {max(gaps) if gaps else 0:.1f} s)</td></tr>
<tr><td>Camera stream reconnects</td><td>{sum(r['kind'] == 'camera_reconnect' for r in health)}</td></tr>
<tr><td>Battery</td><td>{meta.get('battery_start', '')}% &rarr; {meta.get('battery_end', '')}%</td></tr>
<tr><td>People tracked / tracker identities</td><td>{e(str(info.get('participants', '?')))} people, {len(ids)} identities (an identity switch happens when the tracker briefly loses a person)</td></tr>
</table>

<h2>8. Limitations of this session</h2>
<ul>
<li>{e(gt_note)}</li>
<li>Without a seat map, alerts refer to tracker identities (id numbers), not seats; one student can appear under several ids.</li>
<li>One short staged session in one room; the behaviours were acted.</li>
</ul>
</body></html>"""
    report = out / "report.html"
    report.write_text(page, encoding="utf-8")
    print("report -> %s  (%d alert cards, images in %s)" % (report, len(cards), img_dir))

    edge = next((p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                             Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.exists()), None)
    if edge:
        pdf = out / "report.pdf"
        subprocess.call([str(edge), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                         "--print-to-pdf=%s" % pdf.resolve(), report.resolve().as_uri()],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        if pdf.exists():
            print("pdf    -> %s" % pdf)


if __name__ == "__main__":
    main()
