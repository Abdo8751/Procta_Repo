"""How often was each ground-truth event's signal on while it happened? (debug / tuning aid)

  python sim/tools/signal_coverage.py results/sim_phase4/C_s1
"""

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from procta.evaluation import load_gt, norm_seat  # noqa: E402


def main(d):
    d = Path(d)
    gt = load_gt(next(d.glob("gt_*.csv")))
    frames = []
    for line in (d / "signals.tsv").read_text(encoding="utf-8").splitlines():
        t, rest = line.split("\t", 1)
        frames.append((float(t), {(norm_seat(k.split("|")[0]), k.split("|")[1]) for k in rest.split()}))
    period = 0.064
    print("event_type           seat         start   dur   signal-on share")
    for g in gt:
        n = int((g["end_s"] - g["start_s"]) / period)
        on = sum(1 for t, keys in frames if g["start_s"] <= t <= g["end_s"] and (g["seat"], g["event_type"].replace("lookalike_clock", "head_turned").replace("lookalike_glance", "head_turned").replace("lookalike_calculator", "phone_in_hand")) in keys)
        print(f"{g['event_type']:20s} {str(g['seat']):12s} {g['start_s']:6.1f} {g['end_s'] - g['start_s']:5.1f}   {on / max(n, 1):.0%}")
    fp = defaultdict(int)
    for t, keys in frames:
        for k in keys:
            if not any(g["seat"] == k[0] and g["start_s"] <= t <= g["end_s"] for g in gt):
                fp[k[1]] += 1
    print("signal frames outside any GT event:", dict(fp))


if __name__ == "__main__":
    main(sys.argv[1])
