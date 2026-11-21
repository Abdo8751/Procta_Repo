"""Experiment v4 tuning: the head-down cue (hold time; repeated or not), chosen on the 4 v4 tuning exams only.

  python sim/tools/tune_v4.py                         # results/sim_exp4_tune/s1..s4 -> tuning_v4.md / .json

Each tuning run logged every camera frame's detections (signals.jsonl.gz). This tool replays those frames through
PROCTA's rule (sim/pipeline.py Rule: temporal + context + repeat gate + peek counter) with different hold times
for the head-down cue ("looking_down"), each with and without the repeat requirement (a head down alerts only
when the same student is flagged again within 60 s, like a head turn), and scores each with the experiment's
matching (summarize_exp.py).
First it checks that the replay with the run's own setting reproduces the run's alerts exactly.

Choice: the most cheaters caught minus half a false alert (a false alert costs half a missed cheater: the
invigilator walks over for nothing, but nobody is wrongly accused - the phone only shows "behaviour for review");
ties -> the longer hold time (fewer alerts). The robot's walk would change slightly with another setting (it
reacts to PROCTA's open episodes), which a replay cannot show; the test exams are run with the chosen value.
"""

import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT / "sim" / "tools"))
sys.path.insert(0, str(ROOT))

import pipeline as P  # noqa: E402
import summarize_exp as SE  # noqa: E402

HOLDS = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0)
COST_FALSE = 0.5


def frames(run):
    with gzip.open(run / "signals.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            yield d["t"], {(s, e): c for s, e, c in d["ctx"]}, set(d["present"])


def replay(run, hold, tmp, repeat=True, phone_s=1.5):
    """phone_s: the phone hold of the run being replayed (the v4 tuning runs used 1.5 s)."""
    cfg = P.experiment_config(hold, v4=True, phone_s=phone_s)
    rule = P.Rule("procta", cfg, tmp, True, True, True, peeks="procta", repeat_events=P.repeat_events(repeat))
    out = []
    for t, ctx, present in frames(run):
        for a, is_new, _ in rule.step(t, ctx, present):
            if is_new:
                out.append({"track_id": str(a.track_id), "event_type": a.event_type, "t_alert": f"{a.t_alert:.2f}"})
        for key, start, last_on, alerted in getattr(rule.policy, "closed", []):
            if alerted:
                rule.cons.on_episode_end(key, last_on, "hall")
    rule.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/sim_exp4_tune")
    args = ap.parse_args()
    base = ROOT / args.dir
    runs = sorted(d for d in base.glob("s*") if (d / "signals.jsonl.gz").exists())
    if not runs:
        sys.exit(f"no tuning runs with signals.jsonl.gz in {base}")
    SE.RULES = SE.RULES_V3
    tmp = base / "_replay.csv"
    loaded = [SE.load_run(d) for d in runs]
    check = []
    for d, (seed, gt, meta, alerts, _) in zip(runs, loaded):          # the replay reproduces the run
        rep = replay(d, P.LOOKING_DOWN_S, tmp, P.LOOKING_DOWN_REPEAT)
        mine = [(a["track_id"], a["event_type"], a["t_alert"]) for a in rep]
        logged = [(a["track_id"], a["event_type"], a["t_alert"]) for a in alerts["procta"]]
        check.append({"seed": seed, "replay": len(mine), "run": len(logged), "identical": mine == logged})
    table = []
    for hold, repeat in [(h, r) for r in (True, False) for h in HOLDS]:
        caught = inc = false = 0
        minutes = 0.0
        for d, (seed, gt, meta, alerts, _) in zip(runs, loaded):
            rep = replay(d, hold, tmp, repeat)
            sc = SE.score_run(seed, gt, {**meta, "candidates": None}, {r: rep for r in SE.RULES})["procta"]
            caught += sum(i["caught"] for i in sc["incidents"])
            inc += len(sc["incidents"])
            false += sc["false"]
            minutes += sc["minutes"]
        table.append({"hold_s": hold, "repeat": repeat, "caught": caught, "incidents": inc, "false": false,
                      "false_per_min": round(false / minutes, 3), "score": caught - COST_FALSE * false})
    tmp.unlink(missing_ok=True)
    best = max(table, key=lambda r: (r["score"], r["repeat"], r["hold_s"]))   # ties: the stricter setting
    L = ["# Experiment v4 tuning: head-down hold time", "",
         f"Tuning exams: {', '.join(str(c['seed']) for c in check)} (never used for testing). PROCTA's rule replayed on the "
         "logged camera frames of each run.", "",
         "Replay check (setting of the runs, " f"{P.LOOKING_DOWN_S} s, repeat {P.LOOKING_DOWN_REPEAT}): " +
         ", ".join(f"exam {c['seed']}: {c['replay']}/{c['run']} alerts {'identical' if c['identical'] else 'DIFFERENT'}"
                   for c in check), "",
         f"| head-down hold (s) | must be repeated | cheaters caught | false alerts | false alerts / min | "
         f"score (caught - {COST_FALSE} x false) |",
         "|---|---|---|---|---|---|"]
    for r in table:
        mark = " **chosen**" if r is best else ""
        L.append(f"| {r['hold_s']}{mark} | {'yes' if r['repeat'] else 'no'} | {r['caught']}/{r['incidents']} | "
                 f"{r['false']} | {r['false_per_min']} | {r['score']} |")
    L += ["", f"Chosen: {best['hold_s']} s, repeat {'required' if best['repeat'] else 'not required'} "
              "(LOOKING_DOWN_S / LOOKING_DOWN_REPEAT in sim/pipeline.py, set before the test exams)."]
    (base / "tuning_v4.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (base / "tuning_v4.json").write_text(json.dumps({"check": check, "table": table, "chosen": best}, indent=1),
                                         encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
