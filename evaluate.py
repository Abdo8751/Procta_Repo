"""
Score alerts against the ground truth typed during the session.

  python evaluate.py sessions/trial1_20261210-101500                 # one session
  python evaluate.py sessions/trial1_* sessions/trial2_*             # several sessions together

Matching (event level, the unit an invigilator works with):
  an alert matches a ground-truth event if it is the same event type, the same seat (when both have
  a seat), and it opens between (start - 2 s) and (end + 2 s).
  - first matching alert            -> true positive (detection delay = alert open - event start)
  - more alerts on the same event   -> duplicates
  - alert matching nothing          -> false alert (tagged 'look-alike' if it overlaps a look-alike)
Metrics per configuration and event type:
  events, detected, recall, alerts, precision (alerts that point at a real event / all alerts),
  false alerts per hour, look-alike false alerts, duplicates per detected event,
  delay median / p90 (s), alerts per hour (= how many things the invigilator must review).
Ground-truth-only events (E2_exchange, key 'e'): there is no E2 detector on Yanshee yet, so these
are only counted. Their row shows the number of events and '-' everywhere else; they are not part
of 'ALL', so the E1/E3 numbers are the same with or without them.
Writes results.csv and results.md next to the first session (or to --out).
"""
import argparse
import csv
import glob
from pathlib import Path

import numpy as np

TOL = 2.0
EVENTS = ["E1_phone", "E3_head"]
GT_ONLY = ["E2_exchange"]   # logged by the operator, no detector yet -> counted, not scored
METRICS = ["events", "detected", "recall", "alerts", "precision", "false_per_h", "lookalike_false",
           "dup_per_event", "delay_med_s", "delay_p90_s", "alerts_per_h"]


def read_csv(path):
    if not Path(path).exists():
        return []
    with open(path) as f:
        return list(csv.DictReader(f))


def duration_h(session_dir):
    rows = read_csv(Path(session_dir) / "frames.csv")
    if len(rows) < 2:
        return 0.0
    return (float(rows[-1]["t"]) - float(rows[0]["t"])) / 3600.0


def seat_ok(a, g):
    return not a.get("seat") or not g.get("seat") or a["seat"] == g["seat"]


def score_session(session_dir, config):
    gt = read_csv(Path(session_dir) / "gt.csv")
    alerts = read_csv(Path(session_dir) / ("alerts_%s.csv" % config))
    real = [g for g in gt if g["event"] in EVENTS]
    looks = [g for g in gt if g["event"] == "lookalike"]
    for g in gt:
        g["start_t"], g["end_t"] = float(g["start_t"]), float(g["end_t"])
    alerts.sort(key=lambda a: float(a["open_t"]))

    res = {ev: dict(events=0, detected=0, alerts=0, pointing=0, false=0, lookalike_false=0, dup=0, delays=[])
           for ev in EVENTS}
    matched = {}
    for g in real:
        res[g["event"]]["events"] += 1
    for a in alerts:
        ev = a["event"]
        if ev not in res:
            continue
        t = float(a["open_t"])
        r = res[ev]
        r["alerts"] += 1
        hit = None
        for gi, g in enumerate(real):
            if g["event"] == ev and seat_ok(a, g) and g["start_t"] - TOL <= t <= g["end_t"] + TOL:
                hit = gi
                if gi not in matched:
                    break
        if hit is None:
            r["false"] += 1
            if any(seat_ok(a, g) and g["start_t"] - TOL <= t <= g["end_t"] + TOL for g in looks):
                r["lookalike_false"] += 1
            continue
        r["pointing"] += 1
        if hit in matched:
            r["dup"] += 1
        else:
            matched[hit] = a
            r["detected"] += 1
            r["delays"].append(t - real[hit]["start_t"])
    return res


