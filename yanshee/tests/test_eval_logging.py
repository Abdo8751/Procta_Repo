"""Evaluation-guide logging and tools: loggers, replay from observations, script alignment, splits,
error table, coverage, check_session, blinded clips, threshold sweep (synthetic session, no robot/YOLO)."""
import csv
import json
import sys

import cv2
import numpy as np
import pytest

import evaluate
from procta_yanshee.config import DetectionSettings, VerifierSettings
from procta_yanshee.detector import Observation
from procta_yanshee.health import HealthMonitor
from procta_yanshee.session import ConditionKeys, CsvLog, ObservationLog, read_observations, write_alerts
from procta_yanshee.verifier import Verifier
from replay import run_from_obs
from tools import check_session, export_clips

FPS, SECS, T0 = 10, 40, 1000.0


def observation(t):
    phone = 10 <= t - T0 < 17 or 20 <= t - T0 < 23        # 7 s phone, then a 3 s phone use
    return [Observation((0, 1), np.array([100, 100, 220, 400.0]), phone, phone, 0.0, None, 0.9)]


def make_session(d, split="test", script=True):
    d.mkdir(parents=True)
    vw = cv2.VideoWriter(str(d / "video.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (320, 240))
    obslog = ObservationLog(d / "observations.csv")
    with open(d / "frames.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame_idx", "t", "view", "angle", "moving", "crop"])
        v = Verifier(VerifierSettings(config="B3"), DetectionSettings())
        for i in range(SECS * FPS):
            t = T0 + i / FPS
            moving = 1 if 300 <= i < 305 else 0
            w.writerow([i, "%.3f" % t, 0, 90, moving, ""])
            img = np.full((240, 320, 3), (i * 3) % 255, np.uint8)
            vw.write(img)
            if not moving:
                obs = observation(t)
                obslog.log(i, t, obs, 1)
                v.update(t, 0, obs)
        v.finish(t)
    vw.release()
    obslog.close()
    write_alerts(d / "alerts_B3.csv", v.alerts)            # what the LIVE run produced
    b0 = Verifier(VerifierSettings(config="B0"), DetectionSettings())
    for i in range(SECS * FPS):
        if not 300 <= i < 305:
            b0.update(T0 + i / FPS, 0, observation(T0 + i / FPS))
    write_alerts(d / "alerts_B0.csv", b0.alerts)
    with open(d / "gt.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seat", "event", "start_t", "end_t"])
        w.writerow(["S1", "E1_phone", T0 + 10, T0 + 17])
        w.writerow(["S1", "lookalike", T0 + 20, T0 + 23])          # calculator: B0 alerts on it
        w.writerow(["S1", "E3_head", T0 + 30, T0 + 36])            # never detected -> missed
    if script:
        with open(d / "script.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["time_mm_ss", "start_s", "seat", "event", "instruction", "duration_s", "tag"])
            w.writerow(["00:11", 11, "S1", "E1_phone", "phone half covered", 7, "occlusion"])
            w.writerow(["00:20", 20, "S1", "lookalike", "hold calculator for 6 s", 6, ""])
            w.writerow(["00:31", 31, "S1", "E3_head", "turn head", 6, ""])
    with open(d / "conditions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t", "key", "label", "state"])
        w.writerow([T0 + 9, "o", "occlusion", "start"])
        w.writerow([T0 + 12, "o", "occlusion", "stop"])
    with open(d / "health.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t", "kind", "value", "detail"])
        w.writerow([T0 + 30, "frame_gap", "0.8", ""])
        w.writerow([T0 + 1, "battery", "80", "start"])
    (d / "meta.json").write_text(json.dumps({
        "split": split, "scan": "static", "lighting": "dim", "position": "pos1", "t_begin": T0,
        "frame_size": [320, 240], "args": {"config": "B3"},
        "session_info": {"participants": "1", "participant_map": {"S1": "P1"}}}))
    (d / "seats.json").write_text(json.dumps({"0": [{"seat": "S1", "x0": 0.0, "x1": 1.0}]}))
    return d


@pytest.fixture
def session(tmp_path):
    return make_session(tmp_path / "T1_x")


