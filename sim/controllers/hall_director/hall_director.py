"""Hall director (Supervisor): animates the students and the invigilator, plays scenarios,
measures simulation speed, takes screenshots.

modes (sim/run_config.json "mode"):
  feasibility, perception_check   fixed poses (Phase 1/2 checks); ends when robot_done.flag appears
  scenario                         plays sim/scenario.py for run_config "seed": student poses and
                                   held objects, invigilator walks / hand-overs, dimmed lights, a
                                   bag blocking an aisle; writes scenario_<seed>.json + gt_<seed>.csv;
                                   optional "photos": true photographs events while they happen;
                                   ends at the scenario duration (scenario_done.flag)
Writes into <out>/: perf.json, view_*.jpg, feasibility_poses.json (fixed-pose modes).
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
from controller import Supervisor  # noqa: E402
from geometry import look_at  # noqa: E402

FEASIBILITY_POSES = {
    "R1S2": ("hold_phone", "phone"), "R3S2": ("hold_phone", "phone"), "R5S3": ("hold_phone", "phone"),
    "R2S3": ("head_left", None), "R4S4": ("head_right", None), "R3S5": ("hold_calculator", "calculator"),
    "R2S5": ("pass_right", "paper"), "R4S1": ("raise_hand", None), "R5S6": ("look_clock", None),
    "R1S5": ("head_right", None),
}
JOINT_SPEED = 3.5               # rad/s, how fast students move into a pose
LIVELY = True                  # writing students move a little all the time (head drift, sway)
PHOTOS = {                      # name: (eye, target)
    "overview_back": ((-8.5, -7.3, 3.3), (2.5, 0.5, 0.4)),
    "overview_front": ((8.5, 7.2, 3.2), (-2.0, -1.0, 0.4)),
    "closeup_R1S2_phone": ((6.3, 2.3, 1.35), (4.75, 3.075, 0.95)),
    "closeup_R2S5_pass": ((4.7, -4.1, 1.55), (3.0, -4.1, 1.0)),
    "closeup_R4S1_hand": ((1.0, 3.4, 1.6), (-0.75, 5.125, 1.3)),
    "closeup_front_row": ((6.9, 0.0, 1.4), (4.6, 0.0, 0.95)),          # clothes / hair check
    "closeup_rows_side": ((6.2, -5.6, 1.6), (2.5, -1.0, 0.9)),
}


class Students:
    """Pose targets per seat; joints move towards them at JOINT_SPEED; only changed fields are written."""

    def __init__(self, sup):
        self.nodes = {s: sup.getFromDef(f"S_{s}") for s in H.all_seat_ids()}
        self.nodes = {s: n for s, n in self.nodes.items() if n is not None}
        self.fields, self.cur, self.target, self.item = {}, {}, {}, {}
        self.human = False            # v4 scenarios ("realistic_students"): eased, per-student movement
        self.pace, self.amp = {}, {}
        for seat in self.nodes:
            import random
            r = random.Random(f"human-{seat}")
            self.pace[seat] = r.uniform(2.0, 4.6)        # rad/s: some students move briskly, some slowly
            self.amp[seat] = r.choice((0.6, 0.9, 1.0, 1.2, 1.6))   # calm ... fidgety
            self.cur[seat] = {k: 0.0 for k in H.WRITING}
            self.set_pose(seat, "writing", None, instant=True)

    def _f(self, seat, name):
        key = (seat, name)
        if key not in self.fields:
            self.fields[key] = self.nodes[seat].getField(name)
        return self.fields[key]

    def set_pose(self, seat, pose, item=None, instant=False):
        if seat not in self.nodes:
            return
        self.target[seat] = {**H.WRITING, **H.POSES[pose]}
        if self.item.get(seat, "?") != item:
            for it in H.ITEMS:
                self._f(seat, f"{it}Scale").setSFVec3f([1, 1, 1] if it == item else [0.001] * 3)
            self.item[seat] = item
        if instant:
            self._move(seat, 10.0)

    def _move(self, seat, dt, wobble=0.0, offsets=None):
        lim, cur = (self.pace[seat] if self.human else JOINT_SPEED) * dt, self.cur[seat]
        gain = min(1.0, 6.0 * dt)                        # human: ease out (fast start, slow settle)
        for k, a in self.target[seat].items():
            if k == "rightElbow":
                a += wobble
            if offsets:
                a += offsets.get(k, 0.0)
            d = a - cur[k]
            if abs(d) > 1e-3:
                step = d * gain if self.human and dt < 1.0 else d
                cur[k] += max(-lim, min(lim, step))
                self._f(seat, k).setSFFloat(cur[k])

    @staticmethod
    def alive(t, k):
        """Small continuous movements of a writing student (head drifts, looks up from the paper, sways):
        smooth, different per student, well below the head-turn threshold."""
        return {"headYaw": 0.10 * math.sin(0.37 * t + 1.3 * k) + 0.05 * math.sin(1.27 * t + 2.1 * k),
                "headPitch": 0.07 * math.sin(0.51 * t + 1.7 * k) - 0.06 * max(0.0, math.sin(0.11 * t + k)),
                "torsoLean": 0.035 * math.sin(0.23 * t + 0.9 * k)}

    def alive_human(self, t, k, seat, writing=True):
        """v4: the same drift scaled by the student's temperament, plus breathing, an occasional look up from the
        paper (thinking), small restless head movements; students keep moving a little in every pose."""
        a = self.amp[seat]
        base = self.alive(t, k) if writing else {"headYaw": 0.04 * math.sin(0.8 * t + k), "headPitch": 0.03 * math.sin(1.1 * t + 2 * k)}
        out = {j: v * a for j, v in base.items()}
        think = max(0.0, math.sin(0.043 * t + 2.3 * k)) ** 14            # a few seconds every ~2 min
        out["headPitch"] = out.get("headPitch", 0.0) - (0.42 * think if writing else 0.0)
        out["headYaw"] = out.get("headYaw", 0.0) + 0.05 * a * math.sin(0.93 * t + 3.1 * k) * (writing or 0.5)
        out["torsoLean"] = out.get("torsoLean", 0.0) + 0.012 * math.sin(1.6 * t + k)    # breathing
        return out

    def step(self, dt, t, idle=()):
        for k, seat in enumerate(self.target):
            if self.human:
                w = 0.06 * self.amp[seat] * math.sin((1.6 + 0.4 * self.amp[seat]) * t + k)
                self._move(seat, dt, w if seat in idle else 0.0, self.alive_human(t, k, seat, seat in idle))
            elif seat in idle:
                self._move(seat, dt, 0.08 * math.sin(2.1 * t + k), self.alive(t, k) if LIVELY else None)
            else:
                self._move(seat, dt)


class Invigilator:
    """Pedestrian model moved along the scenario path, with a simple gait while walking."""
    LEGS = ("leftLegAngle", "rightLegAngle", "leftLowerLegAngle", "rightLowerLegAngle", "leftArmAngle", "rightArmAngle")

    def __init__(self, sup):
        self.node = sup.getFromDef("INVIGILATOR")
        self.tf = self.node.getField("translation")
        self.rf = self.node.getField("rotation")
        self.f = {k: self.node.getField(k) for k in self.LEGS}
        self.phase = 0.0

    def set(self, x, y, heading, walking, dt):
        self.tf.setSFVec3f([x, y, 1.27])
        self.rf.setSFRotation([0, 0, 1, heading])
        self.phase = self.phase + 2 * math.pi * 0.9 * dt if walking else 0.0
        s = math.sin(self.phase) if walking else 0.0
        vals = (0.45 * s, -0.45 * s, 0.6 * max(0, -s), 0.6 * max(0, s), -0.3 * s, 0.3 * s)
        for k, v in zip(self.LEGS, vals):
            self.f[k].setSFFloat(v)


def take_photos(sup, cam, out, shots):
    """Clean screenshots (no overlays) from a camera the director carries around."""
    import cv2
    import numpy as np
    node = sup.getSelf()
    tf, rf = node.getField("translation"), node.getField("rotation")
    dt = int(sup.getBasicTimeStep())
    keep = (tf.getSFVec3f(), rf.getSFRotation())
    for name, (eye, tgt) in shots.items():
        tf.setSFVec3f(list(eye))
        rf.setSFRotation(list(look_at(eye, tgt)))
        for _ in range(max(2, 64 // dt + 1)):
            sup.step(dt)
        img = np.frombuffer(cam.getImage(), np.uint8).reshape(cam.getHeight(), cam.getWidth(), 4)[:, :, :3]
        cv2.imwrite(str(out / f"{name}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    tf.setSFVec3f(keep[0])
    rf.setSFRotation(keep[1])


def event_photo(ev):
    """Camera in the nearest aisle, in front of and beside the seat, looking at the student(s)."""
    sx, sy = H.student_xy(ev.seat)
    if ev.partner:
        py = H.student_xy(ev.partner)[1]
        return (sx + 2.4, (sy + py) / 2, 1.6), (sx, (sy + py) / 2, 1.0)
    gy = min(H.GAP_Y + H.SIDE_AISLE_Y, key=lambda g: abs(g - sy))
    return (sx + 1.6, gy, 1.5), (sx, sy, 1.05)


class Scene:
    """Lights and the aisle blockage."""

    def __init__(self, sup):
        self.sup = sup
        self.lights = []
        for name in ["MAIN_LIGHT"] + [f"LAMP_{i}" for i in range(40)]:
            n = sup.getFromDef(name)
            if n is not None:
                f = n.getField("intensity")
                self.lights.append((f, f.getSFFloat()))
        self.level = 1.0
        self.blocks = {}

    def set_level(self, level):
        if abs(level - self.level) > 1e-3:
            for f, base in self.lights:
                f.setSFFloat(base * level)
            self.level = level

    def block(self, i, b, on):
        if on and i not in self.blocks:
            root = self.sup.getRoot().getField("children")
            root.importMFNodeFromString(-1, f'DEF BLOCK_{i} Solid {{ translation {b["x"]} {b["y"]} 0 name "bag {i}" '
                                            f'model "obstacle" recognitionColors [ 0.5 0.3 0.1 ] children [ Pose {{ translation 0 0 0.22 children [ Shape {{ '
                                            f'appearance PBRAppearance {{ baseColor 0.25 0.15 0.08 roughness 0.8 metalness 0 }} '
                                            f'geometry Box {{ size 0.45 0.55 0.44 }} }} ] }} ] }}')
            self.blocks[i] = self.sup.getFromDef(f"BLOCK_{i}")
        elif not on and i in self.blocks:
            self.blocks.pop(i).remove()


def main():
    cfg = simcfg.load()
    out = cfg["out_dir"]
    sup = Supervisor()
    dt_ms = int(sup.getBasicTimeStep())
    dt = dt_ms / 1000
    students = Students(sup)
    invig = Invigilator(sup)
    scene = Scene(sup)
    photo = sup.getDevice("photo")
    print(f"[director] {len(students.nodes)} students found, mode {cfg['mode']}")
    static_poses = cfg["mode"] in ("feasibility", "perception_check")
    scn, pending_photos = None, []
    busy = set()
    if static_poses:
        for seat, (pose, item) in FEASIBILITY_POSES.items():
            students.set_pose(seat, pose, item, instant=True)
            busy.add(seat)
            if pose == "pass_right":             # the right-hand neighbour reaches for the sheet
                students.set_pose(H.neighbour(seat, "right"), "pass_left", instant=True)
                busy.add(H.neighbour(seat, "right"))
        (out / "feasibility_poses.json").write_text(json.dumps(
            {s: {"pose": p, "item": i, "head": H.head_xyz(s)} for s, (p, i) in FEASIBILITY_POSES.items()},
            indent=1), encoding="utf-8")
        photo.enable(64)
        for _ in range(int(1000 / dt_ms)):                # 1 s for the poses to settle
            sup.step(dt_ms)
        take_photos(sup, photo, out, {f"view_t1_{k}": v for k, v in PHOTOS.items()})
        photo.disable()
    elif cfg["mode"] == "scenario":
        import scenario as S
        scn = S.resolve(cfg)
        absent = [s for s in students.nodes if s not in H.seat_ids()]
        students.human = bool(getattr(scn, "meta", {}).get("human_motion"))
        for i, s in enumerate(absent):                    # fewer students: their desks stay, empty; the model is
            node = students.nodes.pop(s)                  # parked far outside the hall (beyond the camera's 14 m)
            node.getField("translation").setSFVec3f([200.0 + 2 * i, 200.0, 0.0])
        if absent:
            print(f"[director] {len(students.nodes)} students seated, {len(absent)} desks empty")
        scn.write(out)
        print(f"[director] scenario seed {scn.seed}: {len(scn.events)} events, {scn.duration:.0f} s")
        if cfg.get("photos"):
            evs = sorted(scn.events, key=lambda e: e.start)
            pending_photos = [((e.start + e.end) / 2, e) for e in evs[:: max(1, len(evs) // 8)]]
            pending_photos.sort(key=lambda p: p[0])
            photo.enable(64)

    movie = cfg.get("movie")                      # demo video: follow-cam on the robot, displays as overlays
    if movie:
        g1 = sup.getFromDef("G1")
        view = sup.getFromDef("VIEW")
        vpos, vori = view.getField("position"), view.getField("orientation")
        Path(movie).parent.mkdir(parents=True, exist_ok=True)
        sup.movieStartRecording(str(movie), 1280, 720, 0, 90, 1, False)
        cam_xy = None
    t0_wall, t0_sim, steps, perf_written = time.time(), sup.getTime(), 0, False
    while sup.step(dt_ms) != -1:
        t = sup.getTime()
        steps += 1
        idle = set(students.nodes) - busy
        if scn is not None:
            want = {s: ("writing", None) for s in students.nodes}
            for e in scn.active(t):
                want[e.seat] = (e.pose, e.item)
                if e.partner:
                    want[e.partner] = (e.partner_pose, None)
            for seat, (pose, item) in want.items():
                if students.target.get(seat) != {**H.WRITING, **H.POSES[pose]} or students.item.get(seat) != item:
                    students.set_pose(seat, pose, item)
            idle = {s for s, (p, _) in want.items() if p == "writing"}
            x, y, head, walking = S.invigilator_pose(scn, t)
            invig.set(x, y, head, walking, dt)
            scene.set_level(min([L["level"] for L in scn.lights if L["start"] <= t < L["end"]] or [1.0]))
            for i, b in enumerate(scn.blockages):
                scene.block(i, b, b["start"] <= t < b["end"])
            while pending_photos and t >= pending_photos[0][0]:
                _, e = pending_photos.pop(0)
                students.step(10.0, t, idle)              # finish the pose before the photo
                eye, tgt = event_photo(e)
                take_photos(sup, photo, out, {f"scen{scn.seed}_{t:05.1f}s_{e.kind}_{e.seat}": (eye, tgt)})
        if movie:
            gx, gy, _ = g1.getPosition()
            o = g1.getOrientation()
            yaw = math.atan2(o[3], o[0])
            want_xy = (gx - 3.2 * math.cos(yaw) + 1.2 * math.sin(yaw), gy - 3.2 * math.sin(yaw) - 1.2 * math.cos(yaw))
            want_xy = (min(max(want_xy[0], H.X_MIN + 0.4), H.X_MAX - 0.4),      # stay inside the hall
                       min(max(want_xy[1], H.Y_MIN + 0.4), H.Y_MAX - 0.4))      # (P0 is 2.5 m from the front wall)
            cam_xy = want_xy if cam_xy is None else tuple(c + 0.04 * (w - c) for c, w in zip(cam_xy, want_xy))
            eye = (cam_xy[0], cam_xy[1], 2.9)
            vpos.setSFVec3f(list(eye))
            vori.setSFRotation(list(look_at(eye, (gx + 2.5 * math.cos(yaw), gy + 2.5 * math.sin(yaw), 0.9))))
        if steps % 4 == 0:                       # field writes are Supervisor round trips: ~8 Hz animation
            students.step(4 * dt, t, idle)
        if not perf_written and t - t0_sim >= 20.0:
            wall = time.time() - t0_wall
            perf = {"sim_s": round(t - t0_sim, 2), "wall_s": round(wall, 2),
                    "realtime_factor": round((t - t0_sim) / wall, 3),
                    "world_steps_per_s": round(steps / wall, 1), "basic_time_step_ms": dt_ms,
                    "students": len(students.nodes), "mode": cfg["mode"]}
            (out / "perf.json").write_text(json.dumps(perf, indent=1), encoding="utf-8")
            print(f"[director] speed: {perf}")
            perf_written = True
        if static_poses and (out / "robot_done.flag").exists() and perf_written:
            (out / "robot_done.flag").unlink()
            if cfg["quit_when_done"]:
                sup.simulationQuit(0)
            break
        if scn is not None and t >= scn.duration:
            (out / "scenario_done.flag").write_text(str(scn.seed), encoding="utf-8")
            print(f"[director] scenario {scn.seed} finished at {t:.1f} s")
            if movie:
                sup.movieStopRecording()
                while not sup.movieIsReady() and sup.step(dt_ms) != -1:
                    pass
                print(f"[director] movie {'FAILED' if sup.movieFailed() else 'saved'}: {movie}")
            if cfg["quit_when_done"]:
                sup.simulationQuit(0)
            break


if __name__ == "__main__":
    simcfg.run(main, "hall_director")
