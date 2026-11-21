"""The few lines a pipeline needs to feed the phone dashboard (scripts/live.py, sim/pipeline.py).

  dash = DashboardHook("context")               # off (every call a no-op) unless a session is running
  dash.frame(t, img, boxes)                     # every camera frame; boxes: {identity: (x1, y1, x2, y2)}
  dash.opened(alert, key)                       # the verification layer opened an alert (new record)
  dash.extended(key, sightings, last_seen)      # consolidation extended that alert

Only alerts reach the phone, never raw detections. With no session (no `python -m procta.dashboard` running,
no PROCTA_SESSION_TOKEN) nothing is buffered or sent, so runs without the dashboard behave exactly as before.
"""

import os

from . import client
from .frames import FrameBuffer


class DashboardHook:
    def __init__(self, config, grid=None, token=None):
        """config: the rule / mode name (context, frame, P, A, ...) -> shown as B3 / B0. grid: (rows, cols)."""
        if token is None and "PYTEST_CURRENT_TEST" in os.environ:
            token = ""                                     # tests never push into a real session
        self.token = client.active_token() if token is None else token
        self.on = bool(self.token) and client.session_alive(self.token)
        self.config, self.grid = config, grid
        self.frames = FrameBuffer() if self.on else None
        self.boxes = {}                                    # identity -> last known box (original pixels)
        if self.on:
            print(f"[dashboard] sending {client.CONFIGS.get(config, config)} alerts to session {self.token} "
                  f"({client.base_url()})")

    def frame(self, t, img, boxes=None):
        if not self.on or img is None:
            return
        self.frames.push(t, img)
        if boxes:
            self.boxes.update({str(k): tuple(v) for k, v in boxes.items() if v})

    def box_of(self, ident):
        """Box of a student, or the union of both boxes for an exchange between two seats ("R2S3+R2S4")."""
        parts = [self.boxes.get(p) for p in str(ident).split("+") if p and p != "INV"]
        parts = [b for b in parts if b]
        if not parts:
            return None
        return (min(b[0] for b in parts), min(b[1] for b in parts), max(b[2] for b in parts), max(b[3] for b in parts))

    def opened(self, alert, key, box=None, point=None):
        if not self.on:
            return
        p = client.packet_from_alert(alert, self.config, point=point, grid=self.grid)
        frames = self.frames.snapshot(alert.t_start, alert.t_alert, box or self.box_of(alert.track_id),
                                      f"{p['seat']} {p['event_name'].lower()}")
        client.push_alert(self.token, p, frames, key=key)

    def extended(self, key, sightings, last_seen):
        if self.on and key is not None:
            client.update_alert(self.token, key, {"sightings": sightings, "last_seen": round(float(last_seen), 1)})

    def close(self):
        if self.on:
            client.flush(5)
