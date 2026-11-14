"""Event-level scoring for the handoff metrics (section 6), per dataset, never pooled across datasets.

Matching (one session at a time):
  * an alert is a TRUE alert if its interval [t_start, t_alert] overlaps a real (non-look-alike) label of
    the same student and event, widened by +-tolerance (2 s); each labelled event (or incident, see
    procta/labels.py) is matched at most once - by the first such alert
  * a further alert on an already-matched event is a DUPLICATE (not a false alert, but not a match either)
  * every other alert is a FALSE alert; if it overlaps a look-alike label of the same student and event it
    is attributed to that look-alike tag, otherwise to "other"

Metrics:
  event precision      = matched alerts / all alerts
  event recall         = matched events / labelled events
  false alerts / hour  = false alerts / footage hours            (primary)
  duplicates           = duplicate alerts / matched events
  delay                = first matched alert time - event start   (median, p90)
  95 % CI              = bootstrap over sessions (precision, recall, false alerts / hour)
"""

import random
import statistics as st
from collections import Counter, defaultdict

from .labels import EVENTS


def _key(row, i):
    return row["incident"] or f"row{i}"


def score_session(labels, alerts, tolerance_s=2.0):
    """-> {event: counts} for one session (events E1-E3 plus their per-tag false alerts)."""
    targets = [(i, r) for i, r in enumerate(labels) if not r["lookalike_tag"]]
    looks = [r for r in labels if r["lookalike_tag"]]
    incidents = {}                                     # key -> {event, start}
    for i, r in targets:
        k = _key(r, i)
        inc = incidents.setdefault(k, {"event": r["event"], "start": r["start_s"]})
        inc["start"] = min(inc["start"], r["start_s"])
    out = {ev: {"alerts": 0, "matched": 0, "duplicates": 0, "false": 0, "events": 0, "detected": 0,
                "delays": [], "false_by_tag": Counter(), "lookalikes": 0, "lookalikes_flagged": 0}
           for ev in EVENTS}
    for inc in incidents.values():
        out[inc["event"]]["events"] += 1
    for r in looks:
        out[r["event"]]["lookalikes"] += 1
    matched = set()
    flagged_looks = set()

    def overlaps(a, r):
        return a["t_start"] <= r["end_s"] + tolerance_s and a["t_alert"] >= r["start_s"] - tolerance_s

    for a in sorted(alerts, key=lambda a: a["t_alert"]):
        o = out[a["event"]]
        o["alerts"] += 1
        cand = [(r["start_s"], _key(r, i)) for i, r in targets
                if r["event"] == a["event"] and r["student_id"] == a["student_id"] and overlaps(a, r)]
        fresh = sorted(c for c in cand if c[1] not in matched)
        if fresh:
            k = fresh[0][1]
            matched.add(k)
            o["matched"] += 1
            o["detected"] += 1
            o["delays"].append(max(0.0, a["t_alert"] - incidents[k]["start"]))
        elif cand:
            o["duplicates"] += 1
        else:
            o["false"] += 1
            hit = [j for j, r in enumerate(looks) if r["event"] == a["event"]
                   and r["student_id"] == a["student_id"] and overlaps(a, r)]
            o["false_by_tag"][looks[hit[0]]["lookalike_tag"] if hit else "other"] += 1
            flagged_looks.update(hit)
    for j in flagged_looks:
        out[looks[j]["event"]]["lookalikes_flagged"] += 1
    return out