# ---------------- loggers ----------------
def test_csvlog_buffers_and_observations_round_trip(tmp_path):
    log = CsvLog(tmp_path / "a.csv", ["x"], flush_s=3600)
    log.row(1)
    assert open(tmp_path / "a.csv").read().strip() == "x"           # still in memory: no disk write
    log.close()
    assert open(tmp_path / "a.csv").read().split() == ["x", "1"]
    ol = ObservationLog(tmp_path / "o.csv")
    ol.log(7, 12.5, [Observation((1, 4), np.array([1, 2, 3, 4.0]), True, False, -0.25, None, 0.77)], 2)
    ol.close()
    o = read_observations(tmp_path / "o.csv")[7][0]
    assert o.key == (1, 4) and o.phone_near and not o.phone_in_box and o.head_ratio == -0.25
    assert o.person_conf == 0.77 and list(o.box) == [1, 2, 3, 4]


def test_condition_keys(tmp_path):
    ck = ConditionKeys(tmp_path / "c.csv")
    assert ck.key("o", 1.0) == "MARK occlusion start" and ck.status() == ["COND open: occlusion"]
    assert ck.key("x", 2.0) == "MARK unusual (note)"
    assert ck.key("p", 2.5) is None                                   # not a condition key
    ck.key("l", 3.0)
    ck.close(9.0)                                                     # open ones are stopped at the end
    rows = list(csv.DictReader(open(tmp_path / "c.csv")))
    assert [(r["label"], r["state"]) for r in rows] == [("occlusion", "start"), ("unusual", "note"),
                                                       ("lighting", "start"), ("occlusion", "stop"),
                                                       ("lighting", "stop")]


def test_health_monitor(tmp_path, monkeypatch):
    class Cam:
        reconnects, status = 0, "streaming"
        def fps(self): return 10.0

    class Scan:
        log, errors = [(1.0, 0, 90, "start")], []

    cam, scan = Cam(), Scan()
    h = HealthMonitor(tmp_path / "h.csv", type("L", (), {"battery": lambda self: 77})(), cam)
    h.start(80)
    h.frame(100.0, 100.0, False, True, scan)
    h.frame(100.1, 101.2, True, False, scan)                         # 1.2 s gap, head moving
    cam.reconnects = 1
    scan.errors.append("timeout")
    h.frame(100.2, 101.3, False, True, scan)
    h.close(200.0)
    kinds = [r["kind"] for r in csv.DictReader(open(tmp_path / "h.csv"))]
    assert kinds == ["battery", "head_command", "frame_gap", "camera_reconnect", "head_error", "skipped_moving_total"]


# ---------------- replay from observations ----------------
def test_replay_from_obs_reproduces_the_live_alerts(session):
    vers, events = run_from_obs(session, {"B3": VerifierSettings(config="B3"), "B0": VerifierSettings(config="B0")})
    live = list(csv.DictReader(open(session / "alerts_B3.csv")))
    again = [a.row() for a in vers["B3"].alerts]
    assert [(r["event"], float(r["open_t"])) for r in live] == [(r["event"], r["open_t"]) for r in again]
    assert len(vers["B0"].alerts) > len(vers["B3"].alerts)


# ---------------- evaluate: tags, conditions, splits, errors, coverage ----------------
def test_script_tags_conditions_and_error_table(session):
    gt = {g["event"]: g for g in evaluate.load_gt(session)}
    assert gt["E1_phone"]["tag"] == "occlusion" and gt["E1_phone"]["conditions"] == ["occlusion"]
    assert gt["lookalike"]["tag"] == "lookalike: hold calculator for 6 s" and gt["lookalike"]["conditions"] == []
    metas = {str(session): evaluate.read_meta(session)}
    delays, errors, _ = evaluate.delays_and_errors([str(session)], ["B0", "B3"], metas)
    missed = [e for e in errors if e["kind"] == "missed"]
    false = [e for e in errors if e["kind"] == "false alert"]
    assert {(e["config"], e["event"]) for e in missed} == {("B0", "E3_head"), ("B3", "E3_head")}
    assert any(e["config"] == "B0" and e["tag"].startswith("lookalike: hold calculator") for e in false)
    assert all(d["delay_s"] >= -2 for d in delays) and {d["config"] for d in delays} == {"B0", "B3"}


