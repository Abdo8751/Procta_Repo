"""Event consolidation: repeated sightings of the same behaviour become ONE reviewable record.

The temporal alerter turns flickering frames into episodes. But a student can also put
the phone away and take it out again 10 s later, or the robot can see the same head turn
again after a short occlusion. Without consolidation each of those is a new alert the
invigilator has to open. Here a new confirmed episode is attached to an existing event
when it has the same event type, is seen from the same observation point, and starts
within `window_s` of the event's last sighting. The evidence of every sighting is kept.

Track ids are not used for matching: the pose tracker often gives the same student a new
id after an occlusion (4 ids for one person in the live log), so matching on id would
split one event into several. Seats ARE stable, so when identities are seat labels
(several students in view) an event only absorbs sightings from the same seat.
"""

from dataclasses import dataclass, field


@dataclass
class Event:
    id: int
    event_type: str
    point: str
    t_start: float               # start of the first sighting (video / session seconds)
    t_alert: float               # when the first sighting was confirmed
    t_last_seen: float
    confidence: float
    track_ids: set = field(default_factory=set)
    sightings: int = 1
    sighting_starts: list = field(default_factory=list)
    clips: list = field(default_factory=list)
    log_id: int = None           # row id in the alert log, if logged


class EventConsolidator:
    def __init__(self, window_s: float = 30.0):
        self.window_s = window_s
        self.events = []

    @staticmethod
    def _same_person(ev, ident):
        seats = {i for i in ev.track_ids if isinstance(i, str)}
        return not (seats or isinstance(ident, str)) or ident in seats

    def _match(self, event_type, point, t_start, ident=None):
        for ev in reversed(self.events):
            if (ev.event_type == event_type and ev.point == point and t_start - ev.t_last_seen <= self.window_s
                    and self._same_person(ev, ident)):
                return ev
        return None

    def on_alert(self, alert, point="A"):
        """alert: temporal.Alert. Returns (event, is_new)."""
        conf = 0.0 if alert.confidence != alert.confidence else float(alert.confidence)
        ev = self._match(alert.event_type, point, alert.t_start, alert.track_id)
        if ev is not None:
            ev.sightings += 1
            ev.sighting_starts.append(alert.t_start)
            ev.t_last_seen = max(ev.t_last_seen, alert.t_alert)
            ev.confidence = max(ev.confidence, conf)
            ev.track_ids.add(alert.track_id)
            return ev, False
        ev = Event(len(self.events) + 1, alert.event_type, point, alert.t_start, alert.t_alert, alert.t_alert,
                   conf, {alert.track_id}, 1, [alert.t_start])
        self.events.append(ev)
        return ev, True

    def on_episode_end(self, key, last_on, point="A"):
        """An alerted episode ended: extend the matching event's last sighting."""
        ident, event_type = key
        for ev in reversed(self.events):
            if ev.event_type == event_type and ev.point == point and self._same_person(ev, ident):
                ev.t_last_seen = max(ev.t_last_seen, last_on)
                return ev
        return None


class RepeatFlagGate:
    """Alert about a student only once they have been flagged `min_flags` times within `window_s`.

    A flag is one confirmed episode from the temporal alerter (any event type). The first flag
    of a student is held, not alerted; when the same student is flagged again within the
    window, the held flag(s) and the new one are released together as alerts. Later flags of
    a student who is still within the window are released immediately. A held flag that sees
    no repeat within the window expires (the caller logs it as an observation and deletes its
    evidence). An exchange between two seats ("B1+B3") is a flag for both students. Flags are
    counted per observation point, because identities (seats / track ids) are per viewpoint.
    """

    def __init__(self, min_flags: int = 2, window_s: float = 300.0):
        self.min_flags, self.window_s = min_flags, window_s
        self.flags = {}              # (point, person) -> [flag times]
        self.held = []               # [(alert, info, point)] waiting for a repeat

    @staticmethod
    def people(ident):
        if isinstance(ident, str):
            return [p for p in ident.split("+") if p and p != "INV"]
        return [ident]

    def expire(self, t):
        """Held flags older than the window. Returns [(alert, info)]."""
        old = [h for h in self.held if abs(t - h[0].t_alert) > self.window_s]
        self.held = [h for h in self.held if not any(h is o for o in old)]
        return [(a, i) for a, i, _ in old]

    def flag(self, alert, point="A", info=None):
        """Returns (released, expired): lists of (alert, info). Released alerts keep their own t_alert."""
        t = alert.t_alert
        expired = self.expire(t)
        keys = [(point, p) for p in self.people(alert.track_id)]
        for k in keys:
            self.flags[k] = [x for x in self.flags.get(k, []) if abs(t - x) <= self.window_s] + [t]
        hit = {k for k in keys if len(self.flags[k]) >= self.min_flags}
        if self.min_flags > 1 and not hit:
            self.held.append((alert, info, point))
            return [], expired
        rel = [h for h in self.held if any((h[2], p) in hit for p in self.people(h[0].track_id))]
        self.held = [h for h in self.held if not any(h is r for r in rel)]
        return [(a, i) for a, i, _ in rel] + [(alert, info)], expired
