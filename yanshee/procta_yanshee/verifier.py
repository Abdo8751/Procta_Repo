"""
PROCTA's decision layer: turns per-frame measurements into alerts. This is the part the thesis evaluates.

HOW TO READ THIS FILE
  1. Verifier.update()  - the recipe, run once per camera frame. Read it first: it is ~20 lines and calls the rules
                          in order.
  2. RULE 1 ... RULE 9  - one small method per rule, named rule1_... to rule9_..., each with a plain-language
                          docstring. Every decision PROCTA makes is in one of these methods.
  3. Bookkeeping        - at the bottom (creating / closing alerts, sliding window, baseline upkeep). No decisions.
  The numbers (3 s, 70 %, 0.28 ...) are in config.py, tagged [RULE n]. The guide is DECISION_RULES.md.

THE RULES
  per frame, per student:
    RULE 1  observed time: each view has its own clock; evidence is frozen while the robot looks away (max 30 s)
    RULE 2  who counts as a student: ignore people seen < 1 s and people in ignore zones           (B2, B3)
    RULE 3  phone in this frame?  B2/B3: phone in the hand only;  B0/B1: also a phone just nearby
    RULE 4  head away in this frame?  nose moved > 0.28 shoulder widths from "straight"
            (B2/B3: "straight" is learned per student)
  over time:
    RULE 5  B0 only: every positive frame is an alert, at most one per 5 s per student and event
    RULE 6  phone alert: >= 70 % of the frames of the last 3 s show the phone                       (B1-B3)
    RULE 7  head alert: looks of >= 1 s; 3 looks within 30 s, or one look of >= 5 s                 (B1-B3)
    RULE 8  an alert ends after 2 s without evidence                                                 (B1-B3)
    RULE 9  the same behaviour again within 30 s extends the previous alert                          (B3)

CONFIGURATIONS (config.CONFIG_FLAGS) - all get the same measurements; they only switch rules on or off:
  B0 frame level (RULE 5)  |  B1 + temporal (RULES 6-8)  |  B2 + context (RULES 2, 3, 4-baseline)  |
  B3 + consolidation (RULE 9) = PROCTA
"""
from collections import deque, defaultdict
from dataclasses import dataclass, field

import numpy as np

from .config import CONFIG_FLAGS

E1, E3 = "E1_phone", "E3_head"
MAX_DT = 0.5  # [RULE 1] a frame gap longer than this (head moving, dropped frames) counts as at most 0.5 s
# [RULE 4] B2/B3 head-baseline upkeep (not thresholds: config.py stays frozen)
BASELINE_WINDOW_S = 30.0  # recent head positions kept per student (observed seconds)
STUCK_S = 20.0            # if a student looks "turned" for this long ...
STUCK_FRAC = 0.9          # ... in at least this share of frames, the baseline was learned wrong: re-learn it


@dataclass
class Alert:
    alert_id: int
    key: tuple
    event: str
    config: str
    open_t: float
    last_t: float
    close_t: object = None
    reason: str = ""
    confidence: float = 0.0
    merged: int = 0
    seat: str = ""

    def row(self):
        return {
            "alert_id": self.alert_id, "view": self.key[0], "track_id": self.key[1], "seat": self.seat,
            "event": self.event, "config": self.config, "open_t": round(self.open_t, 3),
            "last_t": round(self.last_t, 3),
            "close_t": "" if self.close_t is None else round(self.close_t, 3),
            "reason": self.reason, "confidence": round(self.confidence, 2), "merged": self.merged,
        }


@dataclass
class _Track:
    """What PROCTA remembers about one student (one tracker identity)."""
    first_clock: float
    ratios: list = field(default_factory=list)     # head_ratio of the first frames (to learn "straight")
    baseline: object = None                        # this student's "straight" head_ratio (B2/B3)
    recent: deque = field(default_factory=deque)   # (clock, head_ratio, turned) of the last BASELINE_WINDOW_S
    pitches: list = field(default_factory=list)    # head_pitch of the first frames (looking-down baseline)
    pitch_base: object = None
    last_deviation: object = None                  # head_ratio - "straight" of the last frame (for traces)


