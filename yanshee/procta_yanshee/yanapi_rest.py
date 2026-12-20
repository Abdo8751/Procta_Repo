"""
Minimal built-in replacement for UBTECH's YanAPI.py (used when YanAPI.py is not in vendor/).

It talks to the same REST server on the robot (http://<ip>:9090/v1/, no password) and offers only
the calls PROCTA uses, with the same names and return values as YanAPI. The endpoints and request
bodies are taken from the robot's own API description (http://<ip>:9090/v1/swagger.json):

  GET    /devices/battery          -> data.percent
  POST   /visions/streams          {"resolution": "640x480"}      (MJPEG then on :8000/stream.mjpg)
  DELETE /visions/streams
  PUT    /servos/angles            {"angles": {"NeckLR": 90}, "runtime": 600}
  GET    /servos/angles?names=NeckLR
  PUT    /voice/tts                {"tts": "...", "interrupt": false}
"""
import requests

basic_url = ""
TIMEOUT = (3, 8)  # connect, read (s): a head turn of up to 4 s must not time out


def yan_api_init(ip):
    global basic_url
    basic_url = "http://%s:9090/v1/" % ip


def _call(method, path, **kw):
    r = requests.request(method, basic_url + path, timeout=TIMEOUT, **kw)
    try:
        return r.json()
    except ValueError:
        return {"code": -1, "data": {}, "msg": "HTTP %d: %s" % (r.status_code, r.text[:200])}


def get_robot_battery_info():
    return _call("GET", "devices/battery")


def get_robot_battery_value():
    """Battery in percent (int), like YanAPI.get_robot_battery_value()."""
    res = get_robot_battery_info()
    return res["data"]["percent"] if res.get("code") == 0 else -1


def open_vision_stream(resolution="640x480"):
    return _call("POST", "visions/streams", json={"resolution": resolution})


def close_vision_stream():
    return _call("DELETE", "visions/streams")


def set_servos_angles(angles, runtime=500):
    return _call("PUT", "servos/angles", json={"angles": angles, "runtime": int(runtime)})


def get_servos_angles(names):
    return _call("GET", "servos/angles", params={"names": list(names)})


def start_voice_tts(tts="", interrupt=True):
    return _call("PUT", "voice/tts", json={"tts": tts, "interrupt": bool(interrupt)})
