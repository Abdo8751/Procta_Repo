"""Unitree G1 controller.

mode "feasibility" (Phase 1): walk to 3 aisle positions and save head-camera frames (+ exact
    camera pose) for the perception feasibility check -> <out>/g1_<shot>.png / .json
mode "perception_check" (Phase 2): same positions; at each, run both perception modes for 4 s
    (sim_sensor on every camera frame, yolo on 6 frames) -> <out>/perception_check.json
robot_done.flag is written when finished (the director then ends the run).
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


def save_annotated(img, res, path, title):
    """Camera frame with the sim_sensor detections of that frame (seat ids, labels, confidences)."""
    img = img.copy()
    for d in res.dets:
        u, v = map(int, d["uv"])
        w, h = (max(int(x), 6) for x in d["size_px"])
        col = {"student": (0, 200, 0), "phone": (0, 0, 255), "phone?": (0, 140, 255)}.get(d["label"], (255, 0, 255))
        cv2.rectangle(img, (u - w // 2, v - h // 2), (u + w // 2, v + h // 2), col, 1 if d["label"] == "student" else 2)
        txt = d["seat"] if d["label"] == "student" else f"{d['label']} {d['conf']:.2f}"
        cv2.putText(img, txt, (u - w // 2, v - h // 2 - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.4, col, 1)
    cv2.putText(img, f"G1 head camera - sim_sensor (context) - {title}", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                (255, 255, 255), 2)
    cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, 88])


def perception_check(g1, out):
    """Both perception modes at the feasibility positions; per (shot, mode, signal key) the share
    of processed frames in which the signal was on."""
    from collections import Counter

    from perception import SimSensor, YoloPerception, seen_from_webots
    from procta.config import Config
    from procta.context import ExamContext
    ctx = ExamContext.load(simcfg.SIM / "configs/exam_context_sim.json")
    cam = g1.cam
    cam.recognitionEnable(cam.getSamplingPeriod())
    sensors = {m: SimSensor(mode=m, seed=1, dt=cam.getSamplingPeriod() / 1000) for m in ("improved", "context")}
    ycfg = Config(imgsz=960, det_imgsz=960, det_frame_skip=1, async_objects=False, phone_conf=0.15,
                  pose_model=str(simcfg.ROOT / "models/yolov8n-pose.pt"), det_model=str(simcfg.ROOT / "models/yolov8n.pt"))
    yolo = YoloPerception(ycfg, "context", ctx, ctx.observation_points[0])
    report = {}
    wait(g1, 2.0)
    for waypoints, shots in FEASIBILITY_PLAN:
        for (x, y, yaw) in waypoints:
            g1.move_to(x, y, yaw)
            while g1.is_moving():
                if not g1.step():
                    return
        for name, torso in shots:
            g1.turn_torso(torso)
            wait(g1, 1.5)
            yolo.set_point(ctx.observation_points[0])
            counts = {m: Counter() for m in ("sim_improved", "sim_context", "yolo")}
            frames = {m: 0 for m in counts}
            notes = Counter()
            t_end, last = g1.time() + 4.0, -1.0
            while g1.time() < t_end:
                g1.step()
                t = g1.time()
                if t - last < cam.getSamplingPeriod() / 1000 - 1e-6:
                    continue
                last = t
                pos, ori = g1.camera_pose()
                seen = seen_from_webots(cam.getRecognitionObjects(), pos, ori)
                for m, sen in sensors.items():
                    r = sen(seen, pos, t)
                    counts[f"sim_{m}"].update(f"{k[0]}|{k[1]}" for k in r.signals)
                    frames[f"sim_{m}"] += 1
                    if m == "context":
                        notes.update(f"{w}|{kind}" for w, kind, _ in r.notes)
                        last_ctx = r
                if frames["yolo"] < 6 and frames["sim_improved"] % 9 == 1:
                    r = yolo(g1.camera_frame(), pos, ori, cam.getFov(), t)
                    counts["yolo"].update(f"{k[0]}|{k[1]}" for k in r.signals)
                    frames["yolo"] += 1
            save_annotated(g1.camera_frame(), last_ctx, out / f"check_{name}.jpg", name)
            report[name] = {"robot_pose": list(g1.pose()), "frames": frames,
                            "rate": {m: {k: round(v / max(frames[m], 1), 2) for k, v in c.items()} for m, c in counts.items()},
                            "context_notes": {k: round(v / max(frames["sim_context"], 1), 2) for k, v in notes.items()},
                            "recognised_models": dict(Counter(s.model for s in seen))}
            print(f"[g1] {name}: {frames} recognised {report[name]['recognised_models']}")
        g1.turn_torso(0.0)
    (out / "perception_check.json").write_text(json.dumps(report, indent=1), encoding="utf-8")


def run_scenario(g1, cfg, out):
    """Phase 4: patrol with the decision pipeline of condition A / B / C (S: the robot stands still)."""
    import scenario as S
    from brain import Brain
    cond = cfg.get("condition", "C")
    if cond == "S":                       # baseline: only the static camera observes
        g1.cam.disable()
        while g1.step():
            pass
        return
    robot = g1.robot
    # the display is always drawn when Webots runs in its window (real time / paused); batch runs in
    # fast mode may switch it off for speed ("display": false in run_config)
    show = cfg.get("display", True) or robot.simulationGetMode() != robot.SIMULATION_MODE_FAST
    seed = cfg.get("seed", 1)
    # batch runs ("dashboard": false) keep their alert log in their own folder, off the live dashboard
    log_dir = simcfg.ROOT / "results" if cfg.get("dashboard", True) else Path(out)
    duration = S.resolve(cfg).duration                   # first: also seats the students (run_config "students")
    brain = Brain(g1, cond, out, seed if isinstance(seed, int) else 1, log_dir,
                  hud=robot.getDevice("hud") if show else None, minimap=robot.getDevice("map") if show else None,
                  perception=cfg.get("perception", "sim_sensor"),
                  evidence=cfg.get("evidence", True), clips=cfg.get("clips", True),
                  snapshots_s=float(cfg.get("snapshots_s", 0)), start_point=cfg.get("start_point"),
                  strategy=cfg.get("strategy"), v3=cfg.get("v3", cfg.get("generator") in ("experiment3", "experiment4", "experiment5")),
                  v4=cfg.get("v4", cfg.get("generator") in ("experiment4", "experiment5")),
                  phone=cfg.get("dashboard", True))           # batch runs never push to the phone
    try:
        while brain.step() and brain.t() < duration - 0.2:
            pass
    finally:
        brain.close()
        print(f"[g1] condition {cond}: {brain.metrics()['alerts']} alerts, walked {g1.distance_walked:.1f} m, "
              f"{len(brain.reobservations)} re-observations, {len(brain.blocks)} blocked aisles")
    (out / "robot_done.flag").write_text("done", encoding="utf-8")
    while g1.step():
        pass


def main():
    cfg = simcfg.load()
    out = cfg["out_dir"]
    import settings
    g1 = WebotsG1(Supervisor(), camera_period_ms=cfg.get("camera_period_ms_override")
                  or settings.load("robot")["camera_period_ms"])
    if cfg["mode"] == "perception_check":
        perception_check(g1, out)
        (out / "robot_done.flag").write_text("done", encoding="utf-8")
        while g1.step():
            pass
        return
    if cfg["mode"] == "scenario":
        run_scenario(g1, cfg, out)
        return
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
