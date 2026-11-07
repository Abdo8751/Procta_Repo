"""Phase 4: aisle navigation, active re-observation policy and the decision pipeline (no Webots)."""

import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT))

import hall_layout as H  # noqa: E402
import navigation as N  # noqa: E402
from active import ActiveObserver, ActiveParams, Candidate, uncertainty  # noqa: E402
from perception import Perception  # noqa: E402
from pipeline import Pipeline  # noqa: E402


def test_every_aisle_edge_keeps_one_metre_from_students():
    g = N.AisleGraph()
    for a, nb in g.adj.items():
        for b in nb:
            (ax, ay), (bx, by) = g.pos[a], g.pos[b]
            for k in range(41):
                x, y = ax + (bx - ax) * k / 40, ay + (by - ay) * k / 40
                assert H.min_student_distance(x, y) >= H.MIN_STUDENT_DIST, (a, b)


def test_patrol_loop_is_connected_and_a_blocked_aisle_is_routed_around():
    g = N.AisleGraph()
    order = H.PATROL_ORDER + H.PATROL_ORDER[:1]
    for a, b in zip(order, order[1:]):
        assert g.shortest_path(a, b) is not None
    direct = g.shortest_path("P1", "P2")               # straight down the aisle (side points lie on it)
    y1 = H.OBSERVATION_POINTS["P1"][1]
    assert all(abs(g.pos[n][1] - y1) < 1e-6 for n in direct)
    assert abs(g.length(direct) - math.dist(g.pos["P1"], g.pos["P2"])) < 1e-6
    bag = ((H.OBSERVATION_POINTS["P1"][0] + H.OBSERVATION_POINTS["P2"][0]) / 2, y1)
    a, b = g.edge_at(*bag)
    g.block(a, b)
    detour = g.shortest_path("P1", "P2")
    assert detour and len(detour) > 2 and g.length(detour) > g.length(direct)
    g.add_temp("HERE", bag, [a if g.pos[a][0] > g.pos[b][0] else b])   # stopped at the bag, came from P1's side
    back = g.shortest_path("HERE", "P2")
    assert g.pos[back[1]][0] > bag[0]                  # turns back towards P1
    g.remove("HERE")
    assert "HERE" not in g.pos


def test_best_view_is_close_and_in_front_of_the_student():
    for seat in ("R5S1", "R4S6", "R5S3"):
        p = N.best_point_for(seat)
        x, y, _ = H.PERMITTED_POINTS[p]
        assert x > H.student_xy(seat)[0]                   # in front: the face is visible
        assert N.view_score((x, y), seat) > N.view_score(H.OBSERVATION_POINTS["P3"][:2], seat)
    assert N.view_score(H.student_xy("R1S1"), "R1S1") == -math.inf    # never closer than 1 m


def cand(seat="R5S2", ev="phone_in_hand", conf=0.8, on=2.0, seen=10.0):
    return Candidate((seat, ev), conf, on, 3.0, seen)


def test_uncertainty_reasons():
    p, near = ActiveParams(), H.OBSERVATION_POINTS["P2"][:2]          # P2 is ~2.5 m from R5S2
    assert uncertainty(cand(conf=0.4), near, 10.0, p) == "low confidence"
    assert uncertainty(cand(), H.OBSERVATION_POINTS["P3"][:2], 10.0, p) == "far seat"
    assert uncertainty(cand(seen=8.0), near, 10.0, p) == "occluded"
    assert uncertainty(cand(), near, 10.0, p) is None
    assert uncertainty(cand(), near, 10.0, p, leaving=True) == "not confirmed before leaving"
    assert uncertainty(cand(on=0.4, conf=0.3), near, 10.0, p) is None     # a short blip (false positive) is ignored
    c = cand()
    c.alerted = True
    assert uncertainty(c, near, 10.0, p, leaving=True) is None


def test_decision_extends_first_then_walks_to_the_best_point_within_budget():
    obs = ActiveObserver(N.AisleGraph(), ActiveParams(max_per_loop=1))
    pose_p1 = H.OBSERVATION_POINTS["P1"]
    c = cand("R2S3", conf=0.45, seen=10.0)                       # near P1, low confidence
    act = obs.decide([c], pose_p1, 10.0, "P1", extended_s=0.0, leaving=True)
    assert act[0] == "extend" and act[1] == "R2S3"
    far = cand("R5S1", conf=0.8, seen=10.0)                       # 7+ m from P1: walk closer
    obs.last_seen[far.key] = 10.0
    act = obs.decide([far], pose_p1, 10.0, "P1", extended_s=6.0, leaving=True)
    assert act[0] == "goto" and act[2] == N.best_point_for("R5S1")
    act = obs.decide([far], pose_p1, 10.0, "P1", extended_s=6.0, leaving=True)
    assert act == ("leave",)                                    # budget of 1 walk per loop used
    obs.new_loop()
    assert obs.decide([far], pose_p1, 20.0, "P1", 6.0, True) == ("leave",)   # dropped for 30 s
    obs.last_seen[far.key] = 41.0
    assert obs.decide([far], pose_p1, 41.0, "P1", 6.0, True)[0] == "goto"


