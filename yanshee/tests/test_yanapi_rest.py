"""The built-in REST client sends exactly what the robot's swagger.json describes (fake server, no robot)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from procta_yanshee import yanapi_rest

CALLS = []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _handle(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n)) if n else None
        u = urlparse(self.path)
        CALLS.append((self.command, u.path, parse_qs(u.query), body))
        data = {}
        if u.path == "/v1/devices/battery":
            data = {"charging": 1, "percent": 55, "voltage": 7741}
        elif u.path == "/v1/servos/angles" and self.command == "GET":
            data = {"NeckLR": 90}
        out = json.dumps({"code": 0, "data": data, "msg": "success"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    do_GET = do_PUT = do_POST = do_DELETE = _handle


def test_calls_match_robot_api(monkeypatch):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yanapi_rest.yan_api_init("127.0.0.1")
        monkeypatch.setattr(yanapi_rest, "basic_url", "http://127.0.0.1:%d/v1/" % srv.server_port)
        CALLS.clear()
        assert yanapi_rest.get_robot_battery_value() == 55
        assert yanapi_rest.open_vision_stream(resolution="640x480")["code"] == 0
        assert yanapi_rest.set_servos_angles({"NeckLR": 60}, 600)["code"] == 0
        assert yanapi_rest.get_servos_angles(["NeckLR"])["data"]["NeckLR"] == 90
        yanapi_rest.start_voice_tts("hello", False)
        yanapi_rest.close_vision_stream()
    finally:
        srv.shutdown()
    assert CALLS == [
        ("GET", "/v1/devices/battery", {}, None),
        ("POST", "/v1/visions/streams", {}, {"resolution": "640x480"}),
        ("PUT", "/v1/servos/angles", {}, {"angles": {"NeckLR": 60}, "runtime": 600}),
        ("GET", "/v1/servos/angles", {"names": ["NeckLR"]}, None),
        ("PUT", "/v1/voice/tts", {}, {"tts": "hello", "interrupt": False}),
        ("DELETE", "/v1/visions/streams", {}, None),
    ]


def test_link_falls_back_to_builtin_client():
    from procta_yanshee.yanshee_link import _import_yanapi
    api, _ = _import_yanapi()   # no YanAPI.py in vendor/ -> built-in client
    assert api is yanapi_rest
