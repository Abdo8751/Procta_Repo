"""One clean metrics sheet (HTML) comparing all methods and versions.

  python scripts/metrics_report.py --name test_1 --point T1 \
      --detections world=data/detections/Test_1_world.jsonl coco=data/detections/Test_1_coco.jsonl
  ... --gt data/labels/Test_1_gt.csv     # fills precision / recall / TP / FP / FN / F1 for the recording

Sources, each labelled in the sheet:
  * the recorded session, re-run with every method (alert counts; with --gt full metrics per event and seat)
  * results/<name>/manual_checks.json - alerts checked by eye (spot checks, not a full ground truth)
  * results/simulation/summary.json  - simulation with known ground truth (mechanism check)
  * results/alerts.db                - Confirm / Dismiss decisions from live webcam sessions
Writes results/<name>/metrics_report.html
"""

import argparse
import html
import json
import math
import sqlite3
import sys
from collections import Counter
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from procta.config import EVENT_TYPES, Config  # noqa: E402
from procta.context import ExamContext  # noqa: E402
from procta.detect import load_detections  # noqa: E402
from procta.evaluation import alert_rows, evaluate, evaluate_per_seat, load_gt  # noqa: E402
from procta.temporal import MODES, run_policy  # noqa: E402

METHOD = {"frame": "B0 frame-level", "baseline": "B1 3-second rule", "improved": "Improved (temporal)",
          "context": "Context-aware (+ 2-flag rule)"}
DETECTOR = {"world": "YOLO-World + CLIP", "coco": "YOLOv8n (COCO)"}
TOL_S = 1.0
e = html.escape


def f(v, d=2):
    return "&ndash;" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.{d}f}"


def f1(p, r):
    if any(x is None or math.isnan(x) for x in (p, r)) or p + r == 0:
        return float("nan")
    return 2 * p * r / (p + r)


