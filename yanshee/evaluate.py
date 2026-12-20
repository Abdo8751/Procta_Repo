"""
Score alerts against the ground truth typed during the session.

  python evaluate.py sessions/trial1_20261210-101500                 # one session
  python evaluate.py sessions/T*                                     # several sessions
  python evaluate.py sessions/* --split test                         # only the held-out test sessions

Matching (event level, the unit an invigilator works with):
  an alert matches a ground-truth event if it is the same event type, the same seat (when both have
  a seat), and it opens between (start - 2 s) and (end + 2 s).
  - first matching alert            -> true positive (detection delay = alert open - event start)
  - more alerts on the same event   -> duplicates
  - alert matching nothing          -> false alert (tagged 'look-alike' if it overlaps a look-alike)
Metrics per configuration and event type:
  events, detected, recall, alerts, precision (alerts that point at a real event / all alerts;
  duplicates count as correct), unique precision (first alert per event / all alerts; duplicates
  count as wrong), false alerts per hour, look-alike false alerts, duplicates per detected event,
  delay median / p90 (s), alerts per hour (= how many things the invigilator must review).
Ground-truth-only events (E2_exchange, key 'e'): there is no E2 detector on Yanshee yet, so these
are only counted. Their row shows the number of events and '-' everywhere else; they are not part
of 'ALL', so the E1/E3 numbers are the same with or without them.

Evaluation-guide additions (sessions recorded with the evaluation logs):
  - sessions are grouped by split (meta.json "split": pilot / test) and NEVER pooled across splits
  - each ground-truth row gets the tag of the nearest script line (script.csv in the session: same seat
    and event, start within +-10 s): occlusion, repeat-short, repeat-long, exchange, unseen, the
    look-alike type, or "unscripted"; and the condition markers it overlaps (conditions.csv)
  - breakdowns per session, scan mode, lighting, position, ground-truth tag and condition
  - full delay list, error table (every false alert and missed event), seat coverage, track-ID
    stability, stream health
Writes results.csv / results.md next to the first session (or --out) when only one split is
evaluated, and always results/<split>/ (results.md + CSVs).
"""
import argparse
import csv
import glob
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

TOL = 2.0
SCRIPT_TOL = 10.0
EVENTS = ["E1_phone", "E3_head"]
GT_ONLY = ["E2_exchange"]   # logged by the operator, no detector yet -> counted, not scored
METRICS = ["events", "detected", "recall", "alerts", "precision", "unique_precision", "false_per_h", "lookalike_false",
           "dup_per_event", "delay_med_s", "delay_p90_s", "alerts_per_h"]
CONDITION_LABELS = ["occlusion", "viewpoint", "lighting", "unusual"]


def read_csv(path):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_meta(session_dir):
    p = Path(session_dir) / "meta.json"
    return json.loads(p.read_text()) if p.exists() else {}


def duration_h(session_dir):
    rows = read_csv(Path(session_dir) / "frames.csv")
    if len(rows) < 2:
        return 0.0
    return (float(rows[-1]["t"]) - float(rows[0]["t"])) / 3600.0


def seat_ok(a, g):
    return not a.get("seat") or not g.get("seat") or a["seat"] == g["seat"]


# ---------------------------------------------------------------- ground truth: script tags + conditions
def condition_intervals(session_dir):
    """conditions.csv -> [(label, start, end)]; a one-off note 'x' is a 0-length interval."""
    out, open_ = [], {}
    rows = read_csv(Path(session_dir) / "conditions.csv")
    t_last = max((float(r["t"]) for r in rows), default=0.0)
    for r in rows:
        t = float(r["t"])
        if r["state"] == "note":
            out.append((r["label"], t, t))
        elif r["state"] == "start":
            open_[r["label"]] = t
        elif r["state"] == "stop" and r["label"] in open_:
            out.append((r["label"], open_.pop(r["label"]), t))
    out += [(lab, t0, t_last) for lab, t0 in open_.items()]
    return out


