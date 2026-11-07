"""One command to run the simulation with your own scenario and settings.

  python sim/run.py --scenario sim/scenarios/example.json --condition C --watch   # watch it in Webots
  python sim/run.py --scenario sim/scenarios/example.json --condition S A B C     # fast, then a score table
  python sim/run.py --seed 103 --condition B                                      # a generated scenario
  python sim/run.py --scenario sim/scenarios/showcase_exp.json --condition P --watch   # experiment: 3 rules, 1 run
  python sim/run.py --new-scenario sim/scenarios/mine.json --seed 7               # editable copy of seed 7
  python sim/run.py --check sim/scenarios/mine.json                               # validate a scenario file

What you can edit:
  sim/scenarios/*.json   what happens in the exam (see sim/scenario_files.py for every event kind)
  sim/configs/hall.json  rows, seats, desk size, gap ...   (the world is rebuilt automatically)
  sim/configs/robot.json strategy overview / patrol, speeds, camera, sweeps, active re-observation
  sim/configs/sensor.json noise model of the simulated detector
Results: results/sim_runs/<scenario>_<condition>/ (alerts.csv, robot_metrics.json, gt_*.csv);
alerts also appear in the dashboard (python scripts/dashboard.py).
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

SIM = Path(__file__).resolve().parent
ROOT = SIM.parent
sys.path.insert(0, str(SIM))
sys.path.insert(0, str(ROOT))

WEBOTS = Path(os.environ.get("WEBOTS_HOME", r"C:\Program Files\Webots")) / "msys64/mingw64/bin/webots.exe"
WORLD = SIM / "worlds/exam_hall.wbt"


def rebuild_world_if_needed():
    cfgs = [SIM / "configs" / f for f in ("hall.json", "robot.json")] + [SIM / "hall_layout.py", SIM / "tools/build_world.py"]
    newest = max((p.stat().st_mtime for p in cfgs if p.exists()), default=0)
    if not WORLD.exists() or WORLD.stat().st_mtime < newest:
        print("hall / robot settings changed: rebuilding the world")
        subprocess.run([sys.executable, str(SIM / "tools/build_world.py")], check=True)


def run(cfg, watch, timeout=1800):
    (SIM / "run_config.json").write_text(json.dumps(cfg), encoding="utf-8")
    env = dict(os.environ)
    env["PATH"] = str(ROOT / ".venv" / "Scripts") + os.pathsep + env["PATH"]
    args = [str(WEBOTS), str(WORLD)] if watch else [str(WEBOTS), "--batch", "--mode=fast", "--minimize", str(WORLD)]
    t0 = time.time()
    p = subprocess.Popen(args, env=env)
    try:
        p.wait(timeout=None if watch else timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        print("timeout")
    return time.time() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scenario", help="editable scenario file (sim/scenarios/*.json)")
    ap.add_argument("--seed", type=int, help="generated scenario (tuning seeds 1-5, test seeds 101-110)")
    ap.add_argument("--condition", nargs="+", default=["C"], choices=["S", "A", "B", "C", "P"])
    ap.add_argument("--strategy", choices=["overview", "patrol"], help="override robot.json")
    ap.add_argument("--watch", action="store_true", help="open Webots, real time, in-sim displays on")
    ap.add_argument("--out", default="results/sim_runs")
    ap.add_argument("--new-scenario", metavar="FILE", help="write an editable scenario (from --seed, else the example)")
    ap.add_argument("--check", metavar="FILE", help="validate a scenario file and print its ground truth")
    ap.add_argument("--init-configs", action="store_true", help="write sim/configs/*.json with all defaults")
    args = ap.parse_args()

    import scenario as S
    import scenario_files as F
    import settings
    if args.init_configs:
        settings.write_defaults()
        print(f"-> {settings.CONFIGS}")
        return
    if args.new_scenario:
        if Path(args.new_scenario).exists():
            sys.exit(f"{args.new_scenario} exists - choose another name")
        src = S.generate(args.seed) if args.seed is not None else F.load(SIM / "scenarios/example.json")
        print(f"-> {F.save(src, args.new_scenario)}")
        return
    if args.check:
        scn = F.load(args.check)
        print(f"{args.check}: OK, {scn.duration:.0f} s, {len(scn.events)} events, {len(scn.invigilator)} invigilator moves")
        for row in scn.ground_truth():
            print("  ", ",".join(str(x) for x in row))
        return
    if not args.scenario and args.seed is None:
        args.scenario = str(SIM / "scenarios/example.json")
    if args.scenario:
        F.load(args.scenario)                                # validate before starting Webots
        name = Path(args.scenario).stem
    else:
        name = f"seed{args.seed}"
    rebuild_world_if_needed()
    dirs = []
    for cond in args.condition:
        rel = f"{args.out}/{name}_{cond}{'_' + args.strategy if args.strategy else ''}"
        cfg = {"mode": "scenario", "condition": cond, "out": rel, "quit_when_done": not args.watch,
               "display": True if args.watch else False, "evidence": True, "clips": args.watch}
        if args.scenario:
            cfg["scenario"] = str(Path(args.scenario).resolve())
        else:
            cfg["seed"] = args.seed
        if args.strategy:
            cfg["strategy"] = args.strategy
        print(f"condition {cond} -> {rel}{' (Webots window - close it when done)' if args.watch else ''}")
        wall = run(cfg, args.watch)
        print(f"   {wall:.0f} s")
        dirs.append(ROOT / rel)
    if not args.watch:
        from tools.eval_run import score
        duration = S.resolve({"scenario": args.scenario} if args.scenario else {"seed": args.seed}).duration
        print("\n| condition | events caught | alerts | false | precision | recall | false/h |")
        print("|---|---|---|---|---|---|---|")
        for cond, d in zip(args.condition, dirs):
            if not (d / "alerts.csv").exists():
                print(f"| {cond} | run failed - see {d / 'logs'} |")
                continue
            m, _ = score(d, duration=duration)
            a = m["ALL"]
            f = (lambda x: "-" if x != x else f"{x:.2f}")
            print(f"| {cond} | {a['detected']}/{a['target_episodes']} | {a['alerts']} | {a['false_alerts']} | "
                  f"{f(a['precision'])} | {f(a['recall'])} | {a['false_alerts_per_hour']:.0f} |")


if __name__ == "__main__":
    main()
