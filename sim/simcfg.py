"""Run configuration shared by the Webots controllers.

Controllers cannot easily take command-line arguments from the batch runner, so the runner
(or the user) writes sim/run_config.json; missing keys fall back to DEFAULTS.
"""

import json
import sys
from pathlib import Path

SIM = Path(__file__).resolve().parent
ROOT = SIM.parent
CONFIG = SIM / "run_config.json"

DEFAULTS = {
    "mode": "feasibility",        # feasibility | scenario (later phases)
    "out": "results/sim_phase1",  # relative to the repo root
    "quit_when_done": False,      # batch runs quit Webots at the end
    "camera_period_ms": 64,       # head camera update period (~15 Hz)
}


def load():
    cfg = dict(DEFAULTS)
    if CONFIG.exists():
        cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    cfg["out_dir"] = ROOT / cfg["out"]
    cfg["out_dir"].mkdir(parents=True, exist_ok=True)
    return cfg


def add_paths():
    for p in (str(SIM), str(ROOT)):
        if p not in sys.path:
            sys.path.insert(0, p)


def run(main, name):
    """Run a controller main() with stdout/stderr and any traceback in <out>/logs/<name>.log
    (Webots does not pass controller output through when started in batch mode)."""
    import traceback
    cfg = load()
    log_dir = cfg["out_dir"] / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    f = open(log_dir / f"{name}.log", "w", buffering=1, encoding="utf-8")
    sys.stdout = sys.stderr = f
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
    finally:
        f.flush()
