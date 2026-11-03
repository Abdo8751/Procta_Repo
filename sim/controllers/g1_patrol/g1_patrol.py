"""Unitree G1 controller. Phase 1 (mode "feasibility"): walk to 3 aisle positions and save
head-camera frames (+ exact camera pose) for the perception feasibility check.

Writes into <out>/: g1_<shot>.png and g1_<shot>.json (camera position, rotation, fov, size,
robot pose), robot_done.flag when finished.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import simcfg  # noqa: E402

simcfg.add_paths()
import cv2  # noqa: E402
import math  # noqa: E402

import hall_layout as H  # noqa: E402
from controller import Supervisor  # noqa: E402
from robot_interface import WebotsG1  # noqa: E402

A1 = H.INNER_AISLE_Y[0]
# (waypoints to walk, then shots: name, torso yaw)
FEASIBILITY_PLAN = [
    ([(H.BACK_AISLE_X, 0.0, 0.0), (H.BACK_AISLE_X, A1, 0.0)], [("A_back_aisle", 0.0)]),
    ([(2.0, A1, math.pi)], [("B_mid_aisle", 0.0), ("B_mid_aisle_torso_left", -0.6), ("B_mid_aisle_torso_right", 0.6)]),
    ([(H.FRONT_AISLE_X, A1, math.pi)], [("C_front", 0.0), ("C_front_torso", -0.5)]),
]


def save_shot(g1, out, name):
    img = g1.camera_frame()
    pos, ori = g1.camera_pose()
    cv2.imwrite(str(out / f"g1_{name}.png"), img)
    meta = {"camera_position": list(pos), "camera_rotation": list(ori), "fov": g1.cam.getFov(),
            "width": g1.cam.getWidth(), "height": g1.cam.getHeight(), "robot_pose": list(g1.pose()),
            "torso_yaw": g1.torso_yaw(), "t": g1.time()}
    (out / f"g1_{name}.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"[g1] saved {name} at pose {tuple(round(c, 2) for c in g1.pose())}")


def wait(g1, seconds):
    t_end = g1.time() + seconds
    while g1.time() < t_end:
        if not g1.step():
            return False
    return True


def main():
    cfg = simcfg.load()
    out = cfg["out_dir"]
    g1 = WebotsG1(Supervisor(), camera_period_ms=cfg["camera_period_ms"])
    if cfg["mode"] != "feasibility":
        while g1.step():
            pass
        return
    wait(g1, 2.0)
    t0 = g1.time()
    for waypoints, shots in FEASIBILITY_PLAN:
        for (x, y, yaw) in waypoints:
            g1.move_to(x, y, yaw)
            while g1.is_moving():
                if not g1.step():
                    return
        for name, torso in shots:
            g1.turn_torso(torso)
            wait(g1, 2.0)
            save_shot(g1, out, name)
        g1.turn_torso(0.0)
    print(f"[g1] route done in {g1.time() - t0:.1f} s sim, walked {g1.distance_walked:.1f} m")
    (out / "robot_done.flag").write_text("done", encoding="utf-8")
    while g1.step():
        pass


if __name__ == "__main__":
    simcfg.run(main, "g1_patrol")
