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


def main():
    cfg = simcfg.load()
    out = cfg["out_dir"]
    sup = Supervisor()
    dt = int(sup.getBasicTimeStep())
    cam = sup.getDevice("camera")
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
