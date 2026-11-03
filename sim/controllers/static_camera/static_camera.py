"""Static front-wall camera (baseline S). Phase 1: saves one frame + camera pose at t = 3 s and keeps
rendering (so the speed measurement includes it)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import simcfg  # noqa: E402

simcfg.add_paths()
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from controller import Supervisor  # noqa: E402


def run_static(sup, cam, cfg, out):
    """Condition S: the static front camera with temporal confirmation (no robot)."""
    import scenario as S
    from hud import draw_hud, to_display
    from perception import SimSensor, seen_from_webots
    from pipeline import Pipeline
    dt = int(sup.getBasicTimeStep())
    period = cam.getSamplingPeriod() / 1000
    cam.recognitionEnable(cam.getSamplingPeriod())
    node = sup.getFromDevice(cam._tag)
    seed = cfg.get("seed", 1) if isinstance(cfg.get("seed", 1), int) else 1
    sensor = SimSensor(mode="context", seed=seed, dt=period)
    pipe = Pipeline("S", out, seed, simcfg.ROOT / "results", evidence=cfg.get("evidence", True),
                    clips=cfg.get("clips", True), camera="static front camera",
                    resolution=f"{cam.getWidth()}x{cam.getHeight()}")
    show = cfg.get("display", True) or sup.simulationGetMode() != sup.SIMULATION_MODE_FAST
    hud = sup.getDevice("hud") if show else None
    pos = tuple(node.getPosition())
    last = -1.0
    try:
        duration = S.resolve(cfg).duration
        while sup.step(dt) != -1 and sup.getTime() < duration - 0.2:
            t = sup.getTime()
            if t - last < period - 1e-6:
                continue
            last = t
            ori = node.getOrientation()
            perc = sensor(seen_from_webots(cam.getRecognitionObjects(), pos, ori), pos, t)
            frame = np.frombuffer(cam.getImage(), np.uint8).reshape(cam.getHeight(), cam.getWidth(), 4)[:, :, :3]
            alerted = {r[1] for r in pipe.records}
            img = draw_hud(frame, perc.dets, pipe.episodes(), pipe.records, "STATIC", "front camera", "S", t,
                           None, alerted)
            pipe.step(t, perc, img, (pos[0], pos[1], 3.1416), "front wall", "STATIC")
            if hud is not None:
                to_display(hud, img)
    finally:
        pipe.close(sup.getTime(), {"condition": "S", "alerts": pipe.n_alerts})
    (out / "robot_done.flag").write_text("done", encoding="utf-8")


def main():
    cfg = simcfg.load()
    out = cfg["out_dir"]
    sup = Supervisor()
    dt = int(sup.getBasicTimeStep())
    cam = sup.getDevice("camera")
    if cfg["mode"] == "scenario":
        if cfg.get("condition", "C") == "S":
            cam.enable(64)
            run_static(sup, cam, cfg, out)
        while sup.step(dt) != -1:              # other conditions: camera off (saves rendering)
            pass
        return
    cam.enable(max(dt, 64))
    saved = False
    while sup.step(dt) != -1:
        if not saved and sup.getTime() >= 3.0:
            img = np.frombuffer(cam.getImage(), np.uint8).reshape(cam.getHeight(), cam.getWidth(), 4)[:, :, :3]
            cv2.imwrite(str(out / "static_front.png"), img)
            n = sup.getFromDevice(cam._tag)
            meta = {"camera_position": list(n.getPosition()), "camera_rotation": list(n.getOrientation()),
                    "fov": cam.getFov(), "width": cam.getWidth(), "height": cam.getHeight(), "t": sup.getTime()}
            (out / "static_front.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
            print("[static] saved static_front.png")
            saved = True


if __name__ == "__main__":
    simcfg.run(main, "static_camera")