def _pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def summarize(sessions, events=None):
    """sessions: [{"scores": score_session(...), "duration_s": float}] -> metrics dict (per event + ALL)."""
    events = list(events or EVENTS)
    hours = sum(s["duration_s"] for s in sessions) / 3600.0
    res = {}
    for ev in events + ["ALL"]:
        evs = events if ev == "ALL" else [ev]
        c = defaultdict(float)
        delays, tags = [], Counter()
        for s in sessions:
            for e in evs:
                o = s["scores"][e]
                for k in ("alerts", "matched", "duplicates", "false", "events", "detected", "lookalikes",
                          "lookalikes_flagged"):
                    c[k] += o[k]
                delays += o["delays"]
                tags += o["false_by_tag"]
        res[ev] = {**{k: int(v) for k, v in c.items()},
                   "precision": c["matched"] / c["alerts"] if c["alerts"] else float("nan"),
                   "recall": c["detected"] / c["events"] if c["events"] else float("nan"),
                   "false_per_hour": c["false"] / hours if hours else float("nan"),
                   "duplicates_per_match": c["duplicates"] / c["matched"] if c["matched"] else float("nan"),
                   "delay_median_s": _pct(delays, 0.5), "delay_p90_s": _pct(delays, 0.9),
                   "false_by_tag": dict(tags), "hours": hours}
    return res


def bootstrap(sessions, n=2000, seed=0, events=None):
    """95 % percentile intervals over sessions for precision, recall and false alerts / hour (ALL events)."""
    rng = random.Random(seed)
    draws = defaultdict(list)
    for _ in range(n):
        sample = [rng.choice(sessions) for _ in sessions]
        m = summarize(sample, events)["ALL"]
        for k in ("precision", "recall", "false_per_hour"):
            if m[k] == m[k]:                                   # not NaN
                draws[k].append(m[k])
    return {k: (_pct(v, 0.025), _pct(v, 0.975)) for k, v in draws.items()}


def fmt(x, d=2):
    return "-" if x is None or x != x else f"{x:.{d}f}"


def to_markdown(dataset, table, ci, configs):
    """table: {config: summarize(...)}, ci: {config: bootstrap(...)}."""
    lines = [f"### {dataset}", "",
             "| config | event | alerts | precision | recall | false alerts / h | duplicates / match | "
             "delay median (s) | delay p90 (s) | look-alikes flagged |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for cfg in configs:
        for ev, m in sorted(table[cfg].items(), key=lambda kv: kv[0] != "ALL"):   # the total first
            if ev != "ALL" and not (m["events"] or m["alerts"] or m["lookalikes"]):
                continue
            row = [cfg if ev == "ALL" else "", "**all**" if ev == "ALL" else f"{ev} {EVENTS[ev]}", str(m["alerts"]),
                   fmt(m["precision"]), f"{fmt(m['recall'])} ({m['detected']}/{m['events']})",
                   fmt(m["false_per_hour"], 1), fmt(m["duplicates_per_match"]),
                   fmt(m["delay_median_s"], 1), fmt(m["delay_p90_s"], 1),
                   f"{m['lookalikes_flagged']}/{m['lookalikes']}"]
            if ev == "ALL" and cfg in ci:
                c = ci[cfg]
                row[3] += f" [{fmt(c['precision'][0])}-{fmt(c['precision'][1])}]" if "precision" in c else ""
                row[4] += f" [{fmt(c['recall'][0])}-{fmt(c['recall'][1])}]" if "recall" in c else ""
                row[5] += f" [{fmt(c['false_per_hour'][0], 1)}-{fmt(c['false_per_hour'][1], 1)}]" \
                    if "false_per_hour" in c else ""
            lines.append("| " + " | ".join(row) + " |")
    hours = next(iter(table.values()))["ALL"]["hours"] if table else 0
    lines += ["", f"Footage: {hours:.2f} h. Brackets: 95 % bootstrap interval over sessions.", ""]
    tags = {cfg: table[cfg]["ALL"]["false_by_tag"] for cfg in configs}
    all_tags = sorted({t for d in tags.values() for t in d})
    if all_tags:
        lines += ["False alerts by cause (look-alike tag):", "",
                  "| cause | " + " | ".join(configs) + " |", "|---|" + "---|" * len(configs)]
        for t in all_tags:
            lines.append(f"| {t} | " + " | ".join(str(tags[c].get(t, 0)) for c in configs) + " |")
        lines.append("")
    return "\n".join(lines)
