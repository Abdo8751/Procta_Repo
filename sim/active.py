"""Active re-observation (condition C): what the robot does about an uncertain candidate event.

A candidate is an open temporal episode that has not (yet) become an alert. It is UNCERTAIN when
  * its mean confidence is low (< low_conf), or
  * the seat is far from the camera (> far_m), or
  * the seat went out of sight while the episode is open (occlusion), or
  * it is still unconfirmed when the robot is about to leave the observation point.
Actions, cheapest first:
  1. one cheap look per candidate: turn the torso (head camera) to the seat and pause / extend the
     dwell (up to max_extend_s); if that does not confirm it, the next decision walks closer
  2. walk to the permitted observation point with the best view of that seat (view_score in
     navigation.py: close, in front of the student, few people in between), then watch it for up
     to reobserve_s: CONFIRMED when the temporal policy raises the alert, REJECTED when the
     behaviour is not seen for reject_after_s.
The robot never goes closer than the observation points allow (>= 1 m from every student).
Pure logic: the controller supplies candidates and executes the returned action.
"""

import math
from dataclasses import dataclass

import hall_layout as H
import navigation as N


@dataclass
class ActiveParams:
    low_conf: float = 0.55
    far_m: float = 7.0
    occluded_s: float = 0.6          # open episode not seen for this long = occluded
    max_extend_s: float = 6.0
    reobserve_s: float = 8.0
    reject_after_s: float = 3.5
    min_gain: float = 0.8            # a new point must be this much better (view_score) to walk there
    max_detour_m: float = 14.0       # ~25 s of walking; enough to reach the outer re-observation points
    min_on_time_s: float = 0.5       # ignore blips: candidates seen for less
    look_max_m: float = 6.0          # look first (torso) only at seats this close; farther: walk there
    walk_min_on_time_s: float = 1.2  # walk only for a candidate seen this long ...
    walk_min_conf: float = 0.4       # ... with at least this mean confidence (false-positive bursts are short, weak)
    max_per_loop: int = 3            # re-observation walks per patrol loop
    look_again_s: float = 1e9        # experiment: a new look at the same seat / event after this long


@dataclass
class Candidate:
    key: tuple                       # (identity, event_type)
    conf: float
    on_time: float
    needed_s: float
    last_seen: float
    alerted: bool = False

    @property
    def seat(self):
        return str(self.key[0]).split("+")[0]


# candidates checked from beside the student (side point), and the alert that confirms them
UNDER_DESK = {"hands_below_desk": "phone_in_hand", "phone_in_hand": "phone_in_hand"}


def candidates_from(episodes, t):
    """Pipeline.episodes() -> [Candidate] still waiting for confirmation."""
    out = []
    for key, on_time, needed, conf, alerted in episodes:
        if not alerted:
            out.append(Candidate(key, conf, on_time, needed, t))
    return out


def seat_distance(robot_xy, seat):
    return math.dist(robot_xy, H.student_xy(seat))


def uncertainty(c, robot_xy, t, p, leaving=False):
    """-> reason string if the candidate is uncertain, else None."""
    if c.alerted or c.seat not in H.seat_ids() or c.on_time < p.min_on_time_s:
        return None
    if t - c.last_seen > p.occluded_s:
        return "occluded"
    if c.conf < p.low_conf:
        return "low confidence"
    if seat_distance(robot_xy, c.seat) > p.far_m:
        return "far seat"
    if leaving:
        return "not confirmed before leaving"
    return None


def torso_yaw_to(robot_pose, seat):
    x, y, yaw = robot_pose
    rel = N.facing((x, y), H.student_xy(seat)) - yaw
    return (rel + math.pi) % (2 * math.pi) - math.pi