def count_gt(session_dir):
    """Number of ground-truth events of each kind in one session's gt.csv."""
    counts = {ev: 0 for ev in EVENTS + GT_ONLY + ["lookalike"]}
    for g in read_csv(Path(session_dir) / "gt.csv"):
        if g["event"] in counts:
            counts[g["event"]] += 1
    return counts


def gt_only_row(n_events):
    """Result row for an event that has ground truth but no detector: only the count is known."""
    row = {m: float("nan") for m in METRICS}
    row["events"] = n_events
    return row


def summarise(res, hours):
    out = {}
    tot = dict(events=0, detected=0, alerts=0, pointing=0, false=0, lookalike_false=0, dup=0, delays=[])
    for ev, r in res.items():
        for k in tot:
            tot[k] = tot[k] + r[k]
    for ev, r in list(res.items()) + [("ALL", tot)]:
        d = np.array(r["delays"]) if r["delays"] else None
        out[ev] = {
            "events": r["events"], "detected": r["detected"],
            "recall": r["detected"] / r["events"] if r["events"] else float("nan"),
            "alerts": r["alerts"],
            "precision": r["pointing"] / r["alerts"] if r["alerts"] else float("nan"),
            "false_per_h": r["false"] / hours if hours else float("nan"),
            "lookalike_false": r["lookalike_false"],
            "dup_per_event": r["dup"] / r["detected"] if r["detected"] else float("nan"),
            "delay_med_s": float(np.median(d)) if d is not None else float("nan"),
            "delay_p90_s": float(np.percentile(d, 90)) if d is not None else float("nan"),
            "alerts_per_h": r["alerts"] / hours if hours else float("nan"),
        }
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("sessions", nargs="+")
    p.add_argument("--configs", nargs="+", default=["B0", "B1", "B2", "B3"])
    p.add_argument("--out", default=None)
    a = p.parse_args()
    dirs = []
    for s in a.sessions:
        dirs += [d for d in glob.glob(s) if Path(d).is_dir()]
    if not dirs:
        raise SystemExit("no session folders found")
    hours = sum(duration_h(d) for d in dirs)
    gt_counts = {d: count_gt(d) for d in dirs}

    table = []
    for cfg in a.configs:
        if not any(Path(d, "alerts_%s.csv" % cfg).exists() for d in dirs):
            continue
        merged = None
        for d in dirs:
            r = score_session(d, cfg)
            if merged is None:
                merged = r
            else:
                for ev in r:
                    for k in r[ev]:
                        merged[ev][k] = merged[ev][k] + r[ev][k]
        for ev, m in summarise(merged, hours).items():
            if ev == "ALL":  # ground-truth-only rows go before ALL and are not part of it
                for gev in GT_ONLY:
                    table.append(dict(config=cfg, event=gev,
                                      **gt_only_row(sum(c[gev] for c in gt_counts.values()))))
            table.append(dict(config=cfg, event=ev, **m))

    out_dir = Path(a.out or dirs[0])
    cols = ["config", "event"] + METRICS
    with open(out_dir / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(table)

    def fmt(v):
        return "-" if isinstance(v, float) and np.isnan(v) else ("%.2f" % v if isinstance(v, float) else str(v))

    md = ["Sessions: %d, footage: %.1f min\n" % (len(dirs), hours * 60),
          "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(fmt(r[c]) for c in cols) + " |" for r in table]
    kinds = EVENTS + GT_ONLY + ["lookalike"]
    md += ["", "Ground-truth events per session (E2_exchange has no detector yet: counted only, "
               "recall '-', not in ALL):", "",
           "| session | " + " | ".join(kinds) + " |", "|" + "---|" * (len(kinds) + 1)]
    md += ["| %s | %s |" % (Path(d).name, " | ".join(str(gt_counts[d][k]) for k in kinds)) for d in dirs]
    (out_dir / "results.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    print("\nSaved %s and %s" % (out_dir / "results.csv", out_dir / "results.md"))


if __name__ == "__main__":
    main()
