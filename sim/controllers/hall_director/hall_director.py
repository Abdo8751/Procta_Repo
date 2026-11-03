"""Hall director (Supervisor): animates the 30 students, measures simulation speed, exports
screenshots. Phase 1 (mode "feasibility"): a fixed set of poses for the perception check.

Writes into <out>/:
  feasibility_poses.json   which student does what (ground truth for the feasibility check)
  perf.json                simulation speed with all students + robot camera + static camera
  view_*.jpg               screenshots of the 3D view
"""

import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import simcfg  # noqa: E402

simcfg.add_paths()
import hall_layout as H  # noqa: E402
from geometry import look_at  # noqa: E402
from controller import Supervisor  # noqa: E402

FEASIBILITY_POSES = {
    "R1S2": ("hold_phone", "phone"), "R3S2": ("hold_phone", "phone"), "R5S3": ("hold_phone", "phone"),
    "R2S3": ("head_left", None), "R4S4": ("head_right", None), "R3S5": ("hold_calculator", "calculator"),
    "R2S5": ("pass_right", "paper"), "R4S1": ("raise_hand", None), "R5S6": ("look_clock", None),
    "R1S5": ("head_right", None),
}


class Students:
    def __init__(self, sup):
        self.nodes = {s: sup.getFromDef(f"S_{s}") for s in H.seat_ids()}
        self.nodes = {s: n for s, n in self.nodes.items() if n is not None}
        self.fields = {}

    def _f(self, seat, name):
        key = (seat, name)
        if key not in self.fields:
            self.fields[key] = self.nodes[seat].getField(name)
        return self.fields[key]

    def set_pose(self, seat, pose, item=None):
        if seat not in self.nodes:
            return
        angles = {**H.WRITING, **H.POSES[pose]}
        for k, a in angles.items():
            self._f(seat, k).setSFFloat(a)
        for it in H.ITEMS:
            self._f(seat, f"{it}Scale").setSFVec3f([1, 1, 1] if it == item else [0.001] * 3)


PHOTOS = {                                        # name: (eye, target)
    "overview_back": ((-8.5, -7.3, 3.3), (2.5, 0.5, 0.4)),
    "overview_front": ((8.5, 7.2, 3.2), (-2.0, -1.0, 0.4)),
    "closeup_R1S2_phone": ((6.3, 2.3, 1.35), (4.75, 3.075, 0.95)),
    "closeup_R2S5_pass": ((4.7, -4.1, 1.55), (3.0, -4.1, 1.0)),
    "closeup_R4S1_hand": ((1.0, 3.4, 1.6), (-0.75, 5.125, 1.3)),
}


def take_photos(sup, cam, out, tag):
    """Clean screenshots (no overlays) from a camera the director carries around."""
    import cv2
    import numpy as np
    node = sup.getSelf()
    tf, rf = node.getField("translation"), node.getField("rotation")
    dt = int(sup.getBasicTimeStep())
    keep = (tf.getSFVec3f(), rf.getSFRotation())
    for name, (eye, tgt) in PHOTOS.items():
        tf.setSFVec3f(list(eye))
        rf.setSFRotation(list(look_at(eye, tgt)))
        for _ in range(max(2, 64 // dt + 1)):
            sup.step(dt)
        img = np.frombuffer(cam.getImage(), np.uint8).reshape(cam.getHeight(), cam.getWidth(), 4)[:, :, :3]
        cv2.imwrite(str(out / f"view_{tag}_{name}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    tf.setSFVec3f(keep[0])
    rf.setSFRotation(keep[1])


def main():
    cfg = simcfg.load()
    out = cfg["out_dir"]
    sup = Supervisor()
    dt = int(sup.getBasicTimeStep())
    students = Students(sup)
    print(f"[director] {len(students.nodes)} students found")
    for seat in students.nodes:
        students.set_pose(seat, "writing")
    static_poses = cfg["mode"] in ("feasibility", "perception_check")
    if static_poses:
        for seat, (pose, item) in FEASIBILITY_POSES.items():
            students.set_pose(seat, pose, item)
            if pose == "pass_right":             # the right-hand neighbour reaches for the sheet
                students.set_pose(H.neighbour(seat, "right"), "pass_left")
        (out / "feasibility_poses.json").write_text(json.dumps(
            {s: {"pose": p, "item": i, "head": H.head_xyz(s)} for s, (p, i) in FEASIBILITY_POSES.items()},
            indent=1), encoding="utf-8")

    # simulation speed: sim seconds per wall second over a 20 s window, students idle-animating
    photo = sup.getDevice("photo")
    photo.enable(64)
    busy = set(FEASIBILITY_POSES) | {H.neighbour(s, "right") for s, (p, _) in FEASIBILITY_POSES.items() if p == "pass_right"}
    idle = [s for s in students.nodes if s not in busy] if static_poses else list(students.nodes)
    for _ in range(int(1000 / dt)):                # 1 s for the poses to settle
        sup.step(dt)
    take_photos(sup, photo, out, "t1")
    photo.disable()
    t0_wall, t0_sim, steps = time.time(), sup.getTime(), 0
    perf_written = False
    while sup.step(dt) != -1:
        t = sup.getTime()
        steps += 1
        # light idle motion (writing hand) on every student without a scripted pose, at ~8 Hz
        # (each field write is a Supervisor round trip; per-step updates cost ~30 % speed)
        for k, seat in enumerate(idle if steps % 4 == 0 else ()):
            students._f(seat, "rightElbow").setSFFloat(-1.05 + 0.08 * math.sin(2.1 * t + k))
        if not perf_written and t - t0_sim >= 20.0:
            wall = time.time() - t0_wall
            perf = {"sim_s": round(t - t0_sim, 2), "wall_s": round(wall, 2),
                    "realtime_factor": round((t - t0_sim) / wall, 3),
                    "world_steps_per_s": round(steps / wall, 1), "basic_time_step_ms": dt,
                    "students": len(students.nodes)}
            (out / "perf.json").write_text(json.dumps(perf, indent=1), encoding="utf-8")
            print(f"[director] speed: {perf}")
            perf_written = True
        if static_poses and (out / "robot_done.flag").exists() and perf_written:
            (out / "robot_done.flag").unlink()
            if cfg["quit_when_done"]:
                sup.simulationQuit(0)
            break


if __name__ == "__main__":
    simcfg.run(main, "hall_director")
