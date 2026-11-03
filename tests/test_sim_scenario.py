"""Phase 3: scenario generator and automatic ground truth."""

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT))

import hall_layout as H  # noqa: E402
import scenario as S  # noqa: E402
from procta.config import Config  # noqa: E402
from procta.evaluation import alert_rows, evaluate, load_gt  # noqa: E402
from procta.temporal import Alert  # noqa: E402

TARGETS = {"phone_in_hand", "head_turned", "material_exchange"}


def test_same_seed_same_scenario_and_seed_sets_are_disjoint():
    assert S.generate(3).to_json() == S.generate(3).to_json()
    assert S.generate(3).to_json() != S.generate(4).to_json()
    assert not set(S.TUNING_SEEDS) & set(S.TEST_SEEDS)
    s = S.generate(5)
    assert S.Scenario.from_json(s.to_json()).to_json() == s.to_json()


def test_counts_durations_and_back_rows():
    for seed in S.TUNING_SEEDS + S.TEST_SEEDS[:3]:
        s = S.generate(seed)
        targets = [e for e in s.events if e.gt_type in TARGETS]
        looks = [e for e in s.events if e.gt_type.startswith("lookalike")]
        assert len(targets) == 10 and 8 <= len(looks) <= 10
        assert sum(H.parse(e.seat)[0] >= H.ROWS - 1 for e in targets) >= 3
        cfg = Config()
        for e in s.events:
            assert 10 <= e.start < e.end <= s.duration - 10
            if e.gt_type in TARGETS:                      # every target is long enough to be a target
                assert e.end - e.start >= cfg.persistence_for(e.gt_type)
            if e.kind == "glance":
                assert e.end - e.start < 2.0


def test_one_thing_at_a_time_per_seat_and_exchanges_with_side_neighbours():
    s = S.generate(2)
    per_seat = {}
    for e in s.events:
        for seat in [e.seat] + ([e.partner] if e.partner else []):
            per_seat.setdefault(seat, []).append((e.start, e.end))
        if e.kind == "material_exchange":
            assert e.partner in H.side_neighbours(e.seat)
            assert e.gt_seat == "+".join(sorted((e.seat, e.partner)))
        if e.kind == "head_turned":
            side = e.pose.split("_")[1]
            assert H.neighbour(e.seat, side) is not None      # looks towards an existing neighbour
    for spans in per_seat.values():
        spans.sort()
        assert all(b0 + 3.0 <= a1 for (_, b0), (a1, _) in zip(spans, spans[1:]))


def test_ground_truth_file_is_read_by_procta_evaluation(tmp_path):
    s = S.generate(1)
    gt = load_gt(s.write(tmp_path))
    assert len(gt) == len(s.events)
    assert {g["event_type"] for g in gt} >= {"phone_in_hand", "head_turned"}
    # perfect alerts (one per target, 3.5 s after the start) -> precision = recall = 1, lookalikes ignored
    cfg = Config()
    alerts = [Alert(e.gt_seat, e.gt_type, min(e.start + cfg.persistence_for(e.gt_type) + 0.1, e.end), e.start, 0.9, 1.0)
              for e in s.events if e.gt_type in TARGETS]
    m = evaluate(alert_rows(alerts), gt, s.duration, cfg.persistence_s, 1.0, None, cfg.event_persistence_s)["ALL"]
    assert m["precision"] == 1.0 and m["recall"] == 1.0
    # an alert on a lookalike (calculator) is a false alarm
    calc = next(e for e in s.events if e.gt_type == "lookalike_calculator")
    bad = alert_rows([Alert(calc.seat, "phone_in_hand", calc.start + 4, calc.start, 0.6, 1.0)])
    m2 = evaluate(bad, gt, s.duration, cfg.persistence_s, 1.0, None, cfg.event_persistence_s)
    assert m2["phone_in_hand"]["false_alerts"] == 1


def test_invigilator_paths_stay_in_aisles_and_handover_ends_next_to_the_student():
    for seed in S.TUNING_SEEDS:
        s = S.generate(seed)
        moves = [m for m in s.invigilator]
        assert sum(m.kind == "walk" for m in moves) >= 1
        for m in moves:
            for t in [m.start + k * (m.end - m.start) / 50 for k in range(51)]:
                x, y, _, _ = S.invigilator_pose(s, t)
                assert H.min_student_distance(x, y) >= 0.9          # never through the desks
            if m.kind == "handover":
                ev = next(e for e in s.events if e.kind == "handover" and e.seat == m.seat)
                x, y, _, walking = S.invigilator_pose(s, (ev.start + ev.end) / 2)
                assert not walking and math.dist((x, y), H.student_xy(m.seat)) < 1.3
        for a, b in zip(moves, moves[1:]):
            assert a.end <= b.start                                   # one move at a time
        assert S.invigilator_pose(s, 0.0)[:2] == S.INVIG_HOME


def test_challenges_dimmed_lights_and_a_blocked_aisle():
    s = S.generate(4)
    assert s.lights and 0 < s.lights[0]["level"] < 1 and s.lights[0]["end"] - s.lights[0]["start"] == 40
    b = s.blockages[0]
    assert b["y"] == H.GAP_Y[b["gap"]] and b["start"] < s.duration
    assert H.min_student_distance(b["x"], b["y"]) > 0.8                # in the aisle, between rows