def load_gt(session_dir):
    """gt.csv rows (float times) with 'tag' (from script.csv) and 'conditions' (overlapping markers)."""
    d = Path(session_dir)
    gt = read_csv(d / "gt.csv")
    for g in gt:
        g["start_t"], g["end_t"] = float(g["start_t"]), float(g["end_t"])
    script = read_csv(d / "script.csv")
    t_begin = read_meta(d).get("t_begin")
    used = set()
    for g in gt:
        g["tag"] = ""
        if script and t_begin is not None:
            best, best_dt = None, None
            for i, s in enumerate(script):
                if s["seat"] != g["seat"] or s["event"] != g["event"] or i in used:
                    continue
                dt = abs(g["start_t"] - (t_begin + float(s["start_s"])))
                if dt <= SCRIPT_TOL and (best_dt is None or dt < best_dt):
                    best, best_dt = i, dt
            if best is None:
                g["tag"] = "unscripted"
            else:
                used.add(best)
                s = script[best]
                g["tag"] = s.get("tag") or ("lookalike: " + s["instruction"] if s["event"] == "lookalike" else "plain")
    conds = condition_intervals(d)
    for g in gt:
        g["conditions"] = sorted({lab for lab, a, b in conds if a <= g["end_t"] and b >= g["start_t"]})
    return gt


# ---------------------------------------------------------------- matching
def match_session(session_dir, config, alerts=None):
    """-> (real ground truth with 'hit'/'delay', alerts with 'status' tp/dup/false + 'lookalike').
    alerts: rows like alerts_<config>.csv (default: read that file; tools/sweep.py passes them in memory)."""
    gt = load_gt(session_dir)
    if alerts is None:
        alerts = read_csv(Path(session_dir) / ("alerts_%s.csv" % config))
    alerts = [dict(a) for a in alerts]
    real = [g for g in gt if g["event"] in EVENTS]
    looks = [g for g in gt if g["event"] == "lookalike"]
    alerts.sort(key=lambda a: float(a["open_t"]))
    matched = {}
    for g in real:
        g["hit"], g["delay"] = None, None
    for a in alerts:
        a["status"], a["lookalike"] = "", ""
        if a["event"] not in EVENTS:
            continue
        t = float(a["open_t"])
        hit = None
        for gi, g in enumerate(real):
            if g["event"] == a["event"] and seat_ok(a, g) and g["start_t"] - TOL <= t <= g["end_t"] + TOL:
                hit = gi
                if gi not in matched:
                    break
        if hit is None:
            a["status"] = "false"
            over = [g for g in looks if seat_ok(a, g) and g["start_t"] - TOL <= t <= g["end_t"] + TOL]
            if over:
                a["lookalike"] = over[0].get("tag") or "lookalike"
            continue
        if hit in matched:
            a["status"] = "dup"
        else:
            a["status"] = "tp"
            matched[hit] = a
            real[hit]["hit"] = a
            real[hit]["delay"] = t - real[hit]["start_t"]
    return real, alerts


def score_session(session_dir, config):
    real, alerts = match_session(session_dir, config)
    res = {ev: dict(events=0, detected=0, alerts=0, pointing=0, false=0, lookalike_false=0, dup=0, delays=[])
           for ev in EVENTS}
    for g in real:
        res[g["event"]]["events"] += 1
        if g["hit"] is not None:
            res[g["event"]]["detected"] += 1
            res[g["event"]]["delays"].append(g["delay"])
    for a in alerts:
        if a["event"] not in res:
            continue
        r = res[a["event"]]
        r["alerts"] += 1
        if a["status"] == "false":
            r["false"] += 1
            r["lookalike_false"] += bool(a["lookalike"])
        else:
            r["pointing"] += 1
            r["dup"] += a["status"] == "dup"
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
            "unique_precision": r["detected"] / r["alerts"] if r["alerts"] else float("nan"),
            "false_per_h": r["false"] / hours if hours else float("nan"),
            "lookalike_false": r["lookalike_false"],
            "dup_per_event": r["dup"] / r["detected"] if r["detected"] else float("nan"),
            "delay_med_s": float(np.median(d)) if d is not None else float("nan"),
            "delay_p90_s": float(np.percentile(d, 90)) if d is not None else float("nan"),
            "alerts_per_h": r["alerts"] / hours if hours else float("nan"),
        }
    return out


