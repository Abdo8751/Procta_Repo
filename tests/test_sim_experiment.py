"""The experiment: exam generator (roles, categories, dealt seats), hidden-phone visibility, three rules on the
same frames, and the scoring."""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "sim"), str(ROOT / "sim" / "tools"), str(ROOT)]

import experiment as E  # noqa: E402
import hall_layout as H  # noqa: E402
from perception import Perception  # noqa: E402
from pipeline import Pipeline, experiment_config  # noqa: E402


def test_exams_are_reproducible_and_every_role_is_played():
    a, b = E.generate(203), E.generate(203)
    assert a.to_json() == b.to_json()
    for seed in E.TEST_SEEDS + E.TUNING_SEEDS:
        scn = E.generate(seed)
        roles = scn.meta["roles"]
        assert scn.meta["category"] == E.category_of(seed)
        assert sorted(r["role"] for r in roles if r["cheater"]) == sorted(E.CHEATERS)
        n_inno = 2 if scn.meta["category"] == "lookalikes" else 1
        assert len([r for r in roles if not r["cheater"]]) == n_inno * len(E.INNOCENTS)
        played = {(e.kind, e.seat) for e in scn.events}
        assert all((r["role"], r["seat"]) in played for r in roles), seed
        assert len({r["seat"] for r in roles}) == len(roles)               # one role per student


def test_categories_rows_and_dealt_seats():
    for seed in range(211, 216):                                           # hard: cheaters in the back rows
        scn = E.generate(seed)
        assert all(H.parse(r["seat"])[0] >= H.ROWS - 1 for r in scn.meta["roles"] if r["cheater"])
        assert scn.lights and any(m.kind == "walk" for m in scn.invigilator)
    assert all(H.parse(r["seat"])[0] <= 2 for r in E.generate(201).meta["roles"] if r["cheater"])
    seats = [r["seat"] for s in range(201, 206) for r in E.generate(s).meta["roles"] if r["cheater"]]
    assert max(seats.count(s) for s in seats) <= 2                         # dealt like cards: 12 seats, 20 hands
    tune = {r["seat"] for r in E.generate(1).meta["roles"] if r["cheater"]}
    test = {r["seat"] for r in E.generate(201).meta["roles"] if r["cheater"]}
    assert tune != test                                                    # tuning and test use separate decks
    assert not set(E.TUNING_SEEDS) & set(E.TEST_SEEDS)


def test_rounds_last_long_enough_and_at_most_two_cheaters_at_once():
    cfg = experiment_config()
    for seed in E.TEST_SEEDS:
        scn = E.generate(seed)
        cheat = [e for e in scn.events if "inc=" in e.note]
        for e in cheat:
            assert e.end - e.start >= cfg.persistence_for(e.gt_type)       # every round is a fair target
        incidents = {}
        for e in cheat:
            inc = e.note.split()[0]
            a, b = incidents.get(inc, (e.start, e.end))
            incidents[inc] = (min(a, e.start), max(b, e.end))
        for t in range(0, int(scn.duration)):
            assert sum(a <= t < b for a, b in incidents.values()) <= E.MAX_ACTIVE_CHEATERS
        for seat in H.seat_ids():                                          # one thing at a time per student
            spans = sorted((e.start, e.end) for e in scn.events if e.seat == seat or e.partner == seat)
            assert all(b0 <= a1 for (_, b0), (a1, _) in zip(spans, spans[1:]))


def test_phone_in_the_lap_is_only_visible_from_beside_the_student():
    seat = "R2S1"
    sx, sy = H.student_xy(seat)
    phone = (sx + 0.37, sy - 0.33, 0.58)                                    # measured in the pose test (right hand)
    p0 = (*H.OVERVIEW_POINT[:2], 1.26)
    side = (*H.SIDE_POINTS[H.side_point_for(seat)][:2], 1.26)
    assert not H.lap_visible(p0, phone)                                     # from the front: desk + body hide it
    assert not H.lap_visible((sx + 2.5, sy - 1.0, 1.26), phone)
    assert not H.lap_visible((sx, sy + 1.025, 1.26), phone)                 # from the left: the body hides it
    assert H.lap_visible(side, phone)
    assert H.min_student_distance(*side[:2]) >= H.MIN_STUDENT_DIST
    assert H.lap_visible(p0, (sx + 0.4, sy, H.DESK_H + 0.05))                # on the desk: always visible
    between = (sx + 0.1, sy - 0.98, 0.53)                                   # a sheet held out between two desks
    assert H.lap_visible((sx + 1.0, H.GAP_Y[0], 1.26), between)


def _perc(raw, ctx=None, present=("R1S1", "R1S2", "R2S3")):
    return Perception(signals=dict(ctx if ctx is not None else raw), present=set(present), raw=dict(raw),
                      ctx=dict(ctx if ctx is not None else raw))


