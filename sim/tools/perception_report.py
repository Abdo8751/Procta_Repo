"""Phase 2 report: both perception modes vs the scripted student behaviour.

  python sim/tools/perception_report.py [--dir results/sim_phase2]

Input: perception_check.json (share of frames each signal was on, per robot position and mode)
and feasibility_poses.json (what every scripted student does). A signal counts as present
at a position when it was on in >= 50 % of the frames (what a temporal policy would confirm).
Writes perception_check.md.
"""

import argparse
import json
import sys
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
ROOT = SIM.parent
sys.path.insert(0, str(SIM))
import hall_layout as H  # noqa: E402
from perception import pair_id  # noqa: E402

ON = 0.5


def truth_keys(poses):
    targets, lookalikes = {}, {}
    for seat, p in poses.items():
        if p["pose"] == "hold_phone":
            targets[f"{seat}|phone_in_hand"] = "phone in hand"
        elif p["pose"] in ("head_left", "head_right"):
            targets[f"{seat}|head_turned"] = p["pose"].replace("_", " ")
        elif p["pose"] == "pass_right":
            targets[f"{pair_id(seat, H.neighbour(seat, 'right'))}|material_exchange"] = "paper passed"
        elif p["pose"] == "look_clock":
            lookalikes[f"{seat}|head_turned"] = "looking at the clock"
        elif p["pose"] == "hold_calculator":
            lookalikes[f"{seat}|phone_in_hand"] = "calculator"
    return targets, lookalikes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_phase2")
    d = ROOT / ap.parse_args().dir
    rep = json.loads((d / "perception_check.json").read_text(encoding="utf-8"))
    poses = json.loads((d / "feasibility_poses.json").read_text(encoding="utf-8"))
    targets, lookalikes = truth_keys(poses)
    modes = ["sim_improved", "sim_context", "yolo"]
    L = ["# Phase 2 perception check: sim_sensor vs yolo on the same scene\n",
         "Scripted scene (static poses): " + ", ".join(f"{s} {p['pose']}" for s, p in poses.items()) + ".\n",
         f"A signal is **on** at a robot position when present in >= {ON:.0%} of the frames there "
         "(sim_sensor: every camera frame for 4 s, ~63 frames; yolo: 6 frames). "
         "`sim_context` = sim_sensor with the exam context (clock looks and calculators are logged, not signalled).\n",
         "| position | mode | targets on | lookalikes on | other signals on (false) |", "|---|---|---|---|---|"]
    tot = {m: [0, 0, 0] for m in modes}
    for shot, r in rep.items():
        for m in modes:
            on = {k for k, v in r["rate"].get(m, {}).items() if v >= ON}
            t = sorted(k for k in on if k in targets)
            lk = sorted(k for k in on if k in lookalikes)
            fp = sorted(k for k in on if k not in targets and k not in lookalikes)
            tot[m][0] += len(t)
            tot[m][1] += len(lk)
            tot[m][2] += len(fp)
            L.append(f"| {shot} | {m} | {', '.join(t) or '-'} | {', '.join(lk) or '-'} | {', '.join(fp) or '-'} |")
    L.append("\n## Totals over the 6 positions\n")
    L.append("| mode | target signals on | lookalike signals on | false signals on |")
    L.append("|---|---|---|---|")
    for m, (a, b, c) in tot.items():
        L.append(f"| {m} | {a} | {b} | {c} |")
    notes = {shot: r.get("context_notes", {}) for shot, r in rep.items()}
    L.append("\n## Context mode: logged instead of signalled (share of frames)\n")
    for shot, n in notes.items():
        if n:
            L.append(f"* {shot}: " + ", ".join(f"{k} {v:.0%}" for k, v in sorted(n.items())))
    L.append("\n## Recognised objects in the last frame per position\n")
    for shot, r in rep.items():
        L.append(f"* {shot}: {r['recognised_models']}")
    (d / "perception_check.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
