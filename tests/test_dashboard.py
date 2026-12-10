"""Phone dashboard (ported from the original PROCTA) + the Yanshee bridge + the exam context in B2/B3."""
import csv
import io
import json
import time

import numpy as np
import pytest

import decision_summary as DS
from procta_yanshee.config import DetectionSettings, VerifierSettings
from procta_yanshee.context import ExamContext
from procta_yanshee.dashboard import client
from procta_yanshee.dashboard.frames import FrameBuffer
from procta_yanshee.dashboard.server import create_app
from procta_yanshee.dashboard.store import Store
from procta_yanshee.dashboard.yanshee import YansheeDashboard
from procta_yanshee.detector import Observation
from procta_yanshee.verifier import Alert, Verifier

LOCAL, LAN = {"REMOTE_ADDR": "127.0.0.1"}, {"REMOTE_ADDR": "192.168.1.23"}


def jpeg(color=(40, 120, 200)):
    import cv2
    img = np.zeros((48, 64, 3), np.uint8)
    img[:] = color
    return cv2.imencode(".jpg", img)[1].tobytes()


@pytest.fixture
def app(tmp_path):
    tok = Store(tmp_path).create_session("Room B204")
    a = create_app(tmp_path, token=tok, url=f"http://192.168.1.10:8000/s/{tok}")
    a.config["TESTING"] = True
    return a, tok, tmp_path


def post_alert(c, tok, packet=None, frames=3, env=LOCAL):
    data = {"packet": json.dumps(packet or {"seat": "S2", "event": "E1_phone", "config": "B3", "confidence": 0.81})}
    for i in range(1, frames + 1):
        data[f"frame{i}"] = (io.BytesIO(jpeg()), f"f{i}.jpg", "image/jpeg")
    return c.post(f"/api/s/{tok}/alerts", data=data, content_type="multipart/form-data", environ_base=env)


# ---------------- server / store (original tests) ----------------
def test_token_check(app):
    a, tok, root = app
    c = a.test_client()
    assert c.get(f"/s/{tok}").status_code == 200
    for bad in ("nope-nope-nope", "x", "../../etc", tok + "x"):
        r = c.get(f"/s/{bad}")
        assert r.status_code == 404 and b"Session not found" in r.data
        assert c.get(f"/api/s/{bad}/alerts").status_code == 404
    c.post("/host/end", data={"token": tok}, environ_base=LOCAL)
    assert c.get(f"/s/{tok}").status_code == 404
    assert post_alert(c, tok).status_code == 404


def test_create_patch_and_ok_or_false_alarm_decisions(app):
    a, tok, root = app
    c = a.test_client()
    r = post_alert(c, tok)
    al = r.get_json()
    assert r.status_code == 201 and al["id"] == 1 and len(al["frames"]) == 3 and al["decision"] is None
    assert c.get(f"/media/{tok}/{al['frames'][0]}").status_code == 200
    r = c.patch(f"/api/s/{tok}/alerts/1", json={"sightings": 3, "last_seen": 41.5}, environ_base=LOCAL)
    assert r.get_json()["sightings"] == 3
    time.sleep(0.05)
    r = c.post(f"/api/s/{tok}/alerts/1/decision", json={"decision": "ignore"}, environ_base=LAN)  # false alarm
    assert r.status_code == 200 and r.get_json()["decision"] == "ignore"
    rows = list(csv.DictReader(open(root / tok / "decisions.csv", encoding="utf-8")))
    assert rows[0]["decision"] == "ignore" and rows[0]["event"] == "E1_phone" and rows[0]["config"] == "B3"
    r = c.post(f"/api/s/{tok}/alerts/1/decision", json={"decision": None}, environ_base=LAN)      # undo
    assert r.get_json()["decision"] is None
    assert c.post(f"/api/s/{tok}/alerts/1/decision", json={"decision": "cheating"}).status_code == 400


def test_pipeline_and_host_routes_are_laptop_only(app):
    a, tok, root = app
    c = a.test_client()
    assert post_alert(c, tok, env=LAN).status_code == 403          # nobody on the Wi-Fi can inject alerts
    assert c.get("/host", environ_base=LAN).status_code == 403
    assert c.get("/host", environ_base=LOCAL).status_code == 200
    assert c.get("/host/qr.png", environ_base=LOCAL).data[:4] == b"\x89PNG"   # the QR code


def test_frame_buffer_three_frames():
    fb = FrameBuffer(seconds=8, height=480)
    for k in range(100):
        fb.push(k / 8, np.full((480, 640, 3), 200, np.uint8))
    shots = fb.snapshot(t_start=6.0, t_alert=12.0, box=(100, 100, 300, 400), label="S2 phone in hand")
    assert len(shots) == 3 and all(s[:2] == b"\xff\xd8" for s in shots)


def test_client_never_raises_without_server(monkeypatch):
    monkeypatch.setattr(client, "base_url", lambda: "http://127.0.0.1:9")   # nothing listens there
    client.push_alert("tok123", {"event": "E1_phone"}, [jpeg()], key=1)
    client.update_alert("tok123", 1, {"sightings": 2})
    client.flush(5)


# ---------------- Yanshee bridge ----------------
def alert(config="B3", event="E1_phone", conf=0.72, seat=""):
    return Alert(7, (0, 3), event, config, 1000.0 + 20, 1000.0 + 20, reason="Phone near hand in 72% of frames over 2.9 s",
                 confidence=conf, seat=seat)


