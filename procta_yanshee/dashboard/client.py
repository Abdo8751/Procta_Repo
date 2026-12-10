"""Pipeline side of the phone dashboard: send an alert when the verification layer opens or extends one.

  token = active_token()                      # None -> the dashboard is off and nothing is sent
  push_alert(token, packet, frames)           # new alert (packet: packet_from_alert(...); frames: JPEG bytes)
  update_alert(token, alert_id, {...})        # consolidation extended it (more sightings, later last-seen)

Only alerts are sent, never raw detections. Calls return at once: a background thread does the HTTP request with
a short timeout, and if the server is not running the alert is dropped with one printed warning - the pipeline
never stops or slows down because of the dashboard. Uses only the standard library.
"""

import json
import os
import queue
import threading
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SESSIONS = ROOT / "dashboard_sessions"
TIMEOUT_S = 5.0

EVENTS = {   # event type -> (short name, icon key, reason shown to the invigilator)
    "E1_phone": ("Phone in hand", "phone", "Phone held in the hands (confirmed over time)"),
    "E3_head": ("Head turned", "head", "Head turned away from own desk (repeated or long)"),
    "E2_exchange": ("Exchange", "exchange", "Paper or object passed between students"),
    "phone_in_hand": ("Phone in hand", "phone", "Phone-like object in the hands"),
    "phone_on_desk": ("Phone on desk", "phone", "Phone-like object on the desk"),
    "head_turned": ("Head turned", "head", "Repeated head turn towards a neighbour"),
    "looking_down": ("Looking down", "head", "Looking below the desk for a while"),
    "material_exchange": ("Exchange", "exchange", "Paper or object passed between students"),
    "body_movement": ("Body movement", "move", "Sustained body movement"),
    "unusual_seat_movement": ("Seat movement", "move", "Unusual movement at the seat"),
}
CONFIGS = {"context": "B3", "procta": "B3", "P": "B3", "improved": "temporal", "frame": "B0", "A": "B0",
           "baseline": "B1", "B": "temporal", "C": "temporal", "S": "temporal (static camera)"}


def base_url():
    return os.environ.get("PROCTA_DASHBOARD_URL", "http://127.0.0.1:8000").rstrip("/")


def active_token():
    """The session to push to: env PROCTA_SESSION_TOKEN, else dashboard_sessions/active.json, else None (off)."""
    tok = os.environ.get("PROCTA_SESSION_TOKEN")
    if tok:
        return tok
    p = SESSIONS / "active.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("token") if p.exists() else None
    except (OSError, ValueError):
        return None


def session_alive(token, timeout=0.8):
    """True if the dashboard server answers for this session (a stale active.json after a crash -> False)."""
    try:
        with _OPENER.open(f"{base_url()}/api/s/{token}/alerts", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def seat_fields(seat):
    """'R3S2' -> row 3, seat 2 (for the seat-map strip). Other labels (track ids, 'B1+B3') -> no grid."""
    s = str(seat).split("+")[0]
    if s.startswith("R") and "S" in s:
        try:
            r, c = s[1:].split("S")
            return {"row": int(r), "col": int(c)}
        except ValueError:
            pass
    return {}


def packet_from_alert(a, config, point=None, grid=None, extra=None):
    """temporal.Alert -> the JSON packet the phone shows. grid: (rows, cols) of the hall, for the seat strip."""
    seat = str(a.track_id) if isinstance(a.track_id, str) else f"track {a.track_id}"
    name, icon, reason = EVENTS.get(a.event_type, (a.event_type.replace("_", " ").capitalize(), "other", a.event_type))
    conf = None if a.confidence != a.confidence else round(float(a.confidence), 3)
    ratio = None if a.positive_ratio != a.positive_ratio else round(float(a.positive_ratio), 3)
    note = []
    if conf is not None and conf < 0.6:
        note.append("low detector confidence")
    if ratio is not None and ratio < 0.8:
        note.append(f"seen in {ratio:.0%} of the frames")
    p = {"seat": seat, **seat_fields(seat), "event": a.event_type, "event_name": name, "icon": icon, "reason": reason,
         "confidence": conf, "positive_ratio": ratio, "track_id": str(a.track_id), "t_start": round(a.t_start, 2),
         "t_alert": round(a.t_alert, 2), "config": CONFIGS.get(config, config), "point": point,
         "uncertainty": "; ".join(note) or "none noted"}
    if grid:
        p["rows"], p["cols"] = grid
    return {**p, **(extra or {})}


class _Sender:
    """One background thread per process; alerts keep their order; the server id of each alert is remembered so
    an update can follow its push."""

    def __init__(self):
        self.q = queue.Queue()
        self.ids = {}                      # local key -> server alert id
        self.warned = False
        self.t = threading.Thread(target=self._run, daemon=True)
        self.t.start()

    def _run(self):
        while True:
            job = self.q.get()
            try:
                job()
            except Exception as e:                       # never raise into the pipeline
                if not self.warned:
                    print(f"[dashboard] not sent ({e}); is `python -m procta_yanshee.dashboard` running?")
                    self.warned = True
            finally:
                self.q.task_done()

    def flush(self, timeout=5.0):
        done = threading.Event()
        self.q.put(done.set)
        done.wait(timeout)


_sender = None


def _get_sender():
    global _sender
    if _sender is None:
        _sender = _Sender()
    return _sender


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # the laptop itself: never via a proxy


def _request(method, url, body, ctype, tries=2):
    """One retry: under a frame-level flood the server can be briefly slow; a lost alert is lost data."""
    for k in range(tries):
        req = urllib.request.Request(url, data=body, method=method, headers={"Content-Type": ctype})
        try:
            with _OPENER.open(req, timeout=TIMEOUT_S) as r:
                return json.loads(r.read().decode("utf-8") or "{}")
        except (TimeoutError, OSError) as e:
            if k == tries - 1 or getattr(e, "code", None):  # HTTP errors (404 ended session, 403) are final
                raise


def _multipart(packet, frames):
    b = uuid.uuid4().hex
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="packet"\r\nContent-Type: application/json\r\n\r\n'
             .encode() + json.dumps(packet).encode() + b"\r\n"]
    for i, data in enumerate(frames[:3], 1):
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="frame{i}"; filename="frame{i}.jpg"\r\n'
                     f"Content-Type: image/jpeg\r\n\r\n".encode() + data + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={b}"


def push_alert(token, packet, frames, key=None):
    """Queue a new alert. key: the pipeline's own id for it (e.g. the event id) so update_alert can find it."""
    if not token:
        return
    s = _get_sender()

    def job():
        body, ctype = _multipart(packet, frames)
        r = _request("POST", f"{base_url()}/api/s/{token}/alerts", body, ctype)
        if key is not None:
            s.ids[key] = r.get("id")
    s.q.put(job)


def update_alert(token, key, fields):
    """Queue an update of an alert pushed earlier with the same key (more sightings, later last-seen time)."""
    if not token:
        return
    s = _get_sender()

    def job():
        aid = s.ids.get(key)
        if aid is None:                                    # its push failed or was dropped
            return
        _request("PATCH", f"{base_url()}/api/s/{token}/alerts/{aid}", json.dumps(fields).encode(), "application/json")
    s.q.put(job)


def flush(timeout=5.0):
    """Wait until queued alerts are sent (end of a run, tests)."""
    if _sender is not None:
        _sender.flush(timeout)
