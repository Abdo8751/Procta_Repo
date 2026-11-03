"""Phase 5 summary: every condition over every seed, with procta/evaluation.py.

  python sim/tools/summarize_sim.py [--dir results/sim_eval]

Reads <dir>/<cond>_s<seed>/ (alerts.csv, gt_<seed>.csv, robot_metrics.json) and writes
<dir>/summary.md and <dir>/summary.json:
  * per condition and event type: alerts, true / false alerts, target episodes, detected,
    precision, recall, false alerts per hour, mean detection delay, duplicate alerts
  * false alarms caused by lookalikes (calculator, clock, glance, paper to the invigilator)
  * robot metrics: distance walked, observation time per row, re-observations (confirmed /
    rejected), dwell extensions, blocked aisles recovered
Only seeds that finished in every condition are compared (paired design).
"""

import argparse
import csv
import json
import math
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "sim"))
from procta.config import Config  # noqa: E402
from procta.evaluation import aggregate, evaluate, load_gt, norm_seat  # noqa: E402
from pipeline import CONDITIONS, NAMES  # noqa: E402

TARGETS = ("phone_in_hand", "head_turned", "material_exchange")
LOOKALIKE_AS = {"lookalike_calculator": "phone_in_hand", "lookalike_clock": "head_turned",
                "lookalike_glance": "head_turned", "lookalike_authorised_exchange": "material_exchange"}
DURATION = 240.0


def load_alerts(d):
    with open(d / "alerts.csv", encoding="utf-8") as f:
        return [{"event_type": r["event_type"], "t_alert": float(r["t_alert"]), "seat": norm_seat(r["track_id"])}
                for r in csv.DictReader(f)]


def lookalike_hits(alerts, gt):
    """False alarms explained by a lookalike: same seat (or pair), matching event, during the lookalike."""
    out = defaultdict(int)
    for a in alerts:
        for g in gt:
            if g["event_type"] in LOOKALIKE_AS and LOOKALIKE_AS[g["event_type"]] == a["event_type"] and \
                    g["start_s"] <= a["t_alert"] <= g["end_s"] + 1.0 and a["seat"] and g["seat"] and \
                    (a["seat"] == g["seat"] or a["seat"] in g["seat"].split("+") or g["seat"] in a["seat"].split("+")):
                out[g["event_type"].replace("lookalike_", "")] += 1
                break
    return dict(out)


