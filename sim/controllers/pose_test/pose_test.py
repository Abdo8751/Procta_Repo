"""Pose test: photograph every SeatedStudent pose from the front and the side (tuning aid)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import simcfg  # noqa: E402

simcfg.add_paths()
import cv2  # noqa: E402
import numpy as np  # noqa: E402

import hall_layout as H  # noqa: E402
from controller import Supervisor  # noqa: E402
from geometry import look_at  # noqa: E402

VIEWS = {"front": ((1.9, 0.35, 1.25), (0.0, 0.0, 1.0)), "side": ((0.3, -1.9, 1.1), (0.1, 0.0, 0.95))}


def main():
    out = simcfg.ROOT / "results/sim_pose_test"
    out.mkdir(parents=True, exist_ok=True)
    sup = Supervisor()
    dt = int(sup.getBasicTimeStep())
    cam = sup.getDevice("photo")
    cam.enable(dt)
    st = sup.getFromDef("S")
    me = sup.getSelf()
    tf, rf = me.getField("translation"), me.getField("rotation")
    import os
    if os.environ.get("PHONE_TEST"):                 # detection test: phone / calculator at 1.5, 3, 5 m
        for pose, item in (("hold_phone", "phone"), ("hold_calculator", "calculator")):
            for k, a in {**H.WRITING, **H.POSES[pose]}.items():
                st.getField(k).setSFFloat(a)
            for it in H.ITEMS:
                st.getField(f"{it}Scale").setSFVec3f([1, 1, 1] if it == item else [0.001] * 3)
            for dist in (1.5, 3.0, 5.0):
                for side in (0.0, 0.6):
                    eye = (0.05 + dist, side * dist / 2, 1.27)
                    tf.setSFVec3f(list(eye))
                    rf.setSFRotation(list(look_at(eye, (0.0, 0.0, 0.95))))
                    for _ in range(3):
                        sup.step(dt)
                    img = np.frombuffer(cam.getImage(), np.uint8).reshape(cam.getHeight(), cam.getWidth(), 4)[:, :, :3].copy()
                    cv2.imwrite(str(out / f"det_{item}_{dist:.1f}m_{'side' if side else 'front'}.png"), img)
        sup.simulationQuit(0)
        return
    if os.environ.get("LAP_TEST"):                   # hidden phone: which camera positions see phone / hand
        import json
        from geometry import axis_angle_to_matrix
        cam.recognitionEnable(dt)
        eyes = {"front_far_9m": (9.0, 0.6, 1.25), "front_near_2m": (2.0, 0.4, 1.25),
                "side_level": (0.0, -1.025, 1.25), "side_behind": (-0.7, -1.025, 1.25),
                "side_front": (0.8, -1.025, 1.25)}
        report = {}
        for pose, item in (("writing", None), ("phone_lap", "phone"), ("hands_lap", None), ("pass_right", "paper"), ("hold_calculator", "calculator")):
            for k, a in {**H.WRITING, **H.POSES[pose]}.items():
                st.getField(k).setSFFloat(a)
            for it in H.ITEMS:
                st.getField(f"{it}Scale").setSFVec3f([1, 1, 1] if it == item else [0.001] * 3)
            for name, eye in eyes.items():
                rot = look_at(eye, (0.15, 0.0, 0.75))
                tf.setSFVec3f(list(eye))
                rf.setSFRotation(list(rot))
                for _ in range(4):
                    sup.step(dt)
                R = axis_angle_to_matrix(*rot)
                seen = {}
                for o in cam.getRecognitionObjects():
                    p = o.getPosition()
                    w = [eye[i] + sum(R[i][k] * p[k] for k in range(3)) for i in range(3)]
                    if max(o.getSize()) > 0.02:
                        seen[o.getModel()] = [round(c, 3) for c in w]
                report[f"{pose}/{name}"] = seen
                img = np.frombuffer(cam.getImage(), np.uint8).reshape(cam.getHeight(), cam.getWidth(), 4)[:, :, :3].copy()
                cv2.putText(img, f"{pose} / {name}: {sorted(seen)}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                cv2.imwrite(str(out / f"lap_{pose}_{name}.jpg"), img)
        (out / "lap_test.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
        sup.simulationQuit(0)
        return
    if os.environ.get("POSE_SWEEP"):
        tiles = []
        tf.setSFVec3f(list(VIEWS["side"][0]))
        rf.setSFRotation(list(look_at(*VIEWS["side"])))
        for joint, vals in (("rightShoulderPitch", (-3, -2, -1, 0, 1)), ("rightElbow", (-2, -1, 0, 1)), ("headPitch", (-0.5, 0.5))):
            for a in vals:
                for k, v in H.WRITING.items():
                    st.getField(k).setSFFloat(0.0)
                st.getField(joint).setSFFloat(float(a))
                for _ in range(3):
                    sup.step(dt)
                img = np.frombuffer(cam.getImage(), np.uint8).reshape(cam.getHeight(), cam.getWidth(), 4)[:, :, :3].copy()
                cv2.putText(img, f"{joint}={a}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                tiles.append(cv2.resize(img, (320, 240)))
        while len(tiles) % 4:
            tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(str(out / "sweep.jpg"), np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]))
        sup.simulationQuit(0)
        return
    for pose in H.POSES:
        item = {"hold_phone": "phone", "hold_calculator": "calculator", "pass_right": "paper"}.get(pose)
        for k, a in {**H.WRITING, **H.POSES[pose]}.items():
            st.getField(k).setSFFloat(a)
        for it in H.ITEMS:
            st.getField(f"{it}Scale").setSFVec3f([1, 1, 1] if it == item else [0.001] * 3)
        for view, (eye, tgt) in VIEWS.items():
            tf.setSFVec3f(list(eye))
            rf.setSFRotation(list(look_at(eye, tgt)))
            for _ in range(3):
                sup.step(dt)
            img = np.frombuffer(cam.getImage(), np.uint8).reshape(cam.getHeight(), cam.getWidth(), 4)[:, :, :3].copy()
            cv2.putText(img, f"{pose} / {view}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            cv2.imwrite(str(out / f"{pose}_{view}.jpg"), img)
    # contact sheet
    tiles = [cv2.imread(str(out / f"{p}_{v}.jpg")) for p in H.POSES for v in VIEWS]
    tiles = [cv2.resize(t, (320, 240)) for t in tiles]
    rows = [np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]
    if rows[-1].shape[1] < rows[0].shape[1]:
        rows[-1] = np.hstack([rows[-1], np.zeros((240, rows[0].shape[1] - rows[-1].shape[1], 3), np.uint8)])
    cv2.imwrite(str(out / "contact_sheet.jpg"), np.vstack(rows))
    sup.simulationQuit(0)


if __name__ == "__main__":
    simcfg.run(main, "pose_test")
