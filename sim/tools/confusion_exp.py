"""Per-student confusion matrix of an experiment run: what each student really did vs what each rule reported.

  python sim/tools/confusion_exp.py [--dir results/sim_exp3]   ->  <dir>/confusion.json

Truth per student and exam: the cheating behaviour (phone, head turn, short peeks, paper pass - both students of a
pass), the innocent look-alike role grouped by what it resembles (phone / head turn / exchange look-alike), or
"only writing" (everyone else; in v3 they also make everyday movements). Reported: the event type the rule alerted
most often on that student during the exam (phone / head turn / exchange), or "no alert".
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRUTH = {"phone_once": "phone", "phone_repeat": "phone", "head_repeat": "head turn", "peek_repeat": "short peeks",
         "paper_pass": "paper pass", "calculator": "look-alike: phone", "hands_lap": "look-alike: phone",
         "single_look": "look-alike: head turn", "clock": "look-alike: head turn", "glance": "look-alike: head turn",
         "handover": "look-alike: exchange"}
REPORTED = {"phone_in_hand": "phone", "head_turned": "head turn", "material_exchange": "exchange"}
ROWS = ["phone", "head turn", "short peeks", "paper pass", "look-alike: phone", "look-alike: head turn",
        "look-alike: exchange", "only writing"]
COLS = ["phone", "head turn", "exchange", "no alert"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_exp3")
    a = ap.parse_args()
    base = ROOT / a.dir
    rules = [r for r in ("frame", "ahmad", "temporal", "procta") if any(base.glob(f"s*/alerts_{r}.csv"))]
    cm = {r: Counter() for r in rules}
    for d in sorted(base.glob("s*")):
        if not d.name[1:].isdigit() or not (d / "robot_metrics.json").exists():
            continue
        seed = d.name[1:]
        meta = json.loads((d / f"scenario_{seed}.json").read_text(encoding="utf-8")).get("meta", {})
        truth = {}
        for r in meta.get("roles", []):
            truth[r["seat"]] = TRUTH[r["role"]]
            if r.get("partner"):
                truth[r["partner"]] = TRUTH[r["role"]]
        import hall_layout as H                          # noqa: E402 (sim on the path below)
        H.set_students(meta.get("students"))
        for rule in rules:
            per = {}
            for row in csv.DictReader(open(d / f"alerts_{rule}.csv", encoding="utf-8")):
                for s in row["track_id"].split("+"):
                    if s != "INV":
                        per.setdefault(s, Counter())[REPORTED.get(row["event_type"], "other")] += 1
            for seat in H.seat_ids():
                c = per.get(seat)
                rep = c.most_common(1)[0][0] if c else "no alert"
                cm[rule][(truth.get(seat, "only writing"), rep if rep in COLS else "no alert")] += 1
    out = {r: {f"{t}|{c}": cm[r][(t, c)] for t in ROWS for c in COLS} for r in rules}
    (base / "confusion.json").write_text(json.dumps({"rows": ROWS, "cols": COLS, "rules": out}, indent=1), encoding="utf-8")
    for r in rules:
        print(r)
        print("  " + "".join(c.rjust(11) for c in COLS))
        for t in ROWS:
            print(f"  {t:<24}" + "".join(str(cm[r][(t, c)]).rjust(11) for c in COLS))


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT / "sim"))
    main()
