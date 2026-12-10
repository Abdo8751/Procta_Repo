"""Session storage for the phone dashboard: one folder per exam session.

  dashboard_sessions/<token>/session.json   name, created, ended
  dashboard_sessions/<token>/alerts.json    every alert packet the pipeline pushed, with the reviewer's decision
  dashboard_sessions/<token>/clips/         <id>_1.jpg .. <id>_3.jpg (start of the behaviour, middle, alert moment)
  dashboard_sessions/<token>/decisions.csv  alert_id, seat, event, created, decided, decision, time_to_decision_s, config
  dashboard_sessions/active.json            the session pipelines push to (written by `python -m procta_yanshee.dashboard`)

Only the server process writes; a lock keeps request threads from interleaving. Files are replaced atomically
(write to .tmp, then rename) so a crash never leaves half a JSON file.
"""

import csv
import json
import os
import re
import secrets
import threading
from datetime import datetime
from pathlib import Path

TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")
DECISIONS = ("ok", "ignore")
CSV_COLS = ["alert_id", "seat", "event", "created", "decided", "decision", "time_to_decision_s", "config"]


def now_iso():
    return datetime.now().isoformat(timespec="milliseconds")


def _parse(ts):
    return datetime.fromisoformat(ts)


def _write_json(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, path)


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.version = 0                    # bumped on every change; the SSE stream waits on it
        self.changed = threading.Condition(self.lock)

    # ------------------------------------------------------------ sessions
    def create_session(self, name, token=None):
        token = token or secrets.token_urlsafe(8)
        with self.lock:
            d = self.root / token
            (d / "clips").mkdir(parents=True, exist_ok=True)
            _write_json(d / "session.json", {"token": token, "name": name, "created": now_iso(), "ended": None})
            _write_json(d / "alerts.json", [])
            self._write_csv(token, [])
        return token

    def session(self, token):
        """The session if the token is valid and the session is still running, else None."""
        if not isinstance(token, str) or not TOKEN_RE.match(token):
            return None
        p = self.root / token / "session.json"
        if not p.exists():
            return None
        s = json.loads(p.read_text(encoding="utf-8"))
        return None if s.get("ended") else s

    def end_session(self, token):
        with self.lock:
            s = self.session(token)
            if s is None:
                return False
            s["ended"] = now_iso()
            _write_json(self.root / token / "session.json", s)
            act = self.root / "active.json"
            if act.exists() and json.loads(act.read_text(encoding="utf-8")).get("token") == token:
                act.unlink()
            self._bump()
            return True

    def set_active(self, token, url):
        _write_json(self.root / "active.json", {"token": token, "url": url})

    # ------------------------------------------------------------ alerts
    def alerts(self, token):
        p = self.root / token / "alerts.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

    def _save(self, token, alerts):
        _write_json(self.root / token / "alerts.json", alerts)
        self._write_csv(token, alerts)
        self._bump()

    def _bump(self):
        self.version += 1
        self.changed.notify_all()

    def add_alert(self, token, packet, frames):
        """packet: dict from the pipeline; frames: list of JPEG bytes (at most 3). Returns the stored alert."""
        with self.lock:
            alerts = self.alerts(token)
            aid = (max((a["id"] for a in alerts), default=0)) + 1
            names = []
            for i, data in enumerate(frames[:3], 1):
                name = f"{aid}_{i}.jpg"                     # never the uploaded file name
                (self.root / token / "clips" / name).write_bytes(data)
                names.append(name)
            allowed = {k: packet.get(k) for k in (
                "seat", "row", "col", "rows", "cols", "event", "event_name", "icon", "reason", "confidence",
                "positive_ratio", "track_id", "t_start", "t_alert", "config", "uncertainty", "point", "sightings",
                "last_seen")}
            alert = {**allowed, "id": aid, "created": now_iso(), "frames": names, "sightings": packet.get("sightings") or 1,
                     "updated": None, "decision": None, "decided": None, "time_to_decision_s": None}
            alerts.append(alert)
            self._save(token, alerts)
            return alert

    def update_alert(self, token, aid, fields):
        """Consolidation extended the alert: more sightings, later last-seen time."""
        with self.lock:
            alerts = self.alerts(token)
            a = next((x for x in alerts if x["id"] == aid), None)
            if a is None:
                return None
            for k in ("sightings", "last_seen", "confidence", "uncertainty"):
                if fields.get(k) is not None:
                    a[k] = fields[k]
            a["updated"] = now_iso()
            self._save(token, alerts)
            return a

    def decide(self, token, aid, decision):
        """decision: 'ok', 'ignore', or None (undo). Returns the alert, or None if unknown."""
        if decision is not None and decision not in DECISIONS:
            raise ValueError("decision must be 'ok', 'ignore' or null")
        with self.lock:
            alerts = self.alerts(token)
            a = next((x for x in alerts if x["id"] == aid), None)
            if a is None:
                return None
            if decision is None:
                a["decision"] = a["decided"] = a["time_to_decision_s"] = None
            else:
                a["decision"], a["decided"] = decision, now_iso()
                a["time_to_decision_s"] = round((_parse(a["decided"]) - _parse(a["created"])).total_seconds(), 2)
            self._save(token, alerts)
            return a

    def _write_csv(self, token, alerts):
        p = self.root / token / "decisions.csv"
        tmp = p.with_suffix(".csv.tmp")
        with open(tmp, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(CSV_COLS)
            for a in alerts:
                w.writerow([a["id"], a.get("seat"), a.get("event"), a["created"], a.get("decided") or "",
                            a.get("decision") or "", "" if a.get("time_to_decision_s") is None else a["time_to_decision_s"],
                            a.get("config") or ""])
        os.replace(tmp, p)