class ActiveObserver:
    def __init__(self, graph, params=None, beside=("hands_below_desk",)):
        import settings
        self.g = graph
        self.p = params or ActiveParams(**settings.load("robot")["active"])
        self.walks_this_loop = 0
        self.last_seen = {}          # key -> last time the signal was on
        self.tries = {}              # key -> cheap looks (pause / dwell extension) already spent on it
        self.try_t = {}              # key -> time of the last cheap look
        self.ignore_until = {}       # key -> time until which it is not pursued again (nothing better to do)
        self.seat_done = {}          # seat -> time until which it is left alone (just confirmed / rejected)
        self.beside = tuple(beside)  # event types checked from beside the student (experiment: phones are in laps)

    def settle(self, seat, t, outcome):
        """After an investigation: a confirmed student is left alone for 30 s (the alert is consolidated anyway),
        a rejected one for 20 s (e.g. hands in the lap without a phone)."""
        self.seat_done[seat] = t + (30.0 if outcome == "confirmed" else 20.0)

    def new_loop(self):
        self.walks_this_loop = 0

    def update_seen(self, signals, t):
        for k in signals:
            self.last_seen[k] = t

    def pick(self, cands, robot_pose, t, leaving):
        """Most uncertain candidate -> (candidate, reason) or (None, None)."""
        best = None
        for c in cands:
            if self.ignore_until.get(c.key, -1e9) > t or self.seat_done.get(c.seat, -1e9) > t:
                continue
            c.last_seen = self.last_seen.get(c.key, c.last_seen)
            r = uncertainty(c, robot_pose[:2], t, self.p, leaving)
            if r is None:
                continue
            score = (c.on_time / max(c.needed_s, 1e-6)) + (0.5 if r == "occluded" else 0)
            if best is None or score > best[0]:
                best = (score, c, r)
        return (best[1], best[2]) if best else (None, None)

    def decide(self, cands, robot_pose, t, here, extended_s, leaving):
        """-> ("none",) | ("extend", seat, torso_yaw, reason) | ("goto", seat, point, reason) | ("leave",)."""
        c, reason = self.pick(cands, robot_pose, t, leaving)
        if c is None:
            return ("leave",) if leaving else ("none",)
        seat = c.seat
        under_desk = c.key[1] in self.beside
        # one cheap look (pause or dwell extension) per candidate; if that did not confirm it, go closer.
        # Hands below the desk cannot be checked from the front: no look, walk beside the student.
        if t - self.try_t.get(c.key, -1e9) > self.p.look_again_s:      # a later episode deserves a new look
            self.tries.pop(c.key, None)
        if not under_desk and self.tries.get(c.key, 0) < 1 and extended_s < self.p.max_extend_s and \
                reason != "occluded" and seat_distance(robot_pose[:2], seat) <= self.p.look_max_m:
            self.tries[c.key] = self.tries.get(c.key, 0) + 1
            self.try_t[c.key] = t
            return ("extend", seat, torso_yaw_to(robot_pose, seat), reason)
        if c.on_time < self.p.walk_min_on_time_s or c.conf < self.p.walk_min_conf:
            return ("leave",) if leaving else ("none",)            # not convincing enough to walk for (yet)
        if self.walks_this_loop >= self.p.max_per_loop:
            self.ignore_until[c.key] = t + 30.0
            return ("leave",) if leaving else ("none",)
        if under_desk:
            point = H.side_point_for(seat)
            gain = 0.0 if math.dist(robot_pose[:2], H.SIDE_POINTS[point][:2]) < 0.3 else math.inf
        else:
            cur = N.view_score(robot_pose[:2], seat)
            point = N.best_point_for(seat)
            gain = N.view_score(H.PERMITTED_POINTS[point][:2], seat) - cur
        if point == here or gain < self.p.min_gain:
            self.ignore_until[c.key] = t + 30.0          # already at the best view: nothing more to do
            return ("leave",) if leaving else ("none",)
        start = self.g.nearest(*robot_pose[:2])
        path = self.g.shortest_path(start, point)
        if path is None or self.g.length(path) > self.p.max_detour_m:
            self.ignore_until[c.key] = t + 30.0
            return ("leave",) if leaving else ("none",)
        self.walks_this_loop += 1
        return ("goto", seat, point, reason, c.key)

    def outcome(self, key, t, t_arrived, alerted_keys):
        """While re-observing: "confirmed" | "rejected" | "watching". A cue (hands below the desk) is confirmed
        by the phone alert it leads to; it is rejected when neither the cue nor a phone is seen any more."""
        ev = UNDER_DESK.get(key[1], key[1])
        if key in alerted_keys or any(k[1] == ev and str(key[0]).split("+")[0] in str(k[0]) for k in alerted_keys):
            return "confirmed"
        seen = max(self.last_seen.get(key, -1e9), self.last_seen.get((key[0], ev), -1e9))
        if t - max(seen, t_arrived) > self.p.reject_after_s or t - t_arrived > self.p.reobserve_s:
            return "rejected"
        return "watching"
