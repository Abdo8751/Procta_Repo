"""Left / right / down head thresholds: verifier rules, detector measure, live file, replay, demo panel API."""
import csv
import json
import os
import time

import numpy as np
import pytest

from procta_yanshee import thresholds as head_thr
from procta_yanshee.config import DetectionSettings, VerifierSettings
from procta_yanshee.detector import Observation, features_from
from procta_yanshee.session import CsvLog
from procta_yanshee.verifier import Verifier

BOX = np.array([100, 100, 200, 300.0])


def run(cfg, timeline, ds=None, fps=10):
    """timeline: [(seconds, head_ratio, head_pitch)]"""
    v = Verifier(VerifierSettings(config=cfg), ds or DetectionSettings())
    t = 0.0
    for dur, ratio, pitch in timeline:
        for _ in range(int(dur * fps)):
            o = Observation((0, 1), BOX, False, False, ratio, head_pitch=pitch)
            v.update(t, 0, [o])
            t += 1 / fps
    v.finish(t)
    return [a for a in v.alerts if a.event == "E3_head"]


def test_defaults_are_symmetric_and_down_is_off():
    ds = DetectionSettings()
    assert ds.left_thr() == ds.right_thr() == ds.head_turn_ratio == 0.28
    assert ds.head_down_ratio == 0.0
    for r in (0.35, -0.35):
        assert len(run("B3", [(3, 0.0, 0.8), (7, r, 0.8), (3, 0.0, 0.8)])) == 1
    assert run("B3", [(3, 0.0, 0.8), (8, 0.0, 0.3), (3, 0.0, 0.8)]) == []   # head down: not checked by default


def test_left_and_right_thresholds_are_separate():
    ds = DetectionSettings(head_left_ratio=0.5, head_right_ratio=0.2)
    right = run("B3", [(3, 0.0, 0.8), (7, 0.3, 0.8), (3, 0.0, 0.8)], ds)     # + = toward the image right
    left = run("B3", [(3, 0.0, 0.8), (7, -0.3, 0.8), (3, 0.0, 0.8)], ds)
    assert len(right) == 1 and left == []
    assert len(run("B3", [(3, 0.0, 0.8), (7, -0.6, 0.8), (3, 0.0, 0.8)], ds)) == 1


@pytest.mark.parametrize("cfg", ["B1", "B3"])
def test_looking_down_alerts_when_enabled(cfg):
    ds = DetectionSettings(head_down_ratio=0.2)
    hs = run(cfg, [(3, 0.0, 0.8), (7, 0.0, 0.5), (3, 0.0, 0.8)], ds)       # nose drops 0.3 shoulder widths
    assert len(hs) == 1 and hs[0].reason.startswith("Head down for"), hs
    assert run(cfg, [(3, 0.0, 0.8), (7, 0.0, 0.7), (3, 0.0, 0.8)], ds) == []  # 0.1 drop: below the threshold


def test_detector_measures_head_pitch():
    kxy = np.zeros((1, 17, 2))
    kxy[0, 0] = [150, 120]                 # nose
    kxy[0, 5], kxy[0, 6] = [180, 180], [120, 180]   # shoulders, 60 px apart, 60 px below the nose
    o = features_from(0, [1], [BOX], kxy, np.ones((1, 17)), [], 1.5)[0]
    assert o.head_ratio == pytest.approx(0.0) and o.head_pitch == pytest.approx(1.0)


def test_validate_save_load(tmp_path):
    with pytest.raises(ValueError):
        head_thr.validate({"left": 2.0})
    with pytest.raises(ValueError):
        head_thr.validate({"down": "abc"})
    p = tmp_path / "thr.json"
    head_thr.save(p, {"left": 0.3, "right": "0.25", "down": 0.15, "other": 9})
    assert head_thr.load(p) == {"left": 0.3, "right": 0.25, "down": 0.15}


def test_live_file_is_applied_and_logged(tmp_path):
    p = tmp_path / "thr.json"
    ds = DetectionSettings()
    log = CsvLog(tmp_path / "thresholds.csv", head_thr.COLS)
    live = head_thr.LiveThresholds(str(p), ds, log, every_s=0.0)
    assert live.start(100.0) == {"left": 0.28, "right": 0.28, "down": 0.0}   # no file yet: defaults
    head_thr.save(p, {"left": 0.4, "down": 0.2})
    msg = live.poll(105.0, time.time())
    assert msg and "left 0.40" in msg and ds.left_thr() == 0.4 and ds.right_thr() == 0.28
    assert live.poll(106.0, time.time()) is None            # unchanged file: nothing to do
    log.close()
    rows = head_thr.changes(tmp_path)
    assert rows == [(100.0, {"left": 0.28, "right": 0.28, "down": 0.0}), (105.0, {"left": 0.4, "right": 0.28, "down": 0.2})]


def _session(d, thresholds_rows):
    d.mkdir()
    with open(d / "frames.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame_idx", "t", "view", "angle", "moving"])
        for i in range(300):
            w.writerow([i, "%.1f" % (i / 10), 0, 90, 0])
    with open(d / "observations.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame_idx", "t", "view", "track_id", "x1", "y1", "x2", "y2", "phone_near", "phone_in_box",
                    "head_ratio", "n_phone_boxes", "person_conf", "head_pitch"])
        for i in range(300):
            w.writerow([i, "%.1f" % (i / 10), 0, 1, 100, 100, 200, 300, 0, 0, "0.3000", 0, "0.9", "0.8000"])
    (d / "meta.json").write_text(json.dumps({"settings": {"DetectionSettings": {"head_turn_ratio": 0.28,
                                                                                "head_right_ratio": 0.5}}}))
    with open(d / "thresholds.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(head_thr.COLS)
        w.writerows(thresholds_rows)
    return d


def test_replay_repeats_live_threshold_changes(tmp_path):
    from replay import run_from_obs
    # right threshold 0.5 all session: a constant 0.3 never counts
    d1 = _session(tmp_path / "a", [[0.0, 0.28, 0.5, 0.0]])
    vers, _ = run_from_obs(d1, {"B1": VerifierSettings(config="B1")})
    assert vers["B1"].alerts == []
    # lowered to 0.2 from the panel at t = 10 s -> a 5 s turn alert about 5 s later
    d2 = _session(tmp_path / "b", [[0.0, 0.28, 0.5, 0.0], [10.0, 0.28, 0.2, 0.0]])
    vers, _ = run_from_obs(d2, {"B1": VerifierSettings(config="B1")})
    a = [x for x in vers["B1"].alerts if x.event == "E3_head"]
    assert len(a) == 1 and 14.5 <= a[0].open_t <= 15.5, a


def test_panel_threshold_api(tmp_path, monkeypatch):
    import demo_control
    monkeypatch.setattr(demo_control, "THRESH_FILE", tmp_path / "head_thresholds.json")
    c = demo_control.app.test_client()
    j = c.get("/api/thresholds").get_json()
    assert j["values"] == j["defaults"] == {"left": 0.28, "right": 0.28, "down": 0.0}
    r = c.post("/api/thresholds", json={"left": 0.35, "right": 0.22, "down": 0.18})
    assert r.status_code == 200
    assert c.get("/api/thresholds").get_json()["values"] == {"left": 0.35, "right": 0.22, "down": 0.18}
    assert c.post("/api/thresholds", json={"left": 5}).status_code == 400
    assert c.post("/api/thresholds", json={"reset": True}).status_code == 200
    assert c.get("/api/thresholds").get_json()["values"]["left"] == 0.28
    assert os.path.exists(tmp_path / "head_thresholds.json")
