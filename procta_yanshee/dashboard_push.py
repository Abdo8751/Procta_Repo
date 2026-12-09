"""
Optional: send each new alert to the phone dashboard.

POSTs multipart to  <url>  with:
  packet   JSON string: alert_id, event, seat, view, track_id, reason, confidence, open_t, config
  keyframe JPEG of the moment the alert opened
Point --dashboard at your dashboard's alert endpoint, e.g.
  http://localhost:8000/api/s/<token>/alerts
If your dashboard expects different field names, change them in push() below (one place).
Sending happens in a background thread; a dashboard that is down never slows the robot loop.
"""
import json
import threading


class DashboardPusher:
    def __init__(self, url):
        self.url = url
        self.errors = 0

    def push(self, alert, keyframe_path):
        packet = {
            "alert_id": alert.alert_id, "event": alert.event, "seat": alert.seat,
            "view": alert.key[0], "track_id": alert.key[1], "reason": alert.reason,
            "confidence": round(alert.confidence, 2), "open_t": alert.open_t, "config": alert.config,
        }

        def work():
            import requests
            try:
                with open(keyframe_path, "rb") as f:
                    requests.post(self.url, data={"packet": json.dumps(packet)},
                                  files={"keyframe": ("keyframe.jpg", f, "image/jpeg")}, timeout=3)
            except Exception:
                self.errors += 1

        threading.Thread(target=work, daemon=True).start()