def test_unscripted_when_no_script_line_matches(tmp_path):
    d = make_session(tmp_path / "T2", script=False)
    (d / "script.csv").write_text("time_mm_ss,start_s,seat,event,instruction,duration_s,tag\n"
                                  "05:00,300,S1,E1_phone,phone,5,\n")
    assert {g["tag"] for g in evaluate.load_gt(d)} == {"unscripted"}


def test_splits_are_never_pooled_and_reports_are_written(tmp_path, monkeypatch, capsys):
    t = make_session(tmp_path / "T1", "test")
    p = make_session(tmp_path / "P0", "pilot")
    out = tmp_path / "results"
    monkeypatch.setattr(sys, "argv", ["evaluate.py", str(t), str(p), "--configs", "B0", "B3", "--results", str(out)])
    evaluate.main()
    assert "evaluated SEPARATELY" in capsys.readouterr().out
    for split, name in (("test", "T1"), ("pilot", "P0")):
        md = (out / split / "results.md").read_text()
        assert name in md and ("P0" if split == "test" else "T1") not in md.split("Sessions:")[1].split("\n")[0]
        for f in ("results.csv", "breakdown.csv", "delays.csv", "errors.csv", "coverage.csv", "track_ids.csv",
                  "health.csv", "gt_tagged.csv", "by_tag_condition.csv"):
            assert (out / split / f).exists(), f
    cov = list(csv.DictReader(open(out / "test" / "coverage.csv")))
    assert cov[0]["seat"] == "S1" and cov[0]["participant"] == "P1" and float(cov[0]["pct"]) > 90
    trk = list(csv.DictReader(open(out / "test" / "track_ids.csv")))
    assert trk[0]["track_ids"] == "1" and trk[0]["id_switches"] == "0"
    bd = list(csv.DictReader(open(out / "test" / "breakdown.csv")))
    assert {r["factor"] for r in bd} == {"session", "scan", "lighting", "position"}
    assert any(r["factor"] == "lighting" and r["value"] == "dim" for r in bd)


# ---------------- tools ----------------
def test_check_session(session, tmp_path):
    r = check_session.check(session, min_minutes=0.5)
    assert r["status"] == "OK", r
    (session / "gt.csv").write_text("seat,event,start_t,end_t\n")          # operator forgot the keys
    assert check_session.check(session, min_minutes=0.5)["status"] == "WARN"
    (session / "video.mp4").unlink()
    assert check_session.check(session)["status"] == "REDO"
    check_session.banner(check_session.check(session))


def test_export_clips_is_blinded(session):
    items = export_clips.export(session, ["B3", "B0"], seed=1)
    clips = sorted(p.name for p in (session / "clips").glob("*.mp4"))
    assert len(clips) == len(items) >= 2
    assert not any("B0" in c or "B3" in c for c in clips)                  # config hidden in the names
    sheet = list(csv.DictReader(open(session / "clips" / "review_sheet.csv")))
    assert list(sheet[0]) == ["clip", "usable_yes_no", "decision_confirm_dismiss", "seconds_to_decide"]
    key = list(csv.DictReader(open(session / "review_key_PRIVATE.csv")))
    assert {k["config"] for k in key} == {"B0", "B3"} and not (session / "clips" / "review_key_PRIVATE.csv").exists()
    cap = cv2.VideoCapture(str(session / "clips" / key[0]["clip"]))
    assert 30 <= cap.get(cv2.CAP_PROP_FRAME_COUNT) <= 65                  # about 6 s at 10 fps


def test_sweep_runs_grid_and_writes_plots(session, tmp_path):
    from tools import sweep
    rows, hours, per_session, names = sweep.run([str(session)])
    assert len(rows) == 26 and any(r["config"] == "B0" for r in rows)
    frozen = next(r for r in rows if (r["window_s"], r["min_fraction"]) == sweep.FROZEN)
    assert frozen["recall"] == 0.5                                          # phone yes, head no
    out = tmp_path / "plots"
    sweep.plots(rows, out)
    aid = per_session[str(session)][names[("B3",) + sweep.FROZEN]].alerts[0].alert_id
    p = sweep.trace(str(session), aid, per_session[str(session)], names, out)
    for f in ("pr_vs_threshold.png", "false_per_hour_vs_window.png", "delay_b0_vs_b3.png", p.name):
        assert (out / f).stat().st_size > 5000, f
