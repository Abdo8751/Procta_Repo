"""Scenario editor: every menu action is a valid scenario kind and produces a valid scenario file."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT))

import editor as E  # noqa: E402
import scenario_files as F  # noqa: E402


def test_every_action_makes_a_valid_scenario(tmp_path):
    events, t = [], 2.0
    for i, (label, (kind, extra)) in enumerate(E.ACTIONS.items()):
        assert kind in F.KINDS, label
        seat = f"R{2 + i % 3}S{2 + (i // 3) % 4}"          # inner seats: neighbours on both sides
        events.append({"kind": kind, "seat": seat, "start": t, "duration": 1.5 if kind == "glance" else 6, **extra})
        t += 8
    p = tmp_path / "all.json"
    p.write_text(json.dumps({"name": "all", "duration": t + 10, "events": events}))
    scn = F.load(p)
    assert len([e for e in scn.events if not e.note.startswith("step:")]) == len(E.ACTIONS)   # + composite steps
    assert {E.label_of(e) for e in events} == {k.split("  (")[0] for k in E.ACTIONS}


def test_realistic_actions_expand_into_steps_with_one_ground_truth_row(tmp_path):
    p = tmp_path / "v4.json"
    p.write_text(json.dumps({"name": "v4", "duration": 120, "realistic_students": True, "events": [
        {"kind": "phone_sneaky", "seat": "R2S3", "start": 5, "duration": 40},
        {"kind": "cheat_sheet", "seat": "R3S4", "start": 10, "duration": 30},
        {"kind": "nervous_looker", "seat": "R4S2", "start": 0, "duration": 60},
        {"kind": "borrow_pen", "seat": "R1S3", "start": 50, "duration": 2.5, "to": "right"}]}))
    scn = F.load(p)
    assert scn.meta["human_motion"] is True
    gt = scn.ground_truth()
    assert sorted(r[0] for r in gt) == ["cheat_sheet", "lookalike_borrow", "lookalike_looking_around", "phone_in_hand"]
    steps = [e for e in scn.events if e.note.startswith("step:")]
    phone = [e for e in steps if e.seat == "R2S3"]
    assert any(e.pose == "phone_lap_down" and e.item == "phone" for e in phone)
    assert any(e.pose in ("glance_left", "glance_right", "look_up", "glance_back_left", "glance_back_right") for e in phone)
    assert all(5 <= e.start < e.end <= 45 for e in phone)                         # inside the action
    assert any(e.pose == "sheet_peek" and e.item == "note" for e in steps if e.seat == "R3S4")
    pen = next(e for e in scn.events if e.kind == "borrow_pen")
    assert pen.item == "pen" and pen.partner == "R1S4" and pen.gt_seat == "R1S3+R1S4"
    assert F.load(p).to_json() == scn.to_json()                                   # the steps are seeded


def test_head_down_cue_only_in_v4():
    import math
    from perception import Seen, SimSensor, default_noise
    import hall_layout as H
    seat = "R2S3"
    hx, hy, hz = H.head_xyz(seat)
    cam = (hx + 3.0, hy, 1.3)

    def frame(pitch):
        fwd = (math.cos(pitch), 0.0, -math.sin(pitch))
        return [Seen("student", (hx - 0.05, hy, 1.0), (1, 0, 0), (0.5, 0.5, 1.2)),
                Seen("head", (hx, hy, hz), fwd, (0.2, 0.2, 0.25))]
    off = SimSensor(mode="context", seed=3)
    noise = default_noise()
    noise.look_down_cue, noise.head_sigma, noise.person_miss_near = True, 0.0, 0.0
    on = SimSensor(noise, mode="context", seed=3)
    assert not any(k[1] == "looking_down" for k in off(frame(1.0), cam, 1.0).ctx)
    assert (seat, "looking_down") in on(frame(1.0), cam, 1.0).ctx              # bowed over the lap
    assert (seat, "looking_down") not in on(frame(0.42), cam, 1.1).ctx         # normal writing posture


def test_a_new_activity_replaces_what_overlaps_it_and_save_fixes_conflicts():
    class Fake:                                           # the editor's logic without opening a window
        n_students = staticmethod(lambda: 30)
        event_seats = staticmethod(E.Editor.event_seats)
        overlapping = E.Editor.overlapping
        tidy = E.Editor.tidy
    ed = Fake()
    ed.events = [{"kind": "phone", "seat": "R2S3", "start": 10, "duration": 20},
                 {"kind": "calculator", "seat": "R2S4", "start": 12, "duration": 6},
                 {"kind": "calculator", "seat": "R2S3", "start": 40, "duration": 5}]
    new = {"kind": "pass_paper", "seat": "R2S3", "start": 15, "duration": 3, "to": "right"}   # R2S3 + R2S4
    gone = ed.overlapping(new, ed.events)
    assert [(g["seat"], g["kind"]) for g in gone] == [("R2S3", "phone"), ("R2S4", "calculator")]
    ed.events.append({"kind": "look_clock", "seat": "R2S3", "start": 41, "duration": 3})   # overlaps the calculator
    removed = ed.tidy()
    assert [(e["seat"], e["kind"]) for e in ed.events] == [("R2S3", "phone"), ("R2S4", "calculator"), ("R2S3", "look_clock")]
    assert len(removed) == 1 and "calculator" in removed[0]


def test_v4_flags_a_phone_after_half_a_second_v3_keeps_1_5_s():
    import pipeline as P
    assert P.experiment_config(v4=True).persistence_for("phone_in_hand") == P.PHONE_S_V4 == 0.5
    assert P.experiment_config().persistence_for("phone_in_hand") == 1.5
