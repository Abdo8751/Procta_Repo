"""
Threshold sweep + plots from the logged observations (no YOLO; only on TEST sessions).

  python tools/sweep.py sessions/T1_* sessions/T2_* sessions/T3_* sessions/T4_* sessions/T5_*
  python tools/sweep.py sessions/T* --trace-session sessions/T1_... --trace-alert 3

The verifier is re-run on observations.csv with the confirmation window (window_s) in 1..5 s and the
minimum positive fraction (min_fraction) in 0.5..0.9 - on COPIES of the settings; config.py stays frozen
at the pre-registered values (3 s, 0.7), which are marked in every plot. B0 (single frame) is the baseline.
The window and fraction drive the E1 (phone) confirmation and when alerts close; the E3 head rule uses its
own episode thresholds (unchanged).

plots/
  pr_vs_threshold.png        precision vs recall, one curve per window, points = min_fraction; B0 marked
  false_per_hour_vs_window.png  false alerts per exam hour vs window length, one line per min_fraction
  delay_b0_vs_b3.png         detection-delay distribution, B0 vs B3 (frozen)
  trace_<session>_<alert>.png  raw frame -> tracked observation -> temporal rule -> clip -> alert
  sweep.csv                  every setting: events, detected, recall, alerts, precision, false/h, delays

Head-turn threshold sweep (E3), also from observations.csv only (head_ratio is logged raw):

  python tools/sweep.py sessions/T* --head-ratio 0.15 0.40 0.01

re-runs B1/B2/B3 with DetectionSettings.head_turn_ratio in [lo, hi] (copies; config.py stays at 0.28) and writes
  head_ratio_sweep.csv          per ratio and config: E3 and ALL recall, alerts, precision, unique precision, false/h
  head_ratio_recall_vs_false.png  E3 recall vs E3 false alerts per hour, one curve per config, 0.28 marked
"Best" = highest E3 F1 of recall and unique precision (ties: the value closest to 0.28). Tuning and testing on the
same sessions makes this optimistic: use it as an indication, or sweep on pilot sessions and test on the others.
"""
import argparse
import csv
import glob
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import evaluate  # noqa: E402
from procta_yanshee.config import DetectionSettings, VerifierSettings  # noqa: E402
from replay import load_frames, run_from_obs  # noqa: E402

WINDOWS = [1.0, 2.0, 3.0, 4.0, 5.0]
FRACTIONS = [0.5, 0.6, 0.7, 0.8, 0.9]
FROZEN = (VerifierSettings().window_s, VerifierSettings().min_fraction)


def settings_grid():
    base = VerifierSettings(config="B3")
    grid = {("B3", w, f): replace(base, window_s=w, min_fraction=f) for w in WINDOWS for f in FRACTIONS}
    grid[("B0", None, None)] = VerifierSettings(config="B0")
    return grid


def run(dirs):
    grid = settings_grid()
    names = {k: "%s_%s_%s" % k for k in grid}
    stats = {k: dict(events=0, detected=0, alerts=0, false=0, delays=[]) for k in grid}
    hours = 0.0
    per_session = {}
    for d in dirs:
        hours += evaluate.duration_h(d)
        vers, _ = run_from_obs(d, {names[k]: vs for k, vs in grid.items()})
        per_session[d] = vers
        for k in grid:
            rows = [a.row() for a in vers[names[k]].alerts]
            real, alerts = evaluate.match_session(d, k[0], alerts=rows)
            s = stats[k]
            s["events"] += len(real)
            s["detected"] += sum(g["hit"] is not None for g in real)
            s["delays"] += [g["delay"] for g in real if g["hit"] is not None]
            s["alerts"] += sum(a["event"] in evaluate.EVENTS for a in alerts)
            s["false"] += sum(a["status"] == "false" for a in alerts)
    rows = []
    for k, s in stats.items():
        rows.append(dict(config=k[0], window_s=k[1], min_fraction=k[2], events=s["events"], detected=s["detected"],
                         recall=s["detected"] / s["events"] if s["events"] else float("nan"), alerts=s["alerts"],
                         precision=(s["alerts"] - s["false"]) / s["alerts"] if s["alerts"] else float("nan"),
                         false_per_h=s["false"] / hours if hours else float("nan"),
                         delay_med_s=float(np.median(s["delays"])) if s["delays"] else float("nan"),
                         delays=s["delays"]))
    return rows, hours, per_session, names


HEAD_CONFIGS = ["B1", "B2", "B3"]