def nan(x):
    return None if isinstance(x, float) and math.isnan(x) else x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_eval")
    d = ROOT / ap.parse_args().dir
    cfg = Config()
    runs = defaultdict(dict)                    # cond -> seed -> dir
    for r in d.iterdir():
        m = re.fullmatch(r"([SABC])_s(\d+)", r.name)
        if m and (r / "robot_metrics.json").exists() and (r / "alerts.csv").exists():
            runs[m.group(1)][int(m.group(2))] = r
    conds = [c for c in CONDITIONS if c in runs]
    seeds = sorted(set.intersection(*(set(runs[c]) for c in conds))) if conds else []
    res = {"seeds": seeds, "duration_s": DURATION, "conditions": {}}
    for c in conds:
        evals, looks, robot = [], defaultdict(int), []
        per_seed = {}
        for seed in seeds:
            rd = runs[c][seed]
            gt = load_gt(rd / f"gt_{seed}.csv")
            al = load_alerts(rd)
            types = sorted(set(TARGETS) | {a["event_type"] for a in al})
            e = evaluate(al, gt, DURATION, cfg.persistence_s, 1.0, types, cfg.event_persistence_s)
            evals.append(e)
            per_seed[seed] = {"precision": nan(e["ALL"]["precision"]), "recall": nan(e["ALL"]["recall"]),
                              "alerts": e["ALL"]["alerts"]}
            for k, v in lookalike_hits(al, gt).items():
                looks[k] += v
            robot.append(json.loads((rd / "robot_metrics.json").read_text(encoding="utf-8")))
        agg = aggregate(evals, [DURATION] * len(evals))
        rm = {}
        if c != "S":
            rm = {"strategy": robot[0].get("strategy", "patrol"), "looks": sum(r.get("looks", 0) for r in robot),
                  "distance_walked_m": round(st.mean(r["distance_walked_m"] for r in robot), 1),
                  "patrol_loops": round(st.mean(r["patrol_loops"] for r in robot), 1),
                  "reobservations": sum(len(r["reobservations"]) for r in robot),
                  "reobservations_confirmed": sum(r["reobservations_confirmed"] for r in robot),
                  "dwell_extensions": sum(r["dwell_extensions"] for r in robot),
                  "pauses": sum(r.get("pauses", 0) for r in robot),
                  "blocked_aisles": sum(len(r["blocked_aisles"]) for r in robot),
                  "blocked_recoveries": sum(r["blocked_recoveries"] for r in robot)}
            rows = defaultdict(list)
            for r in robot:
                for row, v in r["observation_seat_seconds_per_row"].items():
                    rows[int(row)].append(v / 6)           # seconds per seat in that row
            rm["observation_s_per_seat_by_row"] = {row: round(st.mean(v), 1) for row, v in sorted(rows.items())}
        res["conditions"][c] = {"name": NAMES[c], "metrics": {k: {kk: nan(vv) for kk, vv in v.items()} for k, v in agg.items()},
                                "lookalike_false_alarms": dict(looks), "robot": rm, "per_seed": per_seed}
    (d / "summary.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (d / "summary.md").write_text(to_md(res), encoding="utf-8")
    print(to_md(res))


def f(x, n=2):
    return "-" if x is None else (f"{x:.{n}f}" if isinstance(x, float) else str(x))


def to_md(res):
    L = [f"# Simulation results: conditions S / A / B / C\n",
         f"Seeds {res['seeds']} (test set), {res['duration_s']:.0f} s each, identical scenarios in every condition. "
         "Metrics from procta/evaluation.py: an alert is true only if event type AND seat match a ground-truth "
         "episode; lookalikes are never targets.\n",
         "## Overall\n", "| condition | alerts | true | false | targets | detected | precision | recall | false alerts / h | delay (s) | duplicates |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, r in res["conditions"].items():
        a = r["metrics"]["ALL"]
        L.append(f"| {c} {r['name']} | {a['alerts']} | {a['true_alerts']} | {a['false_alerts']} | {a['target_episodes']} | "
                 f"{a['detected']} | {f(a['precision'])} | {f(a['recall'])} | {f(a['false_alerts_per_hour'], 0)} | "
                 f"{f(a['mean_latency_s'], 1)} | {a['duplicate_alerts']} |")
    L.append("\n## Per event type (recall = detected / targets; precision)\n")
    L.append("| condition | " + " | ".join(TARGETS) + " |")
    L.append("|---" * (len(TARGETS) + 1) + "|")
    for c, r in res["conditions"].items():
        cells = []
        for ev in TARGETS:
            m = r["metrics"].get(ev)
            cells.append("-" if not m else f"{m['detected']}/{m['target_episodes']} (P {f(m['precision'])}, {m['false_alerts']} false)")
        L.append(f"| {c} | " + " | ".join(cells) + " |")
    L.append("\n## False alarms caused by lookalikes\n")
    L.append("| condition | calculator | clock | glance | paper to invigilator |")
    L.append("|---|---|---|---|---|")
    for c, r in res["conditions"].items():
        lk = r["lookalike_false_alarms"]
        L.append(f"| {c} | {lk.get('calculator', 0)} | {lk.get('clock', 0)} | {lk.get('glance', 0)} | {lk.get('authorised_exchange', 0)} |")
    L.append("\n## Robot\n")
    L.append("| condition | distance (m) | loops | re-observations (confirmed) | pauses / dwell extensions | blocked aisles (recovered) | seconds observed per seat, rows 1-5 |")
    L.append("|---|---|---|---|---|---|---|")
    for c, r in res["conditions"].items():
        m = r["robot"]
        if not m:
            L.append(f"| {c} | static | - | - | - | - | whole hall in view (further away) |")
            continue
        rows = " / ".join(f"{v:.0f}" for v in m["observation_s_per_seat_by_row"].values())
        L.append(f"| {c} | {m['distance_walked_m']} | {m['patrol_loops']} | {m['reobservations']} ({m['reobservations_confirmed']}) | "
                 f"{m.get('pauses', 0)} / {m['dwell_extensions']} | {m['blocked_aisles']} ({m['blocked_recoveries']}) | {rows} |")
    L.append("\n## Per seed (precision / recall)\n")
    L.append("| condition | " + " | ".join(str(s) for s in res["seeds"]) + " |")
    L.append("|---" * (len(res["seeds"]) + 1) + "|")
    for c, r in res["conditions"].items():
        L.append(f"| {c} | " + " | ".join(f"{f(v['precision'])} / {f(v['recall'])}" for v in r["per_seed"].values()) + " |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
