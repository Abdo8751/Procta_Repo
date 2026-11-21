"""Phase 5 batch runner: N scenario seeds x conditions S / A / B / C, each in its own Webots run.

  python sim/tools/run_batch.py                         # test seeds 101-105, all conditions
  python sim/tools/run_batch.py --seeds 101 102 --conditions B C
  python sim/tools/run_batch.py --tuning                # tuning seeds 1-5 instead

Every run plays the identical scenario (same seed) and writes results/sim_eval/<cond>_s<seed>/
(alerts.csv, robot_metrics.json, gt_<seed>.csv, scenario_<seed>.json). Finished runs are skipped,
so an interrupted batch can be restarted. Afterwards: python sim/tools/summarize_sim.py
In-sim displays, evidence images and clips are off in batch runs (speed); decisions are identical.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
ROOT = SIM.parent
sys.path.insert(0, str(SIM))
import scenario as S  # noqa: E402

WEBOTS = Path(os.environ.get("WEBOTS_HOME", r"C:\Program Files\Webots")) / "msys64/mingw64/bin/webots.exe"


def run_one(seed, cond, out_rel, timeout_s, strategy=None, generator=None, students=None):
    out = ROOT / out_rel
    if (out / "robot_metrics.json").exists() and (out / "alerts.csv").exists():
        print(f"  {cond} seed {seed}: done already")
        return True
    cfg = {"mode": "scenario", "seed": seed, "condition": cond, "out": out_rel, "quit_when_done": True,
           "display": False, "evidence": False, "clips": False, "dashboard": False}
    if strategy:
        cfg["strategy"] = strategy
    if generator:
        cfg["generator"] = generator
    if students:
        cfg["students"] = students
    (SIM / "run_config.json").write_text(json.dumps(cfg), encoding="utf-8")
    env = dict(os.environ)
    env["PATH"] = str(ROOT / ".venv" / "Scripts") + os.pathsep + env["PATH"]
    t0 = time.time()
    p = subprocess.Popen([str(WEBOTS), "--batch", "--mode=fast", "--minimize", str(SIM / "worlds/exam_hall.wbt")], env=env)
    try:
        p.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        print(f"  {cond} seed {seed}: TIMEOUT after {timeout_s} s")
        return False
    ok = (out / "robot_metrics.json").exists()
    print(f"  {cond} seed {seed}: {'ok' if ok else 'FAILED'} in {time.time() - t0:.0f} s", flush=True)
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=None)
    ap.add_argument("--tuning", action="store_true", help="use the tuning seeds 1-5")
    ap.add_argument("--n", type=int, default=5, help="number of seeds from the chosen set")
    ap.add_argument("--conditions", nargs="+", default=["S", "A", "B", "C"])
    ap.add_argument("--out", default="results/sim_eval")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--strategy", choices=["overview", "patrol"], help="override sim/configs/robot.json")
    ap.add_argument("--experiment", action="store_true",
                    help="the experiment (sim/experiment.py): condition P, seeds 201-220 (--tuning: 1-4), "
                         "out results/sim_exp/s<seed>")
    ap.add_argument("--experiment3", action="store_true",
                    help="experiment v3: 180 s exams, everyday movements, peek cheater, multiview robot strategy, "
                         "Ahmad & Refik baseline; out results/sim_exp3/s<seed> (--tuning: results/sim_exp3_tune)")
    ap.add_argument("--experiment4", action="store_true",
                    help="experiment v4: realistic students, 240 s, every student busy, many look-alikes, head-down "
                         "cue, candidates.csv; out results/sim_exp4/s<seed> (--tuning: results/sim_exp4_tune)")
    ap.add_argument("--experiment5", action="store_true",
                    help="experiment v5: the v4 exams much busier (8 cheaters, every other student a look-alike, "
                         "everyday movement every ~10 s); settings frozen from v4; out results/sim_exp5")
    ap.add_argument("--students", type=int, default=None,
                    help="seat only this many students (same hall, same cheaters; default out ..._n<N>)")
    args = ap.parse_args()
    if args.experiment5:
        import experiment as E
        seeds = args.seeds or list(E.TUNING_SEEDS if args.tuning else E.TEST_SEEDS)
        out = args.out if args.out != "results/sim_eval" else ("results/sim_exp5_tune" if args.tuning else "results/sim_exp5")
        print(f"experiment v5: seeds {seeds} -> {out}", flush=True)
        failed = [s for s in seeds if not run_one(s, "P", f"{out}/s{s}", args.timeout, "multiview", "experiment5")]
        print(f"finished; failed: {failed or 'none'}")
        return
    if args.experiment4:
        import experiment as E
        seeds = args.seeds or list(E.TUNING_SEEDS if args.tuning else E.TEST_SEEDS)
        out = args.out if args.out != "results/sim_eval" else ("results/sim_exp4_tune" if args.tuning else "results/sim_exp4")
        if args.students and args.out == "results/sim_eval":
            out += f"_n{args.students}"
        print(f"experiment v4: seeds {seeds}, {args.students or 'all'} students -> {out}", flush=True)
        failed = [s for s in seeds if not run_one(s, "P", f"{out}/s{s}", args.timeout, "multiview", "experiment4",
                                                  args.students)]
        print(f"finished; failed: {failed or 'none'}")
        return
    if args.experiment3:
        import experiment as E
        seeds = args.seeds or list(E.TUNING_SEEDS if args.tuning else E.TEST_SEEDS)
        out = args.out if args.out != "results/sim_eval" else ("results/sim_exp3_tune" if args.tuning else "results/sim_exp3")
        if args.students and args.out == "results/sim_eval":
            out += f"_n{args.students}"
        print(f"experiment v3: seeds {seeds}, {args.students or 'all'} students -> {out}")
        failed = [s for s in seeds if not run_one(s, "P", f"{out}/s{s}", args.timeout, "multiview", "experiment3",
                                                  args.students)]
        print(f"finished; failed: {failed or 'none'}")
        return
    if args.experiment:
        import experiment as E
        seeds = args.seeds or list(E.TUNING_SEEDS if args.tuning else E.TEST_SEEDS)
        out = args.out if args.out != "results/sim_eval" else ("results/sim_exp_tune" if args.tuning else "results/sim_exp")
        print(f"experiment: seeds {seeds} -> {out}")
        failed = [s for s in seeds if not run_one(s, "P", f"{out}/s{s}", args.timeout, "overview", "experiment")]
        print(f"finished; failed: {failed or 'none'}")
        return
    seeds = args.seeds or list((S.TUNING_SEEDS if args.tuning else S.TEST_SEEDS)[:args.n])
    print(f"seeds {seeds} x conditions {args.conditions} -> {args.out}")
    failed = []
    for seed in seeds:
        for cond in args.conditions:
            if not run_one(seed, cond, f"{args.out}/{cond}_s{seed}", args.timeout, args.strategy):
                failed.append((cond, seed))
    print(f"finished; failed: {failed or 'none'}")


if __name__ == "__main__":
    main()