def head_ratio_sweep(dirs, ratios, configs=HEAD_CONFIGS):
    """E3 head-turn threshold sweep: re-run the verifier from observations.csv once per ratio.
    -> rows: ratio, config, event (E3_head / ALL), events, detected, recall, alerts, precision,
       unique_precision, false_per_h, f1 (recall x unique precision)."""
    hours = sum(evaluate.duration_h(d) for d in dirs)
    rows = []
    for r in ratios:
        ds = replace(DetectionSettings(), head_turn_ratio=float(r))
        stats = {(c, ev): dict(events=0, detected=0, alerts=0, false=0) for c in configs for ev in ("E3_head", "ALL")}
        for d in dirs:
            vers, _ = run_from_obs(d, {c: VerifierSettings(config=c) for c in configs}, detection=ds)
            for c in configs:
                real, alerts = evaluate.match_session(d, c, alerts=[a.row() for a in vers[c].alerts])
                for ev in ("E3_head", "ALL"):
                    s = stats[(c, ev)]
                    keep = (lambda e: e in evaluate.EVENTS) if ev == "ALL" else (lambda e: e == ev)
                    s["events"] += sum(keep(g["event"]) for g in real)
                    s["detected"] += sum(keep(g["event"]) and g["hit"] is not None for g in real)
                    s["alerts"] += sum(keep(a["event"]) for a in alerts)
                    s["false"] += sum(keep(a["event"]) and a["status"] == "false" for a in alerts)
        for (c, ev), s in stats.items():
            rec = s["detected"] / s["events"] if s["events"] else float("nan")
            up = s["detected"] / s["alerts"] if s["alerts"] else float("nan")
            rows.append(dict(ratio=round(float(r), 4), config=c, event=ev, events=s["events"], detected=s["detected"],
                             recall=rec, alerts=s["alerts"],
                             precision=(s["alerts"] - s["false"]) / s["alerts"] if s["alerts"] else float("nan"),
                             unique_precision=up, false_per_h=s["false"] / hours if hours else float("nan"),
                             f1=2 * rec * up / (rec + up) if s["alerts"] and rec + up > 0 else 0.0))
    return rows, hours


def best_ratio(rows, config="B3", event="E3_head", current=None):
    current = DetectionSettings().head_turn_ratio if current is None else current
    pts = [r for r in rows if r["config"] == config and r["event"] == event]
    return max(pts, key=lambda r: (round(r["f1"], 9), -abs(r["ratio"] - current)))


