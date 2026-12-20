# FAKE YanAPI for tests: imports a robot-only module and has the ': 9090/ v1/' URL bug on purpose
import time, json, os
import lib_ukit  # noqa: F401  (missing on laptops -> must be stubbed by yanshee_link)
basic_url = ""
LOG = os.environ.get("FAKE_YANAPI_LOG", "fake_yanapi_log.jsonl")
_neck = 90
def _log(**k):
    with open(LOG, "a") as f: f.write(json.dumps(k) + "\n")
def yan_api_init(ip):
    global basic_url
    basic_url = "http://" + ip + ":9090/ v1/"
def get_robot_battery_value(): return 87
def open_vision_stream(resolution="640x480"):
    _log(call="open_vision_stream", resolution=resolution, url=basic_url); return {"code": 0, "data": {}, "msg": "ok"}
def close_vision_stream(): _log(call="close_vision_stream"); return {"code": 0}
def set_servos_angles(angles, runtime=200):
    global _neck
    time.sleep(0.3); _neck = angles.get("NeckLR", _neck)
    _log(call="set_servos_angles", angles=angles, runtime=runtime, t=time.time())
    return {"code": 0, "data": {k: True for k in angles}}
def get_servos_angles(names): return {"code": 0, "data": {"NeckLR": _neck}, "msg": ""}
def start_voice_tts(tts="", interrupt=True, timestamp=0): _log(call="tts", text=tts); return {"code": 0}
