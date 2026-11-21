"""Phone dashboard: token check, the create / patch / decision endpoints, the decisions file, laptop-only routes,
the 3-frame clip writer and the pipeline client."""

import csv
import io
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from procta.dashboard import client  # noqa: E402
from procta.dashboard.frames import FrameBuffer  # noqa: E402
from procta.dashboard.server import create_app  # noqa: E402
from procta.temporal import Alert  # noqa: E402

LOCAL, LAN = {"REMOTE_ADDR": "127.0.0.1"}, {"REMOTE_ADDR": "192.168.1.23"}


def jpeg(color=(40, 120, 200)):
    import cv2
    img = np.zeros((48, 64, 3), np.uint8)
    img[:] = color
    return cv2.imencode(".jpg", img)[1].tobytes()


@pytest.fixture
def app(tmp_path):
    from procta.dashboard.store import Store
    tok = Store(tmp_path).create_session("Room B204")
    a = create_app(tmp_path, token=tok, url=f"http://192.168.1.10:8000/s/{tok}")
    a.config["TESTING"] = True
    return a, tok, tmp_path


def post_alert(c, tok, packet=None, frames=3, env=LOCAL):
    data = {"packet": json.dumps(packet or {"seat": "R3S2", "row": 3, "col": 2, "event": "phone_in_hand",
                                            "config": "B3", "confidence": 0.81})}
    for i in range(1, frames + 1):
        data[f"frame{i}"] = (io.BytesIO(jpeg()), f"f{i}.jpg", "image/jpeg")
    return c.post(f"/api/s/{tok}/alerts", data=data, content_type="multipart/form-data", environ_base=env)


def test_token_check(app):
    a, tok, root = app
    c = a.test_client()
    assert c.get(f"/s/{tok}").status_code == 200
    for bad in ("nope-nope-nope", "x", "../../etc", tok + "x"):
        r = c.get(f"/s/{bad}")
        assert r.status_code == 404 and b"Session not found" in r.data
        assert c.get(f"/api/s/{bad}/alerts").status_code == 404
    c.post("/host/end", data={"token": tok}, environ_base=LOCAL)            # ended session -> not found
    assert c.get(f"/s/{tok}").status_code == 404
    assert c.get(f"/api/s/{tok}/alerts").status_code == 404
    assert post_alert(c, tok).status_code == 404


def test_create_patch_and_decision_endpoints(app):
    a, tok, root = app
    c = a.test_client()
    r = post_alert(c, tok)
    assert r.status_code == 201
    al = r.get_json()
    assert al["id"] == 1 and len(al["frames"]) == 3 and al["decision"] is None and al["seat"] == "R3S2"
    assert all((root / tok / "clips" / f).exists() for f in al["frames"])
    assert c.get(f"/media/{tok}/{al['frames'][0]}").status_code == 200

    r = c.patch(f"/api/s/{tok}/alerts/1", json={"sightings": 3, "last_seen": 41.5}, environ_base=LOCAL)
    assert r.status_code == 200 and r.get_json()["sightings"] == 3 and r.get_json()["updated"]
    assert c.patch(f"/api/s/{tok}/alerts/99", json={"sightings": 2}, environ_base=LOCAL).status_code == 404

    time.sleep(0.05)
    r = c.post(f"/api/s/{tok}/alerts/1/decision", json={"decision": "ok"}, environ_base=LAN)    # the phone
    d = r.get_json()
    assert r.status_code == 200 and d["decision"] == "ok" and d["time_to_decision_s"] >= 0.04
    rows = list(csv.DictReader(open(root / tok / "decisions.csv", encoding="utf-8")))
    assert rows[0]["decision"] == "ok" and rows[0]["seat"] == "R3S2" and rows[0]["config"] == "B3"
    assert list(rows[0]) == ["alert_id", "seat", "event", "created", "decided", "decision", "time_to_decision_s", "config"]

    r = c.post(f"/api/s/{tok}/alerts/1/decision", json={"decision": None}, environ_base=LAN)   # undo
    assert r.get_json()["decision"] is None
    assert list(csv.DictReader(open(root / tok / "decisions.csv", encoding="utf-8")))[0]["decision"] == ""
    assert c.post(f"/api/s/{tok}/alerts/1/decision", json={"decision": "cheating"}).status_code == 400
    listed = c.get(f"/api/s/{tok}/alerts", environ_base=LAN).get_json()
    assert listed["session"]["name"] == "Room B204" and len(listed["alerts"]) == 1


def test_pipeline_and_host_routes_are_laptop_only(app):
    a, tok, root = app
    c = a.test_client()
    assert post_alert(c, tok, env=LAN).status_code == 403                   # nobody on the Wi-Fi can inject
    post_alert(c, tok)
    assert c.patch(f"/api/s/{tok}/alerts/1", json={"sightings": 2}, environ_base=LAN).status_code == 403
    assert c.get("/host", environ_base=LAN).status_code == 403
    assert c.post("/host/end", data={"token": tok}, environ_base=LAN).status_code == 403
    assert c.post("/host/end", data={"token": "wrong"}, environ_base=LOCAL).status_code == 403
    assert c.get("/host", environ_base=LOCAL).status_code == 200
    assert c.get("/host/qr.png", environ_base=LOCAL).data[:4] == b"\x89PNG"


