"""Score one simulation run against its ground truth with procta/evaluation.py.

  python sim/tools/eval_run.py results/sim_phase4/C_s1 [more run dirs ...]
"""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from procta.config import Config  # noqa: E402
from procta.evaluation import evaluate, load_gt, norm_seat  # noqa: E402

TARGETS = ("phone_in_hand", "head_turned", "material_exchange")


def load_alerts(d):
    with open(Path(d) / "alerts.csv", encoding="utf-8") as f:
        return [{"event_type": r["event_type"], "t_alert": float(r["t_alert"]), "seat": norm_seat(r["track_id"])}
                for r in csv.DictReader(f)]


def score(d, duration=240.0):
    d = Path(d)
    cfg = Config()
    gt = load_gt(next(d.glob("gt_*.csv")))
    alerts = load_alerts(d)
    types = sorted(set(TARGETS) | {a["event_type"] for a in alerts})
    m = evaluate(alerts, gt, duration, cfg.persistence_s, 1.0, types, cfg.event_persistence_s)
    robot = {}
    if (d / "robot_metrics.json").exists():
        robot = json.loads((d / "robot_metrics.json").read_text(encoding="utf-8"))
    return m, robot


def main():
    for d in sys.argv[1:]:
        m, robot = score(d)
        a = m["ALL"]
        print(f"{d}: alerts {a['alerts']}, true {a['true_alerts']}, false {a['false_alerts']}, "
              f"targets detected {a['detected']}/{a['target_episodes']}, precision {a['precision']:.2f}, "
              f"recall {a['recall']:.2f}, false/h {a['false_alerts_per_hour']:.0f}, delay {a['mean_latency_s']:.1f} s")
        for ev in TARGETS:
            r = m.get(ev)
            if r:
                print(f"   {ev:18s} detected {r['detected']}/{r['target_episodes']}  alerts {r['alerts']} (false {r['false_alerts']})")
        if robot:
            print(f"   robot: walked {robot.get('distance_walked_m')} m, loops {robot.get('patrol_loops')}, "
                  f"re-observations {len(robot.get('reobservations', []))} "
                  f"(confirmed {robot.get('reobservations_confirmed')}), extensions {robot.get('dwell_extensions')}, "
                  f"blocked {len(robot.get('blocked_aisles', []))} (recovered {robot.get('blocked_recoveries')})")


if __name__ == "__main__":
    main()