def test_three_rules_see_the_same_frames(tmp_path):
    pipe = Pipeline("P", tmp_path, 1, tmp_path, evidence=False, clips=False)
    phone, calc = ("R1S1", "phone_in_hand"), ("R1S2", "phone_in_hand")
    t = 0.0
    for i in range(60):                       # 4 s: a real phone (both) + a calculator flickering as a "phone" (raw only)
        t = i / 15
        raw = {phone: 0.85}
        if i % 3 == 0:
            raw[calc] = 0.5
        pipe.step(t, _perc(raw, {phone: 0.85}))
    head = ("R2S3", "head_turned")
    for start in (10.0, 30.0):                 # two head turns of 4 s, 20 s apart
        for i in range(60):
            pipe.step(start + i / 15, _perc({head: 0.8}))
        pipe.step(start + 5, _perc({}))
    pipe.close(40.0)
    rows = {r: list(csv.DictReader(open(tmp_path / f"alerts_{r}.csv"))) for r in ("frame", "temporal", "procta")}
    keys = {r: [(a["track_id"], a["event_type"]) for a in rows[r]] for r in rows}
    assert keys["procta"].count(phone) == 1 and calc not in keys["procta"]         # context: no calculator alert
    assert keys["frame"].count(calc) >= 10                                         # every flicker is an alert
    t_head = {r: [float(a["t_alert"]) for a in rows[r] if a["event_type"] == "head_turned"] for r in rows}
    assert len(t_head["temporal"]) == 1 and t_head["temporal"][0] < 15.0           # 1st turn (2nd merged into it)
    assert len(t_head["procta"]) == 1 and t_head["procta"][0] >= 30.0              # only when repeated: 2nd turn
    assert (tmp_path / "alerts.csv").read_text() == (tmp_path / "alerts_procta.csv").read_text()


def test_scoring_counts_incidents_false_alerts_and_innocents(tmp_path):
    import summarize_exp as Z
    gt = [{"event_type": "phone_in_hand", "start_s": "10", "end_s": "20", "seat": "R1S1", "note": "inc=1 phone_repeat 1/2"},
          {"event_type": "phone_in_hand", "start_s": "30", "end_s": "40", "seat": "R1S1", "note": "inc=1 phone_repeat 2/2"},
          {"event_type": "head_turned", "start_s": "50", "end_s": "56", "seat": "R2S2", "note": "inc=2 head_repeat 1/1"},
          {"event_type": "lookalike_calculator", "start_s": "5", "end_s": "15", "seat": "R3S3", "note": "innocent calculator"}]
    meta = {"roles": [{"inc": 1, "role": "phone_repeat", "seat": "R1S1", "cheater": True},
                      {"inc": 2, "role": "head_repeat", "seat": "R2S2", "cheater": True},
                      {"role": "calculator", "seat": "R3S3", "cheater": False}]}

    def al(*rows):
        return [{"track_id": s, "event_type": e, "t_alert": str(t)} for s, e, t in rows]
    alerts = {"procta": al(("R1S1", "phone_in_hand", 12)),
              "temporal": al(("R1S1", "phone_in_hand", 12), ("R3S3", "phone_in_hand", 8)),
              "frame": al(("R1S1", "phone_in_hand", 12), ("R1S1", "phone_in_hand", 31), ("R3S3", "phone_in_hand", 8),
                          ("R5S5", "phone_in_hand", 70))}
    sc = Z.score_run(1, gt, meta, alerts)
    assert [i["caught"] for i in sc["procta"]["incidents"]] == [True, False]
    assert sc["frame"]["incidents"][0]["alerts"] == 2 and sc["frame"]["false"] == 2
    assert sc["temporal"]["innocents_flagged"] == ["R3S3"] and sc["procta"]["innocents_flagged"] == []
    assert sc["frame"]["bystanders_flagged"] == ["R5S5"] and sc["frame"]["chance_hits"] >= 1
    agg = Z.aggregate([(1, "easy", sc)])
    assert agg["procta"]["caught"] == 1 and agg["procta"]["precision"] == 1.0
    assert agg["frame"]["alerts_per_caught_incident"] == 2.0


def test_fewer_students_keep_every_cheater_and_use_only_occupied_desks(tmp_path):
    seats = H.occupied_seats(15)
    assert len(seats) == 15 and {H.parse(s)[0] for s in seats} == set(range(1, H.ROWS + 1))
    try:
        for seed in (201, 206, 211, 216):
            scn = E.generate(seed, version=3, students=15)
            present = set(H.seat_ids())
            assert present == set(seats) and scn.meta["students"] == 15
            assert sum(r["cheater"] for r in scn.meta["roles"]) == len(E.CHEATERS_V3)
            assert all(e.seat in present and (e.partner is None or e.partner in present) for e in scn.events)
            assert {e.seat for e in scn.events if e.kind.startswith("fidget_")} == present
        import scenario_files as F
        p = tmp_path / "n15.json"
        p.write_text(json.dumps({"students": 15, "duration": 60,
                                 "events": [{"kind": "phone", "seat": "R1S1", "start": 5, "duration": 8}]}), encoding="utf-8")
        try:
            F.load(p)
            assert False, "an event on an empty desk must be rejected"
        except ValueError as e:
            assert "empty desk" in str(e)
    finally:
        H.set_students(None)
    assert len(H.seat_ids()) == H.ROWS * H.SEATS