def test_dashboard_shows_only_b2_b3(monkeypatch):
    monkeypatch.setattr(client, "session_alive", lambda tok, timeout=0.8: True)
    for cfg in ("B0", "B1"):
        d = YansheeDashboard(VerifierSettings(config=cfg), 1000.0, token="tok123")
        assert not d.on and "B2/B3" in d.status
    for cfg in ("B2", "B3"):
        assert YansheeDashboard(VerifierSettings(config=cfg), 1000.0, token="tok123").on
    assert not YansheeDashboard(VerifierSettings(config="B3"), 1000.0, token="").on        # no session
    assert not YansheeDashboard(VerifierSettings(config="B3"), 1000.0, token="tok123", enabled=False).on


def test_dashboard_sends_open_with_evidence_and_extend(monkeypatch):
    sent = []
    monkeypatch.setattr(client, "session_alive", lambda tok, timeout=0.8: True)
    monkeypatch.setattr(client, "push_alert", lambda tok, p, fr, key=None: sent.append(("push", key, p, fr)))
    monkeypatch.setattr(client, "update_alert", lambda tok, key, f: sent.append(("patch", key, f)))
    d = YansheeDashboard(VerifierSettings(config="B3"), 1000.0, token="tok123")
    ob = Observation((0, 3), np.array([100, 100, 300, 400.0]), True, True, None)
    for k in range(200):                                  # 20 s of frames at 10 fps
        d.frame(1000.0 + k / 10, np.full((480, 640, 3), 150, np.uint8), [ob])
    a = alert()
    d.alert("open", a)
    d.alert("close", a)                                   # nothing to send
    a.merged, a.last_t = 1, 1000.0 + 35
    d.alert("extend", a)
    kind, key, p, frames = sent[0]
    assert kind == "push" and key == 7 and len(frames) == 3
    assert p["event_name"] == "Phone in hand" and p["config"] == "B3" and p["seat"] == "view 0 id 3"
    assert p["t_alert"] == 20.0 and p["t_start"] == 17.0                  # session seconds, 3 s window
    assert "seen in 72% of the frames" in p["uncertainty"] and "Phone near hand" in p["reason"]
    assert sent[1] == ("patch", 7, {"sightings": 2, "last_seen": 35.0})
    assert len(sent) == 2


def test_decision_summary_counts_false_alarms(tmp_path):
    st = Store(tmp_path)
    tok = st.create_session("exam B3")
    for k, dec in enumerate(["ok", "ok", "ignore"]):
        a = st.add_alert(tok, {"seat": "S1", "event": "E1_phone", "config": "B3"}, [])
        st.decide(tok, a["id"], dec)
    st.add_alert(tok, {"seat": "S2", "event": "E3_head", "config": "B3"}, [])    # not decided
    st.end_session(tok)
    rows, hours = DS.load(tmp_path)
    s = {(r["config"], r["event"]): r for r in DS.summarize(rows, hours)}
    assert s[("B3", "E1_phone")]["ignore_pct"] == pytest.approx(33.3)
    assert s[("B3", "all")]["alerts"] == 4 and s[("B3", "all")]["false_alarms_per_hour"] > 0
    assert "Ignore (false alarm)" in DS.markdown(DS.summarize(rows, hours))


# ---------------- exam context in B2/B3 ----------------
CTX = ExamContext({"views": {"default": {"allowed_look_sides": ["left"], "allowed_look_reason": "clock",
                                         "ignore_zones": [[0.8, 0.0, 1.0, 1.0]], "ignore_reason": "invigilator"}}})


def run(cfg, obs_fn, secs=12, ctx=CTX):
    v = Verifier(VerifierSettings(config=cfg), DetectionSettings(), exam_context=ctx)
    v.frame_wh = (640, 480)
    for k in range(int(secs * 10)):
        v.update(k / 10, 0, obs_fn(k / 10))
    v.finish(secs)
    return v


def person(x, ratio=0.0, phone=False):
    return Observation((0, 1), np.array([x - 50, 100, x + 50, 400.0]), phone, phone, ratio)


def test_context_ignores_people_in_ignore_zones_only_in_b2_b3():
    invig = lambda t: [person(580, phone=t > 4)]           # centre x = 0.9 -> invigilator zone
    assert len(run("B1", invig).alerts) == 1               # B1 has no context: alerts
    v3 = run("B3", invig)
    assert v3.alerts == [] and v3.context_skips["ignored person (invigilator)"] > 0
    student = lambda t: [person(300, phone=t > 4)]
    assert len(run("B3", student).alerts) == 1             # a student with a phone still alerts


def test_context_allows_looking_to_the_clock_side():
    # after calibration (straight), the head turns 0.6 to one side for 7 s
    left = lambda t: [person(300, ratio=-0.6 if t > 4 else 0.0)]      # towards the clock side: allowed
    right = lambda t: [person(300, ratio=+0.6 if t > 4 else 0.0)]     # towards the neighbour
    assert [a.event for a in run("B3", left).alerts] == []
    assert [a.event for a in run("B3", right).alerts] == ["E3_head"]
    assert [a.event for a in run("B3", left, ctx=None).alerts] == ["E3_head"]   # without context: alerts


def test_context_file_is_optional(tmp_path):
    assert ExamContext.load(tmp_path / "missing.json") is None
    p = tmp_path / "exam_context.json"
    p.write_text(json.dumps(CTX.to_dict()))
    assert ExamContext.load(p).look_allowed(0, -0.5) and not ExamContext.load(p).look_allowed(0, 0.5)
