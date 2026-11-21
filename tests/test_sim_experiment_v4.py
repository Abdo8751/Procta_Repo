"""Experiment v4: every student busy, subtle cheaters, many look-alikes; the candidate log ("what PROCTA saw"),
the signal log + tuning replay, and a new phone session (new QR) for every run."""

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "sim"), str(ROOT / "sim" / "tools"), str(ROOT)]

import experiment as E  # noqa: E402
import hall_layout as H  # noqa: E402
from perception import Perception  # noqa: E402
from pipeline import Pipeline  # noqa: E402


def _perc(raw, ctx=None, notes=(), present=("R1S1", "R1S2", "R2S3")):
    ctx = dict(raw if ctx is None else ctx)
    return Perception(signals=ctx, present=set(present), raw=dict(raw), ctx=ctx, notes=list(notes))


def test_v4_exams_keep_every_student_busy_with_subtle_cheaters_and_many_lookalikes():
    H.set_students(None)
    for seed in (1, 2, 201):
        scn = E.generate(seed, version=4)
        assert scn.to_json() == E.generate(seed, version=4).to_json()             # reproducible
        assert scn.duration == E.DURATION_V4 and scn.meta["human_motion"] is True
        assert {e.seat for e in scn.events} == set(H.seat_ids())                  # nobody only sits there
        gt = scn.ground_truth()
        cheat = [r for r in scn.meta["roles"] if r["cheater"]]
        assert [r["role"] for r in cheat] == list(E.CHEATERS_V4)
        assert len([r for r in scn.meta["roles"] if not r["cheater"]]) >= len(E.INNOCENTS_V4)
        kinds = Counter(r[0] for r in gt)
        assert kinds["lookalike_fidget"] > 250                                    # ~ one every 15 s per student
        assert kinds["cheat_sheet"] == 1 and kinds["lookalike_looking_around"] >= 3
        steps = [e for e in scn.events if e.note.startswith("step:")]
        assert any(e.pose == "phone_lap_down" for e in steps) and any(e.pose == "sheet_peek" for e in steps)
        assert all(e.pose in H.POSES for e in scn.events)
        for seat in H.seat_ids():                                                 # one thing at a time per student
            spans = sorted((e.start, e.end) for e in scn.events if e.seat == seat and not e.note.startswith("step:"))
            assert all(b0 <= a1 for (_, b0), (a1, _) in zip(spans, spans[1:])), seat


def test_v4_scenario_files_get_the_new_everyday_behaviour(tmp_path):
    import scenario_files as F
    p = tmp_path / "v4.json"
    p.write_text(json.dumps({"name": "v4", "duration": 120, "realistic_students": True, "everyday_movements": True,
                             "events": [{"kind": "phone_sneaky", "seat": "R2S3", "start": 5, "duration": 40}]}))
    poses = {e.pose for e in F.load(p).events if e.kind.startswith("fidget_")}
    assert poses & {"adjust_chair", "think_up", "read_close", "rub_eyes", "drink", "turn_page", "lean_back"}


def test_candidate_log_records_what_procta_saw_and_why_it_was_dismissed(tmp_path):
    pipe = Pipeline("P", tmp_path, 1, tmp_path, evidence=False, clips=False, peeks=True, signal_log=True, phone=False)
    phone, calc, head = ("R1S1", "phone_in_hand"), ("R1S2", "phone_in_hand"), ("R2S3", "head_turned")
    note = [("R1S2", "permitted_device", "calculator in hand (permitted)")]
    for i in range(60):                                   # 4 s: a phone (alert), a calculator (context)
        pipe.step(i / 15, _perc({phone: 0.85, calc: 0.6}, {phone: 0.85}, note))
    for i in range(60):                                   # one head turn of 4 s: confirmed, held, never repeated
        pipe.step(10 + i / 15, _perc({head: 0.8}))
    for i in range(5):                                    # a 0.3 s flicker: too short
        pipe.step(20 + i / 15, _perc({phone: 0.8}))
    pipe.step(25.0, _perc({}))
    pipe.close(26.0)
    rows = list(csv.DictReader(open(tmp_path / "candidates.csv", encoding="utf-8")))
    got = [(r["seat"], r["event"], r["outcome"]) for r in rows]
    assert got == [("R1S1", "phone_in_hand", "alert"), ("R1S2", "phone_in_hand", "context"),
                   ("R2S3", "head_turned", "not_repeated"), ("R1S1", "phone_in_hand", "too_short")]
    assert rows[1]["reason"] == "calculator in hand (permitted)"
    with gzip.open(tmp_path / "signals.jsonl.gz", "rt", encoding="utf-8") as f:
        frames = [json.loads(x) for x in f]
    assert len(frames) == 126 and frames[0]["raw"] and frames[0]["ctx"] == [["R1S1", "phone_in_hand", 0.85]]