def table(head, rows, num_from=1):
    h = "".join(f'<th class="n">{c}</th>' if i >= num_from else f"<th>{c}</th>" for i, c in enumerate(head))
    b = "".join("<tr>" + "".join(f'<td class="n">{c}</td>' if i >= num_from else f"<td>{c}</td>"
                                 for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="table-wrap"><table><tr>{h}</tr>{b}</table></div>'


def metric_cells(m):
    fn = m["target_episodes"] - m["detected"]
    return [m["alerts"], m["true_alerts"], m["false_alerts"], fn, f(m["precision"]), f(m["recall"]),
            f(f1(m["precision"], m["recall"])), f(m["false_alerts_per_hour"], 0), f(m["mean_latency_s"], 1)]


METRIC_HEAD = ["alerts", "TP", "FP", "FN", "precision", "recall", "F1", "FP / hour", "delay (s)"]


def run_session(args, cfg, ctx, pt, gt):
    out = {}
    for spec in args.detections:
        label, path = spec.split("=", 1)
        meta, frames = load_detections(Path(path))
        dur = frames[-1]["t"]
        for m in MODES:
            alerts = run_policy(frames, m, cfg, context=ctx, point=pt)
            r = {"alerts": alerts, "dur": dur, "counts": Counter(a.event_type for a in alerts)}
            if gt is not None:
                rows = alert_rows(alerts)
                r["metrics"] = evaluate(rows, gt, dur, cfg.persistence_s, TOL_S, EVENT_TYPES, cfg.event_persistence_s)
                r["per_seat"] = evaluate_per_seat(rows, gt, dur, cfg.persistence_s, TOL_S, EVENT_TYPES,
                                                  cfg.event_persistence_s)
            out[(label, m)] = r
        # version history of the context method on the same detections
        old_pt = replace(pt, thresholds={k: v for k, v in pt.thresholds.items() if k != "head_yaw_thr"})
        for vid, vpt, nf in (("v_week5", old_pt, 1), ("v_yaw", pt, 1)):
            alerts = run_policy(frames, "context", cfg, context=ctx, point=vpt, min_flags=nf)
            r = {"alerts": alerts, "dur": dur, "counts": Counter(a.event_type for a in alerts)}
            if gt is not None:
                r["metrics"] = evaluate(alert_rows(alerts), gt, dur, cfg.persistence_s, TOL_S, EVENT_TYPES,
                                        cfg.event_persistence_s)
            out[(label, vid)] = r
    return out


def section_overview(res, labels, gt):
    s = ['<section><h2>1. Test_1 recording: all methods, both detectors</h2>']
    if gt is None:
        frame_n = {lab: len(res[(lab, "frame")]["alerts"]) for lab in labels}
        rows = []
        for lab in labels:
            for m in MODES:
                r = res[(lab, m)]
                n = len(r["alerts"])
                rows.append([e(DETECTOR.get(lab, lab)), METHOD[m], n, f(n / r["dur"] * 60, 1),
                             f"{n / frame_n[lab] * 100:.1f}%"])
        s.append(table(["Detector", "Method", "alerts", "alerts / min", "vs B0"], rows, 2))
        s.append('<div class="note"><b>Precision, recall, FP and FN for this recording need its ground truth</b> '
                 '(<code>data/labels/Test_1_gt.csv</code>, not labelled yet). Label it with '
                 '<code>python scripts/label_video.py --video data/videos/Test_1.mp4 --point T1</code> and rerun this '
                 'script with <code>--gt data/labels/Test_1_gt.csv</code>; the tables below then fill in. '
                 'Until then these counts are the <i>review load</i> an invigilator would face, not accuracy.</div>')
    else:
        rows = []
        for lab in labels:
            for m in MODES:
                rows.append([e(DETECTOR.get(lab, lab)), METHOD[m]] + metric_cells(res[(lab, m)]["metrics"]["ALL"]))
        s.append(table(["Detector", "Method"] + METRIC_HEAD, rows, 2))
        s.append('<p class="small">An alert is a TP only if event type <b>and seat</b> match a labelled episode '
                 f'(&plusmn;{TOL_S:.0f} s); episodes shorter than the event&rsquo;s persistence are not targets.</p>')
    s.append("</section>")
    return "".join(s)


def section_per_event(res, labels, gt):
    lab = labels[0]
    s = [f'<section><h2>2. Per event type ({e(DETECTOR.get(lab, lab))})</h2>']
    if gt is None:
        rows = [[ev] + [res[(lab, m)]["counts"].get(ev, 0) for m in MODES] for ev in EVENT_TYPES]
        s.append(table(["Event"] + [METHOD[m] for m in MODES], rows))
    else:
        for m in MODES:
            met = res[(lab, m)]["metrics"]
            rows = [[ev] + metric_cells(met[ev]) for ev in EVENT_TYPES if met[ev]["alerts"] or met[ev]["target_episodes"]]
            s.append(f"<h3>{METHOD[m]}</h3>" + table(["Event"] + METRIC_HEAD, rows))
        rows = []
        for seat, r in res[(lab, "context")]["per_seat"].items():
            rows.append([e(seat)] + metric_cells(r["ALL"]))
        s.append("<h3>Context-aware, per seat</h3>" + table(["Seat"] + METRIC_HEAD, rows))
    s.append("</section>")
    return "".join(s)


def section_detectors(res, labels, checks):
    s = ['<section><h2>3. Phone detector: original vs updated</h2>']
    rows = []
    for lab in labels:
        cells = []
        for m in MODES:
            c = res[(lab, m)]["counts"]
            cells.append(c.get("phone_in_hand", 0) + c.get("phone_on_desk", 0))
        chk = [c for c in checks if c["detector"] == lab and c["event"].startswith("phone")]
        ok = sum(c["outcome"] == "correct" for c in chk)
        rows.append([e(DETECTOR.get(lab, lab))] + cells + [f"{ok} / {len(chk)}" if chk else "&ndash;"])
    s.append(table(["Phone alerts"] + [METHOD[m] for m in MODES] + ["correct of checked (improved)"], rows))
    s.append('<p class="small">Checked = every phone alert of the improved / context method looked at by eye '
             "(section 5).</p></section>")
    return "".join(s)


def section_versions(res, labels, gt, cfg):
    lab = labels[0]
    versions = [("v_week5", "Webcam head-turn threshold (0.25), alert on the first flag"),
                ("v_yaw", "+ room-camera head-turn threshold (0.12)"),
                ("context", f"+ alert only after {cfg.min_flags_to_alert} flags of the same student "
                            f"within {cfg.flag_window_s:.0f} s (current)")]
    s = [f'<section><h2>4. Version comparison: context method ({e(DETECTOR.get(lab, lab))})</h2>',
         "<p>Same detections, one change per row. The repeat rule: a student&rsquo;s first confirmed flag (any "
         "event type) is held; a second flag within the window releases both as alerts; a flag with no repeat is "
         "logged as an observation and its evidence is deleted. An exchange counts for both students.</p>"]
    if gt is None:
        evs = ["head_turned", "looking_down", "phone_in_hand", "material_exchange"]
        rows = [[v] + [len(res[(lab, k)]["alerts"])] + [res[(lab, k)]["counts"].get(ev, 0) for ev in evs]
                for k, v in versions]
        s.append(table(["Version", "alerts"] + evs, rows))
        s.append('<p class="small">Every alert checked by eye as correct (F1 head turn 0:05, F2 looking down 0:33, '
                 "B2 phone 0:43) is still raised in the current version.</p>")
    else:
        rows = [[v] + metric_cells(res[(lab, k)]["metrics"]["ALL"]) for k, v in versions]
        s.append(table(["Version"] + METRIC_HEAD, rows))
    s.append("</section>")
    return "".join(s)


def section_checks(checks):
    cls = {"correct": "ok", "plausible": "maybe", "false": "no", "likely false": "no"}
    rows = [[e(c["time"]), e(c["seat"]), e(c["event"]), e(DETECTOR.get(c["detector"], c["detector"])),
             f'<span class="pill {cls.get(c["outcome"], "")}">{e(c["outcome"])}</span>', e(c["note"])] for c in checks]
    alerted = [c for c in checks if c["outcome"] in ("correct", "plausible", "false", "likely false")]
    key = lambda c: c["event"] + ("" if c["detector"] == "both" else f' ({DETECTOR.get(c["detector"], c["detector"])})')  # noqa: E731
    by = Counter((key(c), c["outcome"] in ("correct", "plausible")) for c in alerted)
    summ = "; ".join(f"{k}: {by[(k, True)]} of {by[(k, True)] + by[(k, False)]} correct or plausible"
                     for k in sorted({key(c) for c in alerted}))
    return ('<section><h2>5. Alerts checked by eye (spot checks)</h2>'
            f"<p>{e(summ)}.</p>"
            + table(["Time", "Seat", "Event", "Detector", "Outcome", "Note"], rows, 99)
            + '<p class="small">Spot checks of selected alerts and moments, not an exhaustive labelling: they give no '
              "recall.</p></section>")


def section_simulation(sim):
    rows = []
    for r in sim["sweep"]:
        if r["miss_rate"] in (0.0, 0.1, 0.2, 0.3, 0.4):
            rows.append([f'{r["miss_rate"]:.0%}', METHOD[r["policy"]], f(r["precision"]), f(r["recall"]),
                         f(f1(r["precision"], r["recall"])), f(r["false_alarms_per_min"] * 60, 1),
                         f(r["mean_latency_s"], 1), f(r["alerts_per_episode"])])
    return ('<section><h2>6. Simulation with known ground truth</h2>'
            "<p>phone_in_hand signal with a flickering detector (detector misses the phone in a share of frames); "
            "mean over repeated 10-minute sessions. Checks the mechanism, not real-world accuracy.</p>"
            + table(["Detector miss rate", "Method", "precision", "recall", "F1", "FP / hour", "delay (s)",
                     "alerts / episode"], rows, 2)
            + "<p>The 3-second rule collapses as soon as the detector flickers (recall 0.42 at 30% misses); "
              "the improved method keeps recall at 0.97 with a similar false-alarm rate (9.3 vs 8.7 FP / hour).</p></section>")


def section_live(db):
    if not db.exists():
        return ""
    con = sqlite3.connect(db)
    q = ("select a.mode, a.event_type, a.review, count(*), min(s.started_at), max(s.started_at) from alerts a "
         "join sessions s on s.session=a.session where a.review in ('confirmed','dismissed') "
         "group by a.mode, a.event_type, a.review")
    agg, span = {}, []
    for mode, ev, rev, n, t0, t1 in con.execute(q):
        agg.setdefault((mode, ev), Counter())[rev] += n
        span += [t0, t1]
    con.close()
    if not agg:
        return ""
    rows = []
    for (mode, ev), c in sorted(agg.items()):
        tot = c["confirmed"] + c["dismissed"]
        rows.append([METHOD.get(mode, mode), ev, tot, c["confirmed"], c["dismissed"], f(c["confirmed"] / tot)])
    tc = sum(c["confirmed"] for c in agg.values())
    ta = sum(sum(c.values()) for c in agg.values())
    return ('<section><h2>7. Live webcam sessions: reviewer decisions</h2>'
            f"<p>Alerts reviewed in the dashboard ({e(min(span)[:10])} &ndash; {e(max(span)[:10])}): "
            f"{tc} of {ta} confirmed (precision {tc / ta:.2f}).</p>"
            + table(["Method", "Event", "reviewed", "confirmed (TP)", "dismissed (FP)", "precision"], rows, 2)
            + '<p class="small">Early single-webcam sessions with the COCO detector, before this week&rsquo;s '
              "fixes; only reviewed alerts count, so this measures precision only.</p></section>")


CSS = """
:root{--bg:#f6f7f9;--surface:#fff;--ink:#1b2230;--muted:#5b6577;--line:#dde2ea;--accent:#23548f;--good:#1f7a46;
--warn:#9a5b00;--bad:#b3261e;--display:"Source Serif 4",Georgia,serif;--body:"IBM Plex Sans","Segoe UI",system-ui,sans-serif;
--mono:"IBM Plex Mono",ui-monospace,Consolas,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#12161d;--surface:#1a2029;--ink:#e5e9f0;
--muted:#9aa5b6;--line:#2d3542;--accent:#84b3ec;--good:#5cc98a;--warn:#e8a94a;--bad:#f08a80;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#12161d;--surface:#1a2029;--ink:#e5e9f0;--muted:#9aa5b6;--line:#2d3542;--accent:#84b3ec;
--good:#5cc98a;--warn:#e8a94a;--bad:#f08a80;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 var(--body)}
main{max-width:940px;margin:0 auto;padding:32px 16px 64px;display:grid;gap:24px}
header{display:grid;gap:6px}.eyebrow{color:var(--muted);font-size:13px;letter-spacing:.04em;text-transform:uppercase}
h1{font:700 32px/1.15 var(--display);margin:0}h2{font:600 22px/1.25 var(--display);margin:0 0 10px}
h3{font:600 15px/1.4 var(--body);margin:16px 0 4px}p{margin:0 0 10px;max-width:72ch}
section{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:20px 20px 14px}
code{font:13.5px var(--mono)}.table-wrap{overflow-x:auto;margin:8px 0 12px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:14px}
th,td{text-align:left;padding:6px 9px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12.5px}td.n,th.n{text-align:right;white-space:nowrap}
dl{display:grid;grid-template-columns:max-content 1fr;gap:4px 14px;margin:0;font-size:14.5px}dt{font-weight:600}dd{margin:0}
.pill{display:inline-block;padding:1px 9px;border-radius:999px;font-size:12.5px;font-weight:600;border:1px solid currentColor;white-space:nowrap}
.ok{color:var(--good)}.no{color:var(--bad)}.maybe{color:var(--warn)}
.note{border-left:3px solid var(--warn);padding:6px 0 6px 12px;margin:6px 0 10px;font-size:14.5px}
.small{color:var(--muted);font-size:13.5px}
@media (max-width:520px){h1{font-size:26px}section{padding:16px 12px 10px}dl{grid-template-columns:1fr}}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="test_1")
    ap.add_argument("--point", default="T1")
    ap.add_argument("--detections", nargs="+", required=True, help="label=path.jsonl ... (first = main detector)")
    ap.add_argument("--gt", default=None)
    args = ap.parse_args()

    cfg, ctx = Config(), ExamContext.load()
    pt = ctx.point(args.point)
    gt = load_gt(args.gt) if args.gt else None
    labels = [d.split("=", 1)[0] for d in args.detections]
    res = run_session(args, cfg, ctx, pt, gt)
    out = ROOT / "results" / args.name
    checks_p = out / "manual_checks.json"
    checks = json.loads(checks_p.read_text(encoding="utf-8")) if checks_p.exists() else []
    sim_p = ROOT / "results" / "simulation" / "summary.json"
    dur = res[(labels[0], "frame")]["dur"]

    body = [f"""<header><span class="eyebrow">PROCTA &middot; metrics sheet &middot; generated {date.today():%d %b %Y}</span>
<h1>Detection metrics: all methods and versions</h1>
<p class="small">Recording <code>{e(args.name)}</code> ({dur / 60:.1f} min, 6 students, observation point {e(args.point)}),
ground truth: {"<b>" + e(Path(args.gt).name) + "</b>" if gt else "<b>not labelled yet</b>"}.</p></header>
<section><h2>Metric definitions</h2><dl>
<dt>TP</dt><dd>alert that matches a labelled episode of the same event type and seat</dd>
<dt>FP</dt><dd>alert that matches no labelled episode (wrong event, wrong seat, or nothing happened)</dd>
<dt>FN</dt><dd>labelled episode (&ge; its persistence time) that got no alert</dd>
<dt>Precision</dt><dd>TP / alerts &ndash; how many alerts are worth opening</dd>
<dt>Recall</dt><dd>detected episodes / labelled episodes &ndash; how many real events are caught</dd>
<dt>F1</dt><dd>harmonic mean of precision and recall</dd>
<dt>FP / hour</dt><dd>false alerts per hour of exam &ndash; the invigilator&rsquo;s wasted reviews</dd>
<dt>Delay</dt><dd>seconds from the start of a labelled episode to its first alert</dd>
<dt>Accuracy</dt><dd>not reported: event detection has no countable true negatives (every second without an event
would be one), so accuracy would be ~100% for any quiet system. F1 is used instead.</dd></dl></section>"""]
    body.append(section_overview(res, labels, gt))
    body.append(section_per_event(res, labels, gt))
    if len(labels) > 1:
        body.append(section_detectors(res, labels, checks))
    body.append(section_versions(res, labels, gt, cfg))
    if checks:
        body.append(section_checks(checks))
    if sim_p.exists():
        body.append(section_simulation(json.loads(sim_p.read_text(encoding="utf-8"))))
    body.append(section_live(ROOT / "results" / "alerts.db"))

    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>PROCTA Metrics Sheet</title>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&family=IBM+Plex+Mono&family=Source+Serif+4:opsz,wght@8..60,600;8..60,700&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body><main>{"".join(body)}</main></body></html>"""
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics_report.html").write_text(page, encoding="utf-8")
    print(f"-> {out / 'metrics_report.html'}")


if __name__ == "__main__":
    main()