def test_rejects_bad_uploads(app):
    a, tok, _ = app
    c = a.test_client()
    data = {"packet": json.dumps({"event": "phone_in_hand"}), "frame1": (io.BytesIO(b"not a jpeg"), "x.jpg")}
    assert c.post(f"/api/s/{tok}/alerts", data=data, content_type="multipart/form-data",
                  environ_base=LOCAL).status_code == 400
    assert c.post(f"/api/s/{tok}/alerts", data={"packet": "{"}, content_type="multipart/form-data",
                  environ_base=LOCAL).status_code == 400
    assert c.get(f"/media/{tok}/..%2Fsession.json").status_code == 404


def test_frame_buffer_writes_three_annotated_frames():
    import cv2
    fb = FrameBuffer(seconds=8, height=480)
    for k in range(100):                                    # 12.5 s of 1280x720 frames at 8 fps
        img = np.full((720, 1280, 3), 200, np.uint8)
        cv2.putText(img, str(k), (600, 360), cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 0, 0), 5)
        fb.push(k / 8, img)
    assert fb.buf[-1][0] - fb.buf[0][0] <= 8.0
    shots = fb.snapshot(t_start=6.0, t_alert=12.0, box=(500, 200, 800, 600), label="R3S2 phone")
    assert len(shots) == 3 and sum(map(len, shots)) < 300_000
    imgs = [cv2.imdecode(np.frombuffer(s, np.uint8), cv2.IMREAD_COLOR) for s in shots]
    assert all(i.shape[:2] == (480, 853) or i.shape[:2] == (480, 854) for i in imgs)
    box_px = imgs[2][int(200 * 480 / 720) - 1:int(200 * 480 / 720) + 2, 400:500]      # top edge of the box
    assert (np.abs(box_px.astype(int) - (40, 170, 255)).sum(axis=2) < 120).any()
    assert len(FrameBuffer().snapshot(0, 1)) == 0                                       # empty buffer


def test_packet_and_client_never_raise_without_server(monkeypatch):
    p = client.packet_from_alert(Alert("R4S5", "head_turned", 41.0, 33.5, 0.52, 0.7), "context", grid=(5, 6))
    assert p["row"] == 4 and p["col"] == 5 and p["config"] == "B3" and p["rows"] == 5
    assert "low detector confidence" in p["uncertainty"]
    assert client.packet_from_alert(Alert(7, "phone_in_hand", 1.0, 0.0, 0.9, 1.0), "frame")["config"] == "B0"
    monkeypatch.setattr(client, "base_url", lambda: "http://127.0.0.1:9")    # nothing listens there
    client.push_alert("tok123", p, [jpeg()], key=1)
    client.update_alert("tok123", 1, {"sightings": 2})
    client.flush(5)                                                         # no exception reached us
    client.push_alert(None, p, [])                                          # dashboard off: a no-op


def test_hook_is_off_without_a_session_and_sends_only_opened_and_extended(monkeypatch):
    from procta.dashboard.hook import DashboardHook
    assert not DashboardHook("context").on                          # under pytest / no session: nothing happens
    sent = []
    monkeypatch.setattr(client, "session_alive", lambda tok, timeout=0.8: True)
    monkeypatch.setattr(client, "push_alert", lambda tok, p, fr, key=None: sent.append(("push", key, p, fr)))
    monkeypatch.setattr(client, "update_alert", lambda tok, key, f: sent.append(("patch", key, f)))
    h = DashboardHook("P", grid=(5, 6), token="tok123")
    for k in range(40):
        h.frame(k / 8, np.full((540, 960, 3), 180, np.uint8),
                {"R2S3": (100, 100, 200, 300), "R2S4": (300, 110, 400, 310)})
    assert h.box_of("R2S3+R2S4") == (100, 100, 400, 310)
    h.opened(Alert("R2S3+R2S4", "material_exchange", 4.5, 2.0, 0.7, 0.9), key=11)
    h.extended(11, 2, 9.0)
    assert sent[0][0] == "push" and sent[0][1] == 11 and sent[0][2]["config"] == "B3" and len(sent[0][3]) == 3
    assert sent[1] == ("patch", 11, {"sightings": 2, "last_seen": 9.0})


def test_decision_summary_per_rule_and_event(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import decision_summary as DS
    from procta.dashboard.store import Store
    st = Store(tmp_path)
    for cfg, n_ok, n_ign in (("B0", 1, 3), ("B3", 2, 0)):
        tok = st.create_session(f"exam {cfg}")
        for k in range(n_ok + n_ign):
            a = st.add_alert(tok, {"seat": "R1S1", "event": "phone_in_hand", "config": cfg}, [])
            st.decide(tok, a["id"], "ok" if k < n_ok else "ignore")
        st.add_alert(tok, {"seat": "R1S2", "event": "head_turned", "config": cfg}, [])     # not decided
        st.add_alert(tok, {"seat": "R1S3", "event": "head_turned", "config": "demo"}, [])  # demo: left out
        st.end_session(tok)
    rows, hours = DS.load(tmp_path)
    s = {(r["config"], r["event"]): r for r in DS.summarize(rows, hours)}
    assert s[("B0", "phone_in_hand")]["ok_pct"] == 25.0 and s[("B0", "phone_in_hand")]["ignore_pct"] == 75.0
    assert s[("B3", "all")]["alerts"] == 3 and s[("B3", "all")]["decided"] == 2 and s[("B3", "all")]["ok_pct"] == 100.0
    assert ("demo", "all") not in s and s[("B0", "all")]["alerts_per_hour"] > 0
    assert "| B3 | **all** |" in DS.markdown(DS.summarize(rows, hours))