def test_tuning_replay_reproduces_the_run(tmp_path):
    import pipeline as P
    import tune_v4 as T
    pipe = Pipeline("P", tmp_path, 1, tmp_path, evidence=False, clips=False, peeks=True, signal_log=True, phone=False)
    down = ("R2S3", "looking_down")
    for start in (5.0, 40.0):                             # two head-downs of 5 s, 35 s apart (repeated)
        for i in range(75):
            pipe.step(start + i / 15, _perc({down: 0.7}))
        pipe.step(start + 6, _perc({}))
    pipe.close(50.0)
    logged = [(a["track_id"], a["event_type"], a["t_alert"])
              for a in csv.DictReader(open(tmp_path / "alerts_procta.csv", encoding="utf-8"))]
    rep = T.replay(tmp_path, P.LOOKING_DOWN_S, tmp_path / "r.csv", P.LOOKING_DOWN_REPEAT)
    assert [(a["track_id"], a["event_type"], a["t_alert"]) for a in rep] == logged and logged
    single = T.replay(tmp_path, P.LOOKING_DOWN_S, tmp_path / "r.csv", repeat=False)
    repeat = T.replay(tmp_path, P.LOOKING_DOWN_S, tmp_path / "r.csv", repeat=True)
    assert float(single[0]["t_alert"]) < 10.0 < 40.0 < float(repeat[0]["t_alert"])   # repeat: only the 2nd one alerts


def test_scoring_v4_counts_head_down_on_a_phone_cheater_and_false_alerts_per_minute():
    import summarize_exp as Z
    Z.RULES = Z.RULES_V3
    gt = [{"event_type": "phone_in_hand", "start_s": "10", "end_s": "60", "seat": "R1S1", "note": "inc=1 phone_knees 1/1"},
          {"event_type": "lookalike_looking_around", "start_s": "0", "end_s": "100", "seat": "R2S2",
           "note": "innocent nervous_looker"},
          {"event_type": "lookalike_fidget", "start_s": "70", "end_s": "74", "seat": "R3S3", "note": "normal adjust_chair"}]
    meta = {"roles": [{"inc": 1, "role": "phone_knees", "seat": "R1S1", "cheater": True},
                      {"role": "nervous_looker", "seat": "R2S2", "cheater": False}], "duration": 240.0,
            "candidates": [{"seat": "R1S1", "event": "looking_down", "t_start": "20", "t_end": "24", "outcome": "alert"},
                           {"seat": "R2S2", "event": "head_turned", "t_start": "30", "t_end": "31", "outcome": "too_short"},
                           {"seat": "R3S3", "event": "phone_in_hand", "t_start": "71", "t_end": "72", "outcome": "context"}]}
    a = [{"track_id": "R1S1", "event_type": "looking_down", "t_alert": "24"},
         {"track_id": "R2S2", "event_type": "head_turned", "t_alert": "50"}]
    sc = Z.score_run(1, gt, meta, {r: a for r in Z.RULES})
    Z.RULES = ("frame", "temporal", "procta")
    assert sc["procta"]["incidents"][0]["caught"] and sc["procta"]["false"] == 1
    assert sc["procta"]["minutes"] == 4.0
    c = sc["_candidates"]
    assert c["by_group"] == {"cheating": {"alert": 1}, "lookalike": {"too_short": 1}, "everyday": {"context": 1}}


def test_every_run_gets_a_new_phone_session(tmp_path):
    from procta.dashboard.server import create_app
    from procta.dashboard.store import Store
    tok = Store(tmp_path).create_session("first run")
    app = create_app(tmp_path, token=tok, url=f"http://192.168.1.10:8000/s/{tok}")
    c = app.test_client()
    local = {"REMOTE_ADDR": "127.0.0.1"}
    assert c.post("/host/new", json={"name": "x"}, environ_base=local).status_code == 403            # no header
    assert c.post("/host/new", json={"name": "x"}, headers={"X-PROCTA": "1"},
                  environ_base={"REMOTE_ADDR": "192.168.1.23"}).status_code == 403                   # not the laptop
    r = c.post("/host/new", json={"name": "demo_v4 · P · 14:02"}, headers={"X-PROCTA": "1"}, environ_base=local)
    new = r.get_json()
    assert r.status_code == 200 and new["token"] != tok and new["url"] == f"http://192.168.1.10:8000/s/{new['token']}"
    assert c.get(f"/s/{tok}").status_code == 404                                  # the old link stops working
    assert c.get(f"/s/{new['token']}").status_code == 200
    assert c.get("/host/token", environ_base=local).get_json()["token"] == new["token"]
    assert json.loads((tmp_path / "active.json").read_text())["token"] == new["token"]
    assert b"/host/qr.png" in c.get("/host", environ_base=local).data


def test_v5_is_much_busier_and_keeps_v4_unchanged():
    H.set_students(None)
    v4, v5 = E.generate(201, version=4), E.generate(201, version=5)
    assert v5.to_json() == E.generate(201, version=5).to_json()                 # reproducible
    c5 = [r for r in v5.meta["roles"] if r["cheater"]]
    assert len(c5) == 8 and len({e.note.split()[0] for e in v5.events if e.note.startswith("inc=")}) == 8   # all placed
    assert len([r for r in v5.meta["roles"] if not r["cheater"]]) == len(E.INNOCENTS_V5) == 21
    fid = lambda s: sum(1 for e in s.events if e.kind.startswith("fidget_"))
    assert fid(v5) > fid(v4) * 1.1                                              # everyday movement more often
    assert len([r for r in v4.meta["roles"] if r["cheater"]]) == 5                # v4 untouched