@dataclass
class _Stream:
    """The evidence for one student and one event (phone or head)."""
    window: deque = field(default_factory=deque)   # (clock, 1/0) of the last window_s seconds
    last_pos_clock: object = None                  # last time this behaviour was seen
    run_start: object = None                       # head: when the current look began
    run_counted: bool = False                      # head: this look was already counted
    episodes: deque = field(default_factory=deque) # head: times of the counted looks
    head_what: str = "Head turned away"            # head: wording ("Head turned away" / "Head down")
    open_alert: object = None                      # the alert currently open for this behaviour
    last_b0_t: float = -1e9                        # B0: time of the last frame-level alert


class Verifier:
    def __init__(self, vs, ds, seat_lookup=None, exam_context=None):
        self.vs, self.ds = vs, ds
        self.config = vs.config
        self.temporal, self.context, self.consolidate = CONFIG_FLAGS[vs.config]   # which rules are switched on
        self.view_clock = defaultdict(float)
        self.view_last_t = {}
        self.tracks = {}
        self.streams = defaultdict(_Stream)
        self.recent_closed = {}     # (key, event) -> Alert closed recently (RULE 9)
        self.alerts = []
        self.next_id = 1
        self.seat_lookup = seat_lookup  # callable(view, box) -> seat label, optional
        self.exam_context = exam_context  # context.ExamContext, optional (used by B2/B3 only)
        self.frame_wh = None            # (w, h) of the camera frames; needed for ignore zones
        self.context_skips = defaultdict(int)  # what the exam context suppressed (for the thesis)
        self.recalibrations = 0                # head baselines re-learned because they were stuck
        self.frozen_expired = 0                # views whose frozen evidence was discarded (unobserved > max gap)
        self.decisions = None   # set to [] to record every per-frame decision (key, event, t, clock, yes/no, value)

    # ##################################################################################################################
    #   THE RECIPE - called once per camera frame
    # ##################################################################################################################
    def update(self, t, view, observations):
        """t = capture time (s), view = which camera view this frame shows, observations = one per person.
        Returns the alert actions of this frame: [("open" | "extend" | "close", Alert), ...]."""
        actions = []
        clock, expired = self.rule1_observed_time(t, view)
        actions += expired

        for ob in observations:                                   # every person in the frame
            student = self._track_of(ob, clock)
            if not self.rule2_is_student(ob, student, view, clock):
                continue

            phone = self.rule3_phone_in_this_frame(ob)
            self._record(ob, E1, t, clock, phone, None)
            actions += self._decide_over_time(ob, E1, phone, t, clock)

            head_away = self.rule4_head_away_in_this_frame(ob, student, view, clock)
            if head_away is not None:                             # None = no head measurement / still calibrating
                self._record(ob, E3, t, clock, head_away, student.last_deviation)
                actions += self._decide_over_time(ob, E3, head_away, t, clock)

        actions += self.rule8_end_alerts(view, t, clock)
        return actions

    def _decide_over_time(self, ob, ev, positive, t, clock):
        """One frame's yes/no for one student and event -> maybe an alert (RULES 5, 6, 7, 9)."""
        st = self.streams[(ob.key, ev)]
        if not self.temporal:
            return self.rule5_frame_level(ob, ev, positive, t, st)                   # B0

        st.window.append((clock, 1 if positive else 0))                            # B1-B3: remember this frame
        if positive:
            st.last_pos_clock = clock
        if ev == E1:
            fire, reason, conf = self.rule6_phone_confirmed(st, clock)
        else:
            fire, reason, conf = self.rule7_head_confirmed(st, clock, positive)
        return self._raise_alert(ob, ev, st, t, fire, reason, conf)               # (uses RULE 9 in B3)

    # ##################################################################################################################
    #   RULES 1-4: PER FRAME - what is happening right now?
    # ##################################################################################################################
    def rule1_observed_time(self, t, view):
        """RULE 1 - OBSERVED TIME + FROZEN EVIDENCE (all configs).
        Each camera view has its own clock that only runs while the robot looks at that view. A gap between two
        frames counts as at most 0.5 s (MAX_DT), so while the robot looks elsewhere the evidence for the students
        it cannot see is frozen: not reset and not counted as "honest". Limit: a view unseen for more than
        max_frozen_gap_s (30 s) has its alerts closed and its evidence thrown away.
        Returns (this view's clock, alert actions caused by expiry)."""
        expired = []
        last = self.view_last_t.get(view)
        if last is not None and t - last > self.vs.max_frozen_gap_s:      # unseen > 30 s: evidence too old
            expired = self._expire_view(view, last)
            last = None
        dt = 0.0 if last is None else min(max(t - last, 0.0), MAX_DT)    # a gap counts as at most 0.5 s
        self.view_last_t[view] = t
        self.view_clock[view] += dt
        return self.view_clock[view], expired

    def rule2_is_student(self, ob, student, view, clock):
        """RULE 2 - WHO COUNTS AS A STUDENT (B2, B3 only; B0/B1 count everybody).
        a) someone seen for less than min_track_age_s (1 s) is ignored: a passer-by, the invigilator walking by;
        b) with an exam_context.json: someone inside an ignore zone (invigilator desk, door) is ignored."""
        if not self.context:
            return True
        if clock - student.first_clock < self.vs.min_track_age_s:
            return False
        if self.exam_context is not None and self.frame_wh:
            why = self.exam_context.ignored(view, ob.box, *self.frame_wh)
            if why:
                self.context_skips["ignored person (%s)" % why] += 1
                return False
        return True

    def rule3_phone_in_this_frame(self, ob):
        """RULE 3 - IS THE PHONE BEING USED IN THIS FRAME? (E1)
        B2, B3: only if the phone is NEAR A WRIST (in the hand). A phone lying on the desk is not phone use.
        B0, B1: also if a phone is anywhere in the person's box.
        ("near a wrist" is measured in detector.py, INPUT A: wrist within 1.5 x the phone box diagonal.)"""
        if self.context:
            return bool(ob.phone_near)
        return bool(ob.phone_near or ob.phone_in_box)

    def rule4_head_away_in_this_frame(self, ob, student, view, clock):
        """RULE 4 - IS THE HEAD TURNED AWAY IN THIS FRAME? (E3)
        head_ratio (detector.py, INPUT B) = (nose x - shoulder middle x) / shoulder width; 0 = facing the camera.
          B0, B1: deviation = head_ratio                 ("straight" = facing the camera exactly)
          B2, B3: deviation = head_ratio - baseline      ("straight" = this student's own, learned from their first
                  15 frames and kept up to date; a student sitting at the side naturally faces the robot at an angle)
          turned away = deviation > right threshold (0.28)  or  deviation < -left threshold (0.28)
          B2, B3 with exam_context.json: a turn to an allowed side (clock, board) does not count.
          Optional "head down" (off by default): the nose drops below the student's own level.
        Returns True / False, or None when there is no head measurement or the baseline is still being learned."""
        if ob.head_ratio is None:
            return None
        down = self._looking_down(student, ob)
        straight = 0.0
        if self.context:
            if student.baseline is None:                                   # still learning this student's "straight"
                student.ratios.append(ob.head_ratio)
                if len(student.ratios) >= self.ds.head_calib_frames:
                    student.baseline = float(np.median(student.ratios))
                return None
            straight = student.baseline

        deviation = ob.head_ratio - straight
        student.last_deviation = deviation
        turned = deviation > self.ds.right_thr() or deviation < -self.ds.left_thr()     # THE head threshold test

        if self.context:
            self._maintain_baseline(student, clock, ob.head_ratio, turned)
            if turned and self.exam_context is not None and self.exam_context.look_allowed(view, deviation):
                self.context_skips["head turn to an allowed side"] += 1
                turned = False
        if turned or down:
            self.streams[(ob.key, E3)].head_what = "Head turned away" if turned else "Head down"
        return turned or down

    # ##################################################################################################################
    #   RULES 5-9: OVER TIME - is it an alert?
    # ##################################################################################################################
    def rule5_frame_level(self, ob, ev, positive, t, st):
        """RULE 5 - B0 FRAME-LEVEL BASELINE (B0 only).
        Every positive frame raises an alert at once. The only limit: at most one alert per student and event every
        b0_cooldown_s (5 s). This is how published per-frame systems behave; PROCTA is compared against it."""
        if not (positive and t - st.last_b0_t >= self.vs.b0_cooldown_s):
            return []
        st.last_b0_t = t
        what = "Phone near hand or in view" if ev == E1 else st.head_what
        a = self._new_alert(ob.key, ev, t, what + " (single frame)", 1.0, ob.box)
        a.close_t = t
        return [("open", a)]

    def rule6_phone_confirmed(self, st, clock):
        """RULE 6 - PHONE CONFIRMATION (B1, B2, B3).
        Look at the last window_s (3 s) of observed time. Fire when at least min_fraction (70 %) of those frames
        showed the phone in use AND the window is at least 80 % full (2.4 s). A one-frame flicker or a quick touch
        never becomes an alert. Returns (fire, reason, confidence)."""
        frac, span = self._window_fraction(st, clock)
        if span >= 0.8 * self.vs.window_s and frac >= self.vs.min_fraction:
            return True, "Phone near hand in %d%% of frames over %.1f s" % (round(frac * 100), span), frac
        return False, "", frac

    def rule7_head_confirmed(self, st, clock, head_away):
        """RULE 7 - HEAD-TURN CONFIRMATION (B1, B2, B3).
        A continuous turned-away run of >= head_episode_min_s (1 s) counts as ONE LOOK; anything shorter is a glance
        and is ignored. Fire when EITHER one look lasts >= head_long_s (5 s)
                               OR    head_count (3) looks happen within head_count_window_s (30 s).
        Returns (fire, reason, confidence)."""
        vs = self.vs
        frac, _ = self._window_fraction(st, clock)
        if not head_away:
            st.run_start = None                                            # the look (if any) is over
            return False, "", frac
        if st.run_start is None:
            st.run_start, st.run_counted = clock, False                    # a new look begins
        look = clock - st.run_start
        if look >= vs.head_episode_min_s and not st.run_counted:          # lasted 1 s: count it as a look
            st.run_counted = True
            st.episodes.append(clock)
        while st.episodes and st.episodes[0] < clock - vs.head_count_window_s:
            st.episodes.popleft()                                          # forget looks older than 30 s
        if look >= vs.head_long_s:
            return True, "%s for %.1f s" % (st.head_what, look), max(frac, 0.7)
        if len(st.episodes) >= vs.head_count:
            return True, "%s %d times within %d s" % (st.head_what, len(st.episodes),
                                                      vs.head_count_window_s), max(frac, 0.7)
        return False, "", frac

    def rule8_end_alerts(self, view, t, clock):
        """RULE 8 - WHEN DOES AN ALERT END? (B1, B2, B3)
        An open alert closes after close_after_s (2 s) of observed time without a single positive frame, so one
        missed detection in the middle of a phone use does not split it into two alerts."""
        if not self.temporal:
            return []
        out = []
        for (key, ev), st in self.streams.items():
            if key[0] != view or st.open_alert is None:
                continue
            last_seen = st.last_pos_clock if st.last_pos_clock is not None else clock
            if clock - last_seen >= self.vs.close_after_s:
                out.append(self._close(key, ev, st, t))
        return out

    def rule9_recent_alert_to_extend(self, ob, ev, t):
        """RULE 9 - CONSOLIDATION: ONE ALERT PER BEHAVIOUR (B3 only).
        If the same student had an alert for the same event that closed less than consolidate_s (30 s) ago, that
        alert is re-opened and extended ("repeat 2", "repeat 3") instead of creating a new one.
        Returns that alert, or None (B1, B2, or nothing recent: a new alert opens)."""
        if not self.consolidate:
            return None
        prev = self.recent_closed.get((ob.key, ev))
        if prev is not None and t - prev.close_t <= self.vs.consolidate_s:
            return prev
        return None

    # ##################################################################################################################
    #   BOOKKEEPING - no decisions below this line
    # ##################################################################################################################
    def _raise_alert(self, ob, ev, st, t, fire, reason, conf):
        """Apply a RULE 6/7 decision: keep an open alert going, extend a recent one (RULE 9) or open a new one."""
        if st.open_alert is not None:                                      # already alerting: just keep it going
            st.open_alert.last_t = t
            if fire:
                st.open_alert.confidence = max(st.open_alert.confidence, conf)
            return []
        if not fire:
            return []
        prev = self.rule9_recent_alert_to_extend(ob, ev, t)
        if prev is not None:
            prev.close_t, prev.last_t = None, t
            prev.merged += 1
            prev.reason = reason + " (repeat %d)" % (prev.merged + 1)
            st.open_alert = prev
            out = [("extend", prev)]
        else:
            st.open_alert = self._new_alert(ob.key, ev, t, reason, conf, ob.box)
            out = [("open", st.open_alert)]
        if ev == E3:
            st.episodes.clear()  # these looks have been used for an alert; start counting fresh
        return out

    def _record(self, ob, ev, t, clock, positive, value):
        """Optional log of the per-frame decisions (tools/sweep.py trace figures). Changes nothing."""
        if self.decisions is not None:
            self.decisions.append((ob.key, ev, t, clock, bool(positive), value))

    def _track_of(self, ob, clock):
        tr = self.tracks.get(ob.key)
        if tr is None:
            tr = self.tracks[ob.key] = _Track(first_clock=clock)
        return tr

    def _new_alert(self, key, ev, t, reason, conf, box):
        seat = self.seat_lookup(key[0], box) if self.seat_lookup else ""
        a = Alert(self.next_id, key, ev, self.config, t, t, reason=reason, confidence=conf, seat=seat)
        self.next_id += 1
        self.alerts.append(a)
        return a

    def _close(self, key, ev, st, t):
        a = st.open_alert
        a.close_t = t
        st.open_alert = None
        self.recent_closed[(key, ev)] = a
        return ("close", a)

    def _window_fraction(self, st, clock):
        """Share of positive frames in the last window_s seconds, and how many seconds the window covers."""
        while st.window and st.window[0][0] < clock - self.vs.window_s:
            st.window.popleft()
        if not st.window:
            return 0.0, 0.0
        span = clock - st.window[0][0]
        frac = sum(v for _, v in st.window) / len(st.window)
        return frac, span

    def _maintain_baseline(self, tr, clock, ratio, turned):
        """RULE 4 upkeep (B2/B3): keep each student's 'looking straight' right.
        Normally it follows the median of the recent frames in which the student was NOT turned (slow posture
        drift; real looks away never pull it). If the student looked 'turned' in >= STUCK_FRAC of the frames
        for STUCK_S, the first calibration was wrong (e.g. they were still sitting down): re-learn it from all
        recent frames. Without this, one wrong calibration makes a head alert stay open forever."""
        tr.recent.append((clock, ratio, turned))
        while tr.recent and tr.recent[0][0] < clock - BASELINE_WINDOW_S:
            tr.recent.popleft()
        calm = [r for _, r, tu in tr.recent if not tu]
        recent_turned = [tu for c, _, tu in tr.recent if c >= clock - STUCK_S]
        if clock - tr.recent[0][0] >= STUCK_S and sum(recent_turned) >= STUCK_FRAC * len(recent_turned):
            tr.baseline = float(np.median([r for c, r, _ in tr.recent if c >= clock - STUCK_S]))
            tr.recent.clear()
            self.recalibrations += 1
        elif calm:
            tr.baseline = float(np.median(calm))

    def _looking_down(self, tr, ob):
        """RULE 4, optional 'head down' (off when head_down_ratio is 0): the nose height above the shoulders drops by
        more than the threshold below this student's own level (median of their first frames)."""
        thr = self.ds.head_down_ratio
        pitch = getattr(ob, "head_pitch", None)
        if not thr or thr <= 0 or pitch is None:
            return False
        if tr.pitch_base is None:
            tr.pitches.append(pitch)
            if len(tr.pitches) >= self.ds.head_calib_frames:
                tr.pitch_base = float(np.median(tr.pitches))
            return False
        return tr.pitch_base - pitch > thr

    def _expire_view(self, view, t_last_seen):
        """RULE 1 limit: the view was not observed for longer than max_frozen_gap_s: close its open alerts at the
        moment it was last seen and discard its evidence (windows, head looks), so nothing resumes from stale
        evidence. Per-student head baselines are calibration, not evidence, and are kept."""
        out = []
        for (key, ev) in [k for k in self.streams if k[0][0] == view]:
            st = self.streams.pop((key, ev))
            if st.open_alert is not None:
                out.append(self._close(key, ev, st, t_last_seen))
        self.frozen_expired += 1
        return out

    def suspicious(self, view):
        """For adaptive scanning: is anything building up or open in this view?"""
        for (key, ev), st in self.streams.items():
            if key[0] != view:
                continue
            if st.open_alert is not None:
                return True
            if st.window and sum(v for _, v in st.window) / len(st.window) >= 0.3:
                return True
        return False

    def finish(self, t):
        """End of session: close everything still open."""
        out = []
        for (key, ev), st in self.streams.items():
            if st.open_alert is not None:
                out.append(self._close(key, ev, st, t))
        return out