def merged_scores(dirs, config):
    merged = None
    for d in dirs:
        r = score_session(d, config)
        if merged is None:
            merged = r
        else:
            for ev in r:
                for k in r[ev]:
                    merged[ev][k] = merged[ev][k] + r[ev][k]
    return merged


def fmt(v):
    return "-" if isinstance(v, float) and np.isnan(v) else ("%.2f" % v if isinstance(v, float) else str(v))


def md_table(cols, rows):
    return (["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
            + ["| " + " | ".join(fmt(r[c]) for c in cols) + " |" for r in rows])


def write_csv(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------- main table (unchanged layout)
def main_table(dirs, configs, hours):
    gt_counts = {d: count_gt(d) for d in dirs}
    table = []
    for cfg in configs:
        if not any(Path(d, "alerts_%s.csv" % cfg).exists() for d in dirs):
            continue
        for ev, m in summarise(merged_scores(dirs, cfg), hours).items():
            if ev == "ALL":  # ground-truth-only rows go before ALL and are not part of it
                for gev in GT_ONLY:
                    table.append(dict(config=cfg, event=gev,
                                      **gt_only_row(sum(c[gev] for c in gt_counts.values()))))
            table.append(dict(config=cfg, event=ev, **m))
    return table, gt_counts


def main_markdown(dirs, table, gt_counts, hours):
    cols = ["config", "event"] + METRICS
    md = ["Sessions: %d, footage: %.1f min\n" % (len(dirs), hours * 60)] + md_table(cols, table)
    kinds = EVENTS + GT_ONLY + ["lookalike"]
    md += ["", "Ground-truth events per session (E2_exchange has no detector yet: counted only, "
               "recall '-', not in ALL):", "",
           "| session | " + " | ".join(kinds) + " |", "|" + "---|" * (len(kinds) + 1)]
    md += ["| %s | %s |" % (Path(d).name, " | ".join(str(gt_counts[d][k]) for k in kinds)) for d in dirs]
    return md


# ---------------------------------------------------------------- evaluation-guide sections
def breakdown(dirs, configs, metas):
    """ALL-events results per session / scan / lighting / position, for every config."""
    rows = []
    for factor in ("session", "scan", "lighting", "position"):
        groups = defaultdict(list)
        for d in dirs:
            key = Path(d).name if factor == "session" else str(metas[d].get(factor) or "?")
            groups[key].append(d)
        for key, ds in sorted(groups.items()):
            hours = sum(duration_h(d) for d in ds)
            for cfg in configs:
                if not any(Path(d, "alerts_%s.csv" % cfg).exists() for d in ds):
                    continue
                m = summarise(merged_scores(ds, cfg), hours)["ALL"]
                rows.append(dict(factor=factor, value=key, config=cfg, sessions=len(ds), **m))
    return rows


def by_tag_and_condition(dirs, configs):
    """Recall and delay per ground-truth tag and per condition marker."""
    rows = []
    for cfg in configs:
        if not any(Path(d, "alerts_%s.csv" % cfg).exists() for d in dirs):
            continue
        groups = defaultdict(list)
        for d in dirs:
            real, _ = match_session(d, cfg)
            for g in real:
                groups[("tag", g["tag"] or "-")].append(g)
                for c in g["conditions"] or ["none"]:
                    groups[("condition", c)].append(g)
        for (kind, value), gs in sorted(groups.items()):
            det = [g for g in gs if g["hit"] is not None]
            dl = [g["delay"] for g in det]
            rows.append(dict(kind=kind, value=value, config=cfg, events=len(gs), detected=len(det),
                             recall=len(det) / len(gs) if gs else float("nan"),
                             delay_med_s=float(np.median(dl)) if dl else float("nan")))
    return rows


def delays_and_errors(dirs, configs, metas):
    delays, errors, gt_rows = [], [], []
    for d in dirs:
        t0 = metas[d].get("t_begin") or 0.0
        for cfg in configs:
            if not Path(d, "alerts_%s.csv" % cfg).exists():
                continue
            real, alerts = match_session(d, cfg)
            for g in real:
                base = dict(config=cfg, session=Path(d).name, seat=g["seat"], event=g["event"],
                            start_s=round(g["start_t"] - t0, 1), end_s=round(g["end_t"] - t0, 1), tag=g["tag"],
                            conditions="+".join(g["conditions"]))
                if g["hit"] is not None:
                    delays.append(dict(base, delay_s=round(g["delay"], 2), alert_id=g["hit"]["alert_id"]))
                else:
                    errors.append(dict(base, kind="missed", alert_id="", detail=""))
            for a in alerts:
                if a["status"] == "false":
                    errors.append(dict(config=cfg, session=Path(d).name, seat=a.get("seat", ""), event=a["event"],
                                       start_s=round(float(a["open_t"]) - t0, 1), end_s="", tag=a["lookalike"],
                                       conditions="", kind="false alert", alert_id=a["alert_id"],
                                       detail=a.get("reason", "")))
        for g in load_gt(d):
            gt_rows.append(dict(session=Path(d).name, seat=g["seat"], event=g["event"],
                                start_s=round(g["start_t"] - t0, 1), end_s=round(g["end_t"] - t0, 1),
                                tag=g["tag"], conditions="+".join(g["conditions"])))
    return delays, errors, gt_rows


def coverage(dirs, metas):
    """Seconds each seat was actually observed (a person mapped to it by seats.json), per session."""
    from procta_yanshee.session import load_seat_map
    rows = []
    for d in dirs:
        frames = read_csv(Path(d) / "frames.csv")
        obs = read_csv(Path(d) / "observations.csv")
        if not frames:
            continue
        seat_map = load_seat_map(Path(d) / "seats.json") or load_seat_map("seats.json")
        fw = (metas[d].get("frame_size") or [640, 480])[0]
        ts = [float(r["t"]) for r in frames]
        dt = [min(max(b - a, 0.0), 0.5) for a, b in zip(ts, ts[1:])] + [0.0]
        total = ts[-1] - ts[0]
        seen = defaultdict(set)
        for o in obs:
            box = [float(o["x1"]), float(o["y1"]), float(o["x2"]), float(o["y2"])]
            seat = seat_map(int(o["view"]), box, fw) if seat_map else ""
            seen[int(o["frame_idx"])].add(seat or "view %s (no seat map)" % o["view"])
        sec = defaultdict(float)
        for i, s in seen.items():
            if i < len(dt):
                for seat in s:
                    sec[seat] += dt[i]
        participants = (metas[d].get("session_info") or {}).get("participant_map") or {}
        for seat in sorted(set(sec) | set(participants)):
            rows.append(dict(session=Path(d).name, scan=metas[d].get("scan", "?"), seat=seat,
                             participant=participants.get(seat, ""), seen_s=round(sec.get(seat, 0.0), 1),
                             session_s=round(total, 1),
                             pct=round(100 * sec.get(seat, 0.0) / total, 1) if total else 0.0))
    return rows


def track_stability(dirs, metas):
    """Distinct track ids per view vs people seated: more ids than people = identity switches."""
    rows = []
    for d in dirs:
        obs = read_csv(Path(d) / "observations.csv")
        ids = defaultdict(set)
        for o in obs:
            ids[o["view"]].add(o["track_id"])
        info = metas[d].get("session_info") or {}
        try:
            people = int(info.get("participants") or 0)
        except ValueError:
            people = 0
        for view, s in sorted(ids.items()):
            rows.append(dict(session=Path(d).name, view=view, track_ids=len(s), participants=people or "",
                             id_switches=max(0, len(s) - people) if people else ""))
    return rows


def health_summary(dirs, metas):
    rows = []
    for d in dirs:
        h = read_csv(Path(d) / "health.csv")
        if not h:
            continue
        gaps = [float(r["value"]) for r in h if r["kind"] == "frame_gap"]
        fps = [float(r["value"]) for r in h if r["kind"] == "proc_fps"]
        batt = [r["value"] for r in h if r["kind"] == "battery"]
        skipped = [r["value"] for r in h if r["kind"] == "skipped_moving_total"]
        rows.append(dict(session=Path(d).name, frame_gaps=len(gaps),
                         longest_gap_s=round(max(gaps), 2) if gaps else 0.0,
                         reconnects=sum(r["kind"] == "camera_reconnect" for r in h),
                         head_commands=sum(r["kind"] == "head_command" for r in h),
                         head_errors=sum(r["kind"] == "head_error" for r in h),
                         proc_fps_mean=round(float(np.mean(fps)), 1) if fps else float("nan"),
                         skipped_moving=skipped[-1] if skipped else "",
                         battery_start=batt[0] if batt else "", battery_end=batt[-1] if batt else ""))
    return rows


def write_split_report(split, dirs, configs, metas, out_root):
    out = Path(out_root) / split
    out.mkdir(parents=True, exist_ok=True)
    hours = sum(duration_h(d) for d in dirs)
    table, gt_counts = main_table(dirs, configs, hours)
    bd = breakdown(dirs, configs, metas)
    tc = by_tag_and_condition(dirs, configs)
    delays, errors, gt_rows = delays_and_errors(dirs, configs, metas)
    cov = coverage(dirs, metas)
    trk = track_stability(dirs, metas)
    hl = health_summary(dirs, metas)

    write_csv(out / "results.csv", ["config", "event"] + METRICS, table)
    write_csv(out / "breakdown.csv", ["factor", "value", "config", "sessions"] + METRICS, bd)
    write_csv(out / "by_tag_condition.csv", ["kind", "value", "config", "events", "detected", "recall",
                                             "delay_med_s"], tc)
    write_csv(out / "delays.csv", ["config", "session", "seat", "event", "start_s", "tag", "conditions",
                                   "alert_id", "delay_s"], delays)
    write_csv(out / "errors.csv", ["config", "session", "kind", "seat", "event", "start_s", "end_s", "tag",
                                   "conditions", "alert_id", "detail"], errors)
    write_csv(out / "gt_tagged.csv", ["session", "seat", "event", "start_s", "end_s", "tag", "conditions"], gt_rows)
    write_csv(out / "coverage.csv", ["session", "scan", "seat", "participant", "seen_s", "session_s", "pct"], cov)
    write_csv(out / "track_ids.csv", ["session", "view", "track_ids", "participants", "id_switches"], trk)
    write_csv(out / "health.csv", ["session", "frame_gaps", "longest_gap_s", "reconnects", "head_commands",
                                   "head_errors", "proc_fps_mean", "skipped_moving", "battery_start",
                                   "battery_end"], hl)

    md = ["# Results - split: %s" % split, "", "Sessions: %s" % ", ".join(Path(d).name for d in dirs), ""]
    md += main_markdown(dirs, table, gt_counts, hours)
    md += ["", "## Per session / scan mode / lighting / position (all events)", ""]
    md += md_table(["factor", "value", "config", "sessions", "events", "detected", "recall", "alerts", "precision",
                    "unique_precision", "false_per_h", "dup_per_event", "delay_med_s", "delay_p90_s"], bd)
    md += ["", "## Per ground-truth tag and condition", ""]
    md += md_table(["kind", "value", "config", "events", "detected", "recall", "delay_med_s"], tc)
    md += ["", "## Error table (every false alert and missed event)", ""]
    md += md_table(["config", "session", "kind", "seat", "event", "start_s", "tag", "conditions", "alert_id"], errors)
    md += ["", "## Observation coverage per seat", ""]
    md += md_table(["session", "scan", "seat", "participant", "seen_s", "session_s", "pct"], cov)
    md += ["", "## Track-ID stability (more ids than participants = identity switches)", ""]
    md += md_table(["session", "view", "track_ids", "participants", "id_switches"], trk)
    md += ["", "## Stream / robot health", ""]
    md += md_table(["session", "frame_gaps", "longest_gap_s", "reconnects", "head_errors", "proc_fps_mean",
                    "skipped_moving", "battery_start", "battery_end"], hl)
    md += ["", "Full delay list: delays.csv. Tagged ground truth: gt_tagged.csv."]
    (out / "results.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n=== split %s: %d session(s), %.1f min ===" % (split, len(dirs), hours * 60))
    print("%-4s %-6s %7s %6s %6s %6s %9s %8s %6s %9s" % ("cfg", "events", "recall", "alerts", "prec", "uprec",
                                                         "false/h", "dup/ev", "delay", "alerts/h"))
    for r in table:
        if r["event"] == "ALL":
            print("%-4s %-6s %7s %6s %6s %6s %9s %8s %6s %9s" % (
                r["config"], r["events"], fmt(r["recall"]), r["alerts"], fmt(r["precision"]),
                fmt(r["unique_precision"]), fmt(r["false_per_h"]),
                fmt(r["dup_per_event"]), fmt(r["delay_med_s"]), fmt(r["alerts_per_h"])))
    n_false = sum(e["kind"] == "false alert" for e in errors)
    n_miss = sum(e["kind"] == "missed" for e in errors)
    print("errors: %d false alerts, %d missed events (all configs) | coverage rows %d | health rows %d"
          % (n_false, n_miss, len(cov), len(hl)))
    print("-> %s" % (out / "results.md"))
    return table, gt_counts, hours


def main():
    p = argparse.ArgumentParser()
    p.add_argument("sessions", nargs="+")
    p.add_argument("--configs", nargs="+", default=["B0", "B1", "B2", "B3"])
    p.add_argument("--split", default="all", choices=["all", "test", "pilot"],
                   help="evaluate only this split (default: every split, each separately - never pooled)")
    p.add_argument("--out", default=None, help="folder for results.csv / results.md (default: first session)")
    p.add_argument("--results", default="results", help="root folder for results/<split>/")
    a = p.parse_args()
    dirs = []
    for s in a.sessions:
        dirs += [d for d in glob.glob(s) if Path(d).is_dir()]
    if not dirs:
        raise SystemExit("no session folders found")
    metas = {d: read_meta(d) for d in dirs}
    splits = defaultdict(list)
    for d in dirs:
        splits[metas[d].get("split") or "unlabelled"].append(d)
    if a.split != "all":
        splits = {a.split: splits.get(a.split, [])}
        if not splits[a.split]:
            raise SystemExit("no %s sessions among the given folders" % a.split)
    if len(splits) > 1:
        print("Splits found: %s - evaluated SEPARATELY (never pooled)." %
              ", ".join("%s (%d)" % (k, len(v)) for k, v in splits.items()))

    last = None
    for split, ds in splits.items():
        last = (ds, write_split_report(split, ds, a.configs, metas, a.results))

    if len(splits) == 1:  # the classic results.csv / results.md next to the first session (or --out)
        ds, (table, gt_counts, hours) = last
        out_dir = Path(a.out or ds[0])
        write_csv(out_dir / "results.csv", ["config", "event"] + METRICS, table)
        (out_dir / "results.md").write_text("\n".join(main_markdown(ds, table, gt_counts, hours)) + "\n")
        print("Saved %s and %s" % (out_dir / "results.csv", out_dir / "results.md"))


if __name__ == "__main__":
    main()