def test_reobservation_outcome_confirm_or_reject():
    obs = ActiveObserver(N.AisleGraph(), ActiveParams())
    key = ("R5S1", "phone_in_hand")
    obs.last_seen[key] = 20.0
    assert obs.outcome(key, 21.0, 20.0, set()) == "watching"
    assert obs.outcome(key, 21.0, 20.0, {key}) == "confirmed"
    assert obs.outcome(key, 20.0 + obs.p.reject_after_s + 0.1, 20.0, set()) == "rejected"


def _feed(pipe, key, t0, t1, dt=0.064, pose=(1.0, 2.0, 3.14)):
    t, new = t0, []
    while t < t1:
        new += pipe.step(t, Perception(signals={key: 0.8}, present={key[0]}), None, pose, "P2", "OBSERVE")
        t += dt
    for k in range(40):                                          # signal off -> episode ends
        pipe.step(t + k * dt, Perception(), None, pose, "P2", "OBSERVE")
    return new


def test_pipeline_temporal_condition_alerts_once_with_robot_pose(tmp_path):
    pipe = Pipeline("B", tmp_path / "run", 1, tmp_path, evidence=False, clips=False)
    key = ("R4S2", "phone_in_hand")
    new = _feed(pipe, key, 10.0, 16.0)
    assert len(new) == 1 and new[0].t_alert >= 13.0              # after the 3 s persistence
    new2 = _feed(pipe, key, 20.0, 25.0)                          # same seat + event within 30 s: consolidated
    assert new2 == []
    pipe.close(30.0, {"x": 1})
    rows = list(csv.DictReader(open(tmp_path / "run" / "alerts.csv", encoding="utf-8")))
    assert len(rows) == 1 and rows[0]["track_id"] == "R4S2" and float(rows[0]["robot_x"]) == 1.0
    assert (tmp_path / "run" / "robot_metrics.json").exists()
    import sqlite3
    con = sqlite3.connect(tmp_path / "alerts.db")
    note, mode = con.execute("select context_note, mode from alerts").fetchone()
    assert "robot at (1.00, 2.00)" in note and mode == "sim_B"


def test_pipeline_frame_condition_alerts_on_every_onset(tmp_path):
    pipe = Pipeline("A", tmp_path / "run", 1, tmp_path, evidence=False, clips=False)
    key = ("R4S2", "head_turned")
    n = 0
    for k in range(10):                                          # flickering signal: 5 onsets
        sig = {key: 0.6} if k % 2 == 0 else {}
        n += len(pipe.step(k * 0.064, Perception(signals=sig, present={"R4S2"}), None, (0, 0, 0)))
    pipe.close(1.0)
    assert n == 5


def test_one_cheap_look_per_candidate_then_walk_or_drop_it():
    obs = ActiveObserver(N.AisleGraph(), ActiveParams())
    pose = H.OBSERVATION_POINTS["P1"]
    c = cand("R2S3", conf=0.45, seen=10.0)
    assert obs.decide([c], pose, 10.0, "P1", 0.0, True)[0] == "extend"
    second = obs.decide([c], pose, 12.0, "P1", 2.0, True)      # the look did not confirm it
    assert second[0] in ("goto", "leave")
    if second[0] == "leave":                                   # nothing better reachable: dropped for 30 s
        assert obs.pick([c], pose, 13.0, True) == (None, None)


def test_walks_only_for_convincing_candidates():
    obs = ActiveObserver(N.AisleGraph(), ActiveParams())
    p0 = H.PERMITTED_POINTS["P0"]
    weak = cand("R5S2", conf=0.3, on=0.7, seen=10.0)                 # a short, weak blip at the back
    obs.last_seen[weak.key] = 10.0
    assert obs.decide([weak], p0, 10.0, "P0", 0.0, True) == ("leave",)
    strong = cand("R5S1", conf=0.7, on=1.5, seen=10.0)                # seen 1.5 s, far: walk at once
    obs.last_seen[strong.key] = 10.0
    act = obs.decide([strong], p0, 10.0, "P0", 0.0, True)
    assert act[0] == "goto"
    near = cand("R1S3", conf=0.7, on=0.8, seen=10.0)                  # near the front: look first
    obs.last_seen[near.key] = 10.0
    assert obs.decide([near], p0, 10.0, "P0", 0.0, True)[0] == "extend"
