"""
Connection to the Yanshee robot through UBTECH's YanAPI (REST on port 9090).

YanAPI.py is NOT included here. Copy it from the robot once:
    scp pi@<robot-ip>:/usr/lib/python3.5/YanAPI.py procta_yanshee/vendor/
(or ask the lab for it). This module then:
  * imports it from procta_yanshee/vendor/ (or anywhere on your Python path),
  * stubs optional robot-only dependencies (lib_ukit, nest_asyncio, ...) if they are missing,
    because PROCTA only uses the REST calls (camera stream, neck servo, battery, speech),
  * fixes a known bug in some YanAPI copies where the base URL contains ":9090/ v1/".
"""
import importlib
import sys
import types
from pathlib import Path

VENDOR_DIR = Path(__file__).resolve().parent / "vendor"


class YansheeError(RuntimeError):
    pass


def _import_yanapi():
    if str(VENDOR_DIR) not in sys.path:
        sys.path.insert(0, str(VENDOR_DIR))
    stubbed = []
    for _ in range(8):  # stub up to 8 missing optional modules, then give up
        try:
            return importlib.import_module("YanAPI"), stubbed
        except ModuleNotFoundError as e:
            missing = e.name
            if missing is None or missing == "YanAPI":
                # no UBTECH file: use the built-in client for the same REST server (no SSH needed)
                from . import yanapi_rest
                return yanapi_rest, stubbed
            if missing in ("requests",):
                raise YansheeError("Missing package 'requests': run  pip install requests") from e
            # create an empty placeholder module so YanAPI can load; its REST functions don't need it
            sys.modules[missing] = types.ModuleType(missing)
            stubbed.append(missing)
            sys.modules.pop("YanAPI", None)
    raise YansheeError("Could not import YanAPI (too many missing dependencies): %s" % stubbed)


def _fix_base_url(api):
    """Some YanAPI copies build 'http://ip:9090/ v1/' (stray space). Repair any such string."""
    fixed = []
    for name in dir(api):
        val = getattr(api, name, None)
        if isinstance(val, str) and "/ v1" in val:
            setattr(api, name, val.replace("/ v1", "/v1"))
            fixed.append(name)
    return fixed


def _ok(res):
    """YanAPI calls return dicts with code == 0 on success."""
    return isinstance(res, dict) and res.get("code", -1) == 0


class YansheeLink:
    def __init__(self, robot_settings):
        self.s = robot_settings
        self.api = None
        self.notes = []

    # ---------- connection ----------
    def connect(self):
        api, stubbed = _import_yanapi()
        if api.__name__.endswith("yanapi_rest"):
            self.notes.append("YanAPI.py not in procta_yanshee/vendor/: using the built-in REST client")
        if stubbed:
            self.notes.append("stubbed optional modules: %s" % ", ".join(stubbed))
        api.yan_api_init(self.s.ip)
        fixed = _fix_base_url(api)
        if fixed:
            self.notes.append("fixed YanAPI base URL in: %s" % ", ".join(fixed))
        self.api = api
        # a cheap call to prove the robot answers
        try:
            batt = api.get_robot_battery_value()
        except Exception as e:  # network errors surface here
            raise YansheeError(
                "Robot at %s did not answer on port %d: %s\n"
                "Check: same Wi-Fi/router, correct IP, robot switched on."
                % (self.s.ip, self.s.rest_port, e)
            ) from e
        return batt

    def battery(self):
        try:
            return self.api.get_robot_battery_value()
        except Exception:
            return -1

    # ---------- camera stream ----------
    def stream_url(self):
        return "http://%s:%d/stream.mjpg" % (self.s.ip, self.s.stream_port)

    def open_stream(self):
        res = self.api.open_vision_stream(resolution=self.s.stream_resolution)
        if not _ok(res):
            # some firmware returns an error if the stream is already open; the URL may still work
            self.notes.append("open_vision_stream returned %r (continuing, stream may already be open)" % (res,))
        return self.stream_url()

    def close_stream(self):
        try:
            self.api.close_vision_stream()
        except Exception:
            pass

    # ---------- head (neck servo) ----------
    def clamp_neck(self, angle):
        return int(max(self.s.neck_min, min(self.s.neck_max, round(angle))))

    def set_neck(self, angle, runtime_ms=None):
        angle = self.clamp_neck(angle)
        runtime = int(max(200, min(4000, runtime_ms or self.s.neck_runtime_ms)))
        res = self.api.set_servos_angles({self.s.neck_servo: angle}, runtime)
        if not _ok(res):
            raise YansheeError("set_servos_angles(%s=%d) failed: %r" % (self.s.neck_servo, angle, res))
        return angle

    def get_neck(self):
        res = self.api.get_servos_angles([self.s.neck_servo])
        if _ok(res):
            data = res.get("data", {})
            val = data.get(self.s.neck_servo)
            if isinstance(val, dict):  # some firmware nests {"angle": x}
                val = val.get("angle")
            return val
        return None

    # ---------- speech (optional reaction) ----------
    def say(self, text):
        try:
            self.api.start_voice_tts(text, False)
        except Exception as e:
            self.notes.append("tts failed: %s" % e)


class FakeLink:
    """Stand-in robot for testing at home: no network, the 'neck' only exists in memory."""

    def __init__(self, robot_settings):
        self.s = robot_settings
        self.neck = robot_settings.neck_center
        self.notes = ["FAKE robot (no Yanshee connected)"]

    def connect(self):
        return 100

    def battery(self):
        return 100

    def stream_url(self):
        return None

    def open_stream(self):
        return None

    def close_stream(self):
        pass

    def clamp_neck(self, angle):
        return int(max(self.s.neck_min, min(self.s.neck_max, round(angle))))

    def set_neck(self, angle, runtime_ms=None):
        self.neck = self.clamp_neck(angle)
        return self.neck

    def get_neck(self):
        return self.neck

    def say(self, text):
        print("[fake robot says] %s" % text)
