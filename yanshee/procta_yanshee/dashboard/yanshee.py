"""launch.py -> phone dashboard. Only temporal + contextual alerts (B2 / B3) are shown, never B0.

  dash = YansheeDashboard(vs, t_begin)     # off unless `python -m procta_yanshee.dashboard` is running
  dash.frame(t, frame, observations)       # every processed frame (keeps ~8 s for the evidence clips)
  dash.alert(action, alert)                # verifier output: "open" -> new card, "extend" -> seen again
  dash.close()

The invigilator taps OK (valid, checking) or Ignore (false alarm) on the phone; the decisions are stored in
dashboard_sessions/<token>/decisions.csv and summarised by decision_summary.py.
"""
from . import client
from .frames import FrameBuffer

SHOWN_CONFIGS = ("B2", "B3")


def packet(a, config, behaviour_s, t0, has_seats):
    """Yanshee verifier Alert -> the JSON packet the phone shows (times in session seconds)."""
    name, icon, default_reason = client.EVENTS.get(a.event, (a.event, "other", a.event))
    notes = []
    if a.confidence < 0.8:
        notes.append("seen in %d%% of the frames" % round(100 * a.confidence))
    if not a.seat:
        notes.append("no seat map: identity is the camera tracker id" if not has_seats else "outside the seat map")
    return {
        "seat": a.seat or "view %d id %d" % a.key, "event": a.event, "event_name": name, "icon": icon,
        "reason": a.reason or default_reason, "confidence": round(float(a.confidence), 3),
        "positive_ratio": round(float(a.confidence), 3), "track_id": str(a.key[1]),
        "t_start": round(max(0.0, a.open_t - behaviour_s - t0), 1), "t_alert": round(a.open_t - t0, 1),
        "config": config, "point": "view %d" % a.key[0], "uncertainty": "; ".join(notes) or "none noted",
        "sightings": a.merged + 1,
    }


class YansheeDashboard:
    def __init__(self, vs, t0, has_seats=False, token=None, enabled=True):
        self.vs, self.t0, self.has_seats = vs, t0, has_seats
        self.on, self.status = False, ""
        if not enabled:
            self.status = "off (--no-dashboard)"
            return
        if vs.config not in SHOWN_CONFIGS:
            self.status = "off: it only shows temporal + contextual alerts (B2/B3), this run is %s" % vs.config
            return
        tok = client.active_token() if token is None else token
        if not tok:
            self.status = "off: no session running (start one: python -m procta_yanshee.dashboard)"
            return
        if not client.session_alive(tok):
            self.status = "off: dashboard session %s does not answer (is the server still running?)" % tok
            return
        self.token, self.on = tok, True
        self.frames = FrameBuffer()
        self.boxes = {}
        self.status = "sending %s alerts to session %s (%s)" % (vs.config, tok, client.base_url())

    def frame(self, t, img, observations):
        if not self.on:
            return
        self.frames.push(t, img)
        for ob in observations:
            self.boxes[ob.key] = tuple(float(v) for v in ob.box)

    def alert(self, action, a):
        if not self.on:
            return
        if action == "open":
            behaviour_s = self.vs.head_long_s if a.event == "E3_head" else self.vs.window_s
            p = packet(a, self.vs.config, behaviour_s, self.t0, self.has_seats)
            frames = self.frames.snapshot(a.open_t - behaviour_s, a.open_t, self.boxes.get(a.key),
                                          "%s %s" % (p["seat"], p["event_name"].lower()))
            client.push_alert(self.token, p, frames, key=a.alert_id)
        elif action == "extend":
            client.update_alert(self.token, a.alert_id, {"sightings": a.merged + 1,
                                                          "last_seen": round(a.last_t - self.t0, 1)})

    def close(self):
        if self.on:
            client.flush(5)
