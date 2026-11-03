"""Editable simulation: settings files, scenario files, a differently sized hall."""

import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT))

import hall_layout as H  # noqa: E402
import scenario as S  # noqa: E402
import scenario_files as F  # noqa: E402
import settings  # noqa: E402


def test_settings_merge_and_reject_typos(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "CONFIGS", tmp_path)
    (tmp_path / "robot.json").write_text(json.dumps({"_comment": "x", "max_speed_mps": 0.4, "active": {"far_m": 5.0}}))
    r = settings.load("robot")
    assert r["max_speed_mps"] == 0.4 and r["active"]["far_m"] == 5.0 and r["active"]["low_conf"] == 0.55
    (tmp_path / "sensor.json").write_text(json.dumps({"fp_rate": 1}))
    with pytest.raises(KeyError, match="fp_rate"):
        settings.load("sensor")


def test_example_scenario_loads_with_ground_truth():
    scn = F.load(ROOT / "sim/scenarios/example.json")
    gt = scn.ground_truth()
    assert {g[0] for g in gt} >= {"phone_in_hand", "head_turned", "material_exchange", "lookalike_glance"}
    ex = next(g for g in gt if g[0] == "material_exchange")
    assert ex[3] == "R2S3+R2S4"
    assert any(m.kind == "handover" for m in scn.invigilator) and any(m.kind == "walk" for m in scn.invigilator)
    assert scn.blockages and scn.lights


def test_scenario_file_problems_are_all_reported(tmp_path):
    bad = {"duration": 60, "events": [
        {"kind": "phone", "seat": "R9S1", "start": 5, "duration": 5},
        {"kind": "head_turn", "seat": "R1S1", "start": 5, "duration": 5, "towards": "up"},
        {"kind": "pass_paper", "seat": "R1S1", "start": 10, "duration": 3, "to": "left"},      # no left neighbour
        {"kind": "phone", "seat": "R2S2", "start": 10, "duration": 10},
        {"kind": "calculator", "seat": "R2S2", "start": 15, "duration": 5},                     # overlaps
        {"kind": "glance", "seat": "R3S3", "start": 20, "duration": 3},                         # too long
        {"kind": "dance", "seat": "R3S3", "start": 30},
        {"kind": "phone", "seat": "R4S4", "start": 55, "duration": 10}]}                       # past the end
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(bad))
    with pytest.raises(ValueError) as e:
        F.load(p)
    msg = str(e.value)
    for part in ("unknown seat R9S1", "towards / to", "no neighbour on the left", "already busy",
                 "shorter than 2 s", "unknown kind", "after the scenario"):
        assert part in msg


def test_generated_scenario_round_trips_through_a_file(tmp_path):
    scn = S.generate(102)
    back = F.load(F.save(scn, tmp_path / "s102.json"))
    a, b = scn.ground_truth(), back.ground_truth()
    assert len(a) == len(b)
    for x, y in zip(a, b):
        assert x[0] == y[0] and x[3] == y[3] and abs(x[1] - y[1]) < 0.11 and abs(x[2] - y[2]) < 0.11


def test_resolve_picks_file_demo_or_seed():
    assert S.resolve({"scenario": "sim/scenarios/example.json"}).seed == "example"
    assert S.resolve({"seed": "demo"}).seed == "demo"
    assert S.resolve({"seed": 3}).seed == 3


def test_a_smaller_hall_from_hall_json(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "CONFIGS", tmp_path)
    (tmp_path / "hall.json").write_text(json.dumps({"rows": 4, "seats_per_row": 4, "gap_m": 1.5}))
    try:
        h = importlib.reload(H)
        assert len(h.seat_ids()) == 16 and len(h.GAP_Y) == 3
        assert abs(h.desk_xy("R1S1")[1] - h.desk_xy("R1S2")[1] - h.DESK_W - 1.5) < 1e-9
        for x, y, _ in h.PERMITTED_POINTS.values():
            assert h.min_student_distance(x, y) >= h.MIN_STUDENT_DIST
        import navigation
        g = importlib.reload(navigation).AisleGraph()
        assert g.shortest_path("START", "P0") is not None
    finally:
        monkeypatch.undo()
        importlib.reload(H)
        import navigation
        importlib.reload(navigation)