def head_ratio_plot(rows, out, current=None):
    current = DetectionSettings().head_turn_ratio if current is None else current
    out.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7, 5))
    for c in HEAD_CONFIGS:
        pts = sorted([r for r in rows if r["config"] == c and r["event"] == "E3_head"], key=lambda r: r["ratio"])
        if not pts:
            continue
        line, = ax.plot([r["false_per_h"] for r in pts], [r["recall"] for r in pts], "o-", ms=3, label=c)
        for r in pts:
            if abs(r["ratio"] * 100 - round(r["ratio"] * 100)) < 1e-6 and round(r["ratio"] * 100) % 5 == 0:
                ax.annotate("%.2f" % r["ratio"], (r["false_per_h"], r["recall"]), fontsize=7,
                            textcoords="offset points", xytext=(4, 3), color=line.get_color())
        cur = min(pts, key=lambda r: abs(r["ratio"] - current))
        ax.plot(cur["false_per_h"], cur["recall"], "k*", ms=14, label="%s at %.2f (current)" % (c, cur["ratio"])
                if c == "B3" else None)
        best = best_ratio(rows, c)
        ax.plot(best["false_per_h"], best["recall"], "s", mfc="none", mec=line.get_color(), ms=11,
                label="%s best F1 at %.2f" % (c, best["ratio"]))
    ax.set(xlabel="E3 false alerts per hour", ylabel="E3 event recall", ylim=(-0.02, 1.02),
           title="Head-turn threshold sweep (labels = head_turn_ratio)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    p = out / "head_ratio_recall_vs_false.png"
    fig.savefig(p, dpi=130)
    plt.close(fig)
    return p


def plots(rows, out):
    out.mkdir(parents=True, exist_ok=True)
    b3 = [r for r in rows if r["config"] == "B3"]
    b0 = next(r for r in rows if r["config"] == "B0")
    frozen = next(r for r in b3 if (r["window_s"], r["min_fraction"]) == FROZEN)

    fig, ax = plt.subplots(figsize=(6.5, 5))
    for w in WINDOWS:
        pts = sorted([r for r in b3 if r["window_s"] == w], key=lambda r: r["min_fraction"])
        ax.plot([r["recall"] for r in pts], [r["precision"] for r in pts], "o-", label="window %.0f s" % w)
    ax.plot(frozen["recall"], frozen["precision"], "k*", ms=16, label="frozen (3 s, 0.7)")
    ax.plot(b0["recall"], b0["precision"], "rX", ms=12, label="B0 single frame")
    ax.set(xlabel="event recall", ylabel="event precision", title="Precision vs recall over thresholds",
           xlim=(-0.02, 1.02), ylim=(-0.02, 1.02))
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(out / "pr_vs_threshold.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    for f in FRACTIONS:
        pts = sorted([r for r in b3 if r["min_fraction"] == f], key=lambda r: r["window_s"])
        ax.plot([r["window_s"] for r in pts], [r["false_per_h"] for r in pts], "o-", label="min fraction %.1f" % f)
    ax.plot(FROZEN[0], frozen["false_per_h"], "k*", ms=16, label="frozen (3 s, 0.7)")
    ax.axhline(b0["false_per_h"], color="r", ls="--", label="B0 single frame (%.0f/h)" % b0["false_per_h"])
    ax.set(xlabel="confirmation window (s)", ylabel="false alerts per exam hour",
           title="False alerts per hour vs confirmation window")
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(out / "false_per_hour_vs_window.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    data = [b0["delays"], frozen["delays"]]
    ax.boxplot(data, tick_labels=["B0 single frame", "B3 (3 s, 0.7)"], showfliers=True)
    for i, dl in enumerate(data, 1):
        ax.plot(np.full(len(dl), i) + np.random.default_rng(i).uniform(-0.08, 0.08, len(dl)), dl, "o", alpha=0.5)
    ax.set(ylabel="detection delay (s) = alert - event start", title="Detection-delay distribution")
    fig.tight_layout(); fig.savefig(out / "delay_b0_vs_b3.png", dpi=130); plt.close(fig)


def trace(session_dir, alert_id, vers, names, out, blur=False, name=None, filename=None):
    """One alert end to end: raw frame -> tracked observation -> temporal rule -> clip -> alert.
    name: which verifier in vers (default: B3 at the frozen setting). If the verifier recorded its decisions
    (run_from_obs(..., record=True)), panels 2-3 show exactly what the rules saw: for a head alert the deviation
    from the student's own "straight" (RULE 4) and the length of the current look (RULE 7)."""
    import cv2
    d = Path(session_dir)
    v = vers[name or names[("B3",) + FROZEN]]
    a = next((x for x in v.alerts if x.alert_id == alert_id), None)
    if a is None:
        print("trace: alert %d not found in %s of %s (alerts: %s)" % (alert_id, v.config, d.name,
                                                                     [x.alert_id for x in v.alerts]))
        return None
    head = a.event == "E3_head"
    frames = load_frames(d)
    ts = np.array([f[0] for f in frames])
    obs = evaluate.read_csv(d / "observations.csv")
    lo, hi = a.open_t - 15, (a.close_t or a.last_t) + 8
    if getattr(v, "decisions", None):
        rows = [r for r in v.decisions if r[0] == a.key and r[1] == a.event and lo <= r[2] <= hi]
        t_rel = np.array([r[2] for r in rows]) - a.open_t
        clocks = np.array([r[3] for r in rows])
        pos = np.array([int(r[4]) for r in rows])
        val = np.array([np.nan if r[5] is None else r[5] for r in rows], dtype=float)
    else:   # older verifier without a decision log: approximate from the observations
        mine = [o for o in obs if (int(o["view"]), int(o["track_id"])) == a.key]
        t_ob = np.array([float(o["t"]) for o in mine])
        sel = (t_ob >= lo) & (t_ob <= hi)
        t_rel = t_ob[sel] - a.open_t
        clocks = t_ob[sel]
        val = np.array([float(o["head_ratio"] or "nan") for o in mine])[sel]
        pos = np.array([int(o["phone_near"]) for o in mine])[sel] if not head else \
            (np.abs(np.nan_to_num(val)) > v.ds.head_turn_ratio).astype(int)
    if head:   # RULE 7: length of the current look (resets on every negative frame)
        run, start = np.zeros(len(pos)), None
        for i, p in enumerate(pos):
            start = (start if start is not None else clocks[i]) if p else None
            run[i] = clocks[i] - start if p else 0.0
    else:      # RULE 6: share of positive frames over the last window
        frac = np.array([pos[(t_rel > x - FROZEN[0]) & (t_rel <= x)].mean()
                         if ((t_rel > x - FROZEN[0]) & (t_rel <= x)).any() else 0 for x in t_rel])

    fi = int(np.argmin(np.abs(ts - a.open_t)))
    cap = cv2.VideoCapture(str(d / "video.mp4"))
    cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
    ok, img = cap.read()
    cap.release()
    fig = plt.figure(figsize=(11, 6.5))
    ax0 = fig.add_subplot(1, 2, 1)
    if ok and blur:   # faces: blur the top part of every person box in this frame
        for o in obs:
            if int(o["frame_idx"]) == fi:
                x1, y1, x2, y2 = [int(float(o[k])) for k in ("x1", "y1", "x2", "y2")]
                hy = y1 + int(0.45 * (y2 - y1))
                x1, y1 = max(0, x1), max(0, y1)
                if x2 - x1 > 4 and hy - y1 > 4:
                    k = max(15, ((x2 - x1) // 3) | 1)
                    img[y1:hy, x1:x2] = cv2.GaussianBlur(img[y1:hy, x1:x2], (k, k), 0)
    if ok:
        b = next((o for o in obs if int(o["frame_idx"]) == fi and (int(o["view"]), int(o["track_id"])) == a.key),
                 None)
        if b:
            cv2.rectangle(img, (int(float(b["x1"])), int(float(b["y1"]))), (int(float(b["x2"])), int(float(b["y2"]))),
                          (40, 170, 255), 3)
        ax0.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    ax0.set_title("1 raw frame at the alert (frame %d), tracked student view%d id%d" % (fi, a.key[0], a.key[1]),
                  fontsize=9)
    ax0.axis("off")
    ax1 = fig.add_subplot(3, 2, 2)
    if head:
        ax1.plot(t_rel, val, lw=1, color="0.35")
        ax1.axhline(v.ds.right_thr(), color="k", ls="--", lw=1)
        ax1.axhline(-v.ds.left_thr(), color="k", ls="--", lw=1, label="threshold +/-%.2f" % v.ds.right_thr())
        ax1.fill_between(t_rel, -1, 1, where=pos.astype(bool), step="post", color="orange", alpha=0.3,
                         label="head turned (positive)")
        lim = max(0.6, float(np.nanmax(np.abs(val))) + 0.05) if np.isfinite(val).any() else 1.0
        ax1.set(ylabel="deviation", ylim=(-lim, lim),
                title="2 tracked observation: head deviation from own straight")
        ax1.legend(fontsize=7, loc="upper left")
    else:
        ax1.step(t_rel, pos, where="post")
        ax1.set(ylabel="positive", title="2 tracked observation: phone near wrist per frame", ylim=(-0.1, 1.1))
    ax2 = fig.add_subplot(3, 2, 4, sharex=ax1)
    if head:
        ax2.plot(t_rel, run)
        ax2.axhline(v.vs.head_episode_min_s, color="0.5", ls=":", lw=1,
                    label="%.0f s = one look" % v.vs.head_episode_min_s)
        ax2.axhline(v.vs.head_long_s, color="k", ls="--", lw=1, label="%.0f s = alert" % v.vs.head_long_s)
        ax2.set(ylabel="seconds", ylim=(0, max(v.vs.head_long_s + 1, float(run.max()) + 0.5 if len(run) else 0)),
                title="3 temporal rule: length of the current look (or %d looks in %.0f s)"
                      % (v.vs.head_count, v.vs.head_count_window_s))
    else:
        ax2.plot(t_rel, frac)
        ax2.axhline(FROZEN[1], color="k", ls="--", lw=1, label="min fraction %.1f" % FROZEN[1])
        ax2.set(ylabel="fraction", ylim=(0, 1.05),
                title="3 temporal rule: positive fraction over the last %.0f s" % FROZEN[0])
    ax2.legend(fontsize=8)
    ax3 = fig.add_subplot(3, 2, 6, sharex=ax1)
    ax3.axvspan(-3, 3, color="orange", alpha=0.3, label="4 evidence clip (-3..+3 s)")
    ax3.axvline(0, color="r", lw=2, label="5 alert opens")
    if a.close_t:
        ax3.axvline(a.close_t - a.open_t, color="gray", ls=":", label="alert closes")
    ax3.set(xlabel="seconds relative to the alert", yticks=[], title="4 clip -> 5 alert: %s" % a.reason)
    ax3.legend(fontsize=8, loc="upper left")
    fig.suptitle("Example trace - %s %s alert %d (%s)" % (d.name, v.config, a.alert_id, a.event))
    fig.tight_layout()
    p = out / (filename or "trace_%s_%d.png" % (d.name, a.alert_id))
    fig.savefig(p, dpi=120)
    plt.close(fig)
    return p


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("sessions", nargs="+")
    ap.add_argument("--out", default="plots")
    ap.add_argument("--trace-session", default=None, help="session for the example trace (default: first)")
    ap.add_argument("--trace-alert", type=int, default=None, help="B3 alert id (default: the first alert)")
    ap.add_argument("--allow-pilot", action="store_true", help="also sweep pilot sessions (not for the thesis)")
    ap.add_argument("--head-ratio", nargs=3, type=float, metavar=("LO", "HI", "STEP"), default=None,
                    help="sweep the E3 head_turn_ratio instead of the window/fraction grid")
    a = ap.parse_args()
    dirs = [d for s in a.sessions for d in glob.glob(s) if Path(d, "observations.csv").exists()]
    pilots = [d for d in dirs if evaluate.read_meta(d).get("split") == "pilot"]
    if pilots and not a.allow_pilot:
        print("left out %d pilot session(s): %s" % (len(pilots), ", ".join(Path(d).name for d in pilots)))
        dirs = [d for d in dirs if d not in pilots]
    if not dirs:
        raise SystemExit("no sessions with observations.csv")
    out = Path(a.out)
    if a.head_ratio:
        lo, hi, step = a.head_ratio
        ratios = np.round(np.arange(lo, hi + step / 2, step), 4)
        rows, hours = head_ratio_sweep(dirs, ratios)
        out.mkdir(parents=True, exist_ok=True)
        cols = ["ratio", "config", "event", "events", "detected", "recall", "alerts", "precision",
                "unique_precision", "false_per_h", "f1"]
        with open(out / "head_ratio_sweep.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows([{k: ("%.4f" % r[k] if isinstance(r[k], float) else r[k]) for k in cols} for r in rows])
        p = head_ratio_plot(rows, out)
        cur = DetectionSettings().head_turn_ratio
        for c in HEAD_CONFIGS:
            b = best_ratio(rows, c)
            now = min((r for r in rows if r["config"] == c and r["event"] == "E3_head"),
                      key=lambda r: abs(r["ratio"] - cur))
            print("%s E3: best F1 %.2f at ratio %.2f (recall %.2f, false/h %.1f) | at %.2f: F1 %.2f recall %.2f "
                  "false/h %.1f" % (c, b["f1"], b["ratio"], b["recall"], b["false_per_h"], cur, now["f1"],
                                    now["recall"], now["false_per_h"]))
        print("%d session(s), %.1f min -> %s, %s" % (len(dirs), hours * 60, out / "head_ratio_sweep.csv", p))
        return
    rows, hours, per_session, names = run(dirs)
    plots(rows, out)
    with open(out / "sweep.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["config", "window_s", "min_fraction", "events", "detected", "recall",
                                          "alerts", "precision", "false_per_h", "delay_med_s", "delays"])
        w.writeheader()
        for r in rows:
            w.writerow({**r, "delays": " ".join("%.2f" % x for x in r["delays"])})
    td = a.trace_session or dirs[0]
    td = next((d for d in dirs if Path(d).resolve() == Path(td).resolve()), dirs[0])
    vers = per_session[td]
    aid = a.trace_alert or next((x.alert_id for x in vers[names[("B3",) + FROZEN]].alerts), None)
    tp = trace(td, aid, vers, names, out) if aid is not None else None
    frozen = next(r for r in rows if (r["config"], r["window_s"], r["min_fraction"]) == ("B3",) + FROZEN)
    b0 = next(r for r in rows if r["config"] == "B0")
    print("%d session(s), %.1f min. Frozen B3 (3 s, 0.7): recall %.2f precision %.2f false/h %.1f | "
          "B0: recall %.2f precision %.2f false/h %.1f" % (
              len(dirs), hours * 60, frozen["recall"], frozen["precision"], frozen["false_per_h"],
              b0["recall"], b0["precision"], b0["false_per_h"]))
    print("plots -> %s%s" % (out, "" if tp is None else "  (trace: %s)" % tp.name))


if __name__ == "__main__":
    main()
