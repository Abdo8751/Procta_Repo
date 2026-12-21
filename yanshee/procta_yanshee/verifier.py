"""
Turns per-frame observations into alerts. This is the part of PROCTA the thesis evaluates.

ALL DECISION RULES ARE IN THIS FILE, marked with "RULE 1" ... "RULE 9" banners (search for "RULE ").
Their numbers (thresholds) are in config.py; the plain-language guide is DECISION_RULES.md.
  RULE 1 observed time + frozen evidence     RULE 6 phone confirmation (70% of 3 s)
  RULE 2 who counts as a student (context)   RULE 7 head confirmation (1 s looks: 3 in 30 s, or one 5 s)
  RULE 3 phone-positive frame                RULE 8 alert end (2 s without evidence)
  RULE 4 head-turned frame                   RULE 9 consolidation (repeat within 30 s extends, B3)
  RULE 5 B0 frame-level baseline (5 s cooldown)

Configurations (same detections for all, see config.CONFIG_FLAGS):
  B0  frame-level : an alert for any positive frame (5 s cooldown per student+event)
  B1  + temporal  : E1 needs >= 70% positive frames over a 3 s window; E3 needs a head deviation of
                    >= 1 s repeated 3x within 30 s, or one of >= 5 s; 2 s hysteresis to close
  B2  + context   : E1 only when the phone is near a wrist (a phone merely visible is not an alert);
                    head direction measured against each student's own calibrated baseline;
                    people seen for < 1 s are ignored (passers-by, the invigilator walking through);
                    with an exam context (exam_context.json, see context.py): people in an ignore zone
                    (invigilator desk, door) are not students, and a head turn to a side where looking
                    is allowed in that view (clock, board) is not a deviation
  B3  + consolidation : one alert per student+event; a repeat within 30 s extends it

Time is counted in OBSERVED seconds per view: when the robot looks at another view, the evidence for
students in the old view is frozen, not reset and not counted as negative (this matters for RQ3) - but only for
up to max_frozen_gap_s (config.MAX_FROZEN_GAP_S, 30 s): a view unobserved for longer has its open alerts closed
(at the time it was last seen) and its evidence discarded, so nothing resumes from stale evidence.
"""
from collections import deque, defaultdict
from dataclasses import dataclass, field

import numpy as np

from .config import CONFIG_FLAGS

E1, E3 = "E1_phone", "E3_head"
MAX_DT = 0.5  # a frame gap longer than this (head moving, dropped frames) counts as at most 0.5 s
# B2/B3 head baseline maintenance (not thresholds: config.py stays frozen)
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
    first_clock: float
    ratios: list = field(default_factory=list)
    baseline: object = None
    recent: deque = field(default_factory=deque)   # (clock, head_ratio, turned) of the last BASELINE_WINDOW_S
    pitches: list = field(default_factory=list)    # head_pitch of the first frames (looking-down baseline)
    pitch_base: object = None


@dataclass
class _Stream:
    window: deque = field(default_factory=deque)   # (clock, value)
    last_pos_clock: object = None
    run_start: object = None                       # E3: clock when the current positive run began
    run_counted: bool = False
    episodes: deque = field(default_factory=deque) # E3: clocks of counted deviations
    head_what: str = "Head turned away"            # E3: wording of the current deviation (turned / down)
    open_alert: object = None
    last_b0_t: float = -1e9


class Verifier:
    def __init__(self, vs, ds, seat_lookup=None, exam_context=None):
        self.vs, self.ds = vs, ds
        self.config = vs.config
        self.temporal, self.context, self.consolidate = CONFIG_FLAGS[vs.config]
        self.view_clock = defaultdict(float)
        self.view_last_t = {}
        self.tracks = {}
        self.streams = defaultdict(_Stream)
        self.recent_closed = {}     # (key, event) -> Alert closed recently (B3)
        self.alerts = []
        self.next_id = 1
        self.seat_lookup = seat_lookup  # callable(view, box) -> seat label, optional
        self.exam_context = exam_context  # context.ExamContext, optional (used by B2/B3 only)
        self.frame_wh = None            # (w, h) of the camera frames; needed for ignore zones
        self.context_skips = defaultdict(int)  # what the exam context suppressed (for the thesis)
        self.recalibrations = 0                # head baselines re-learned because they were stuck
        self.frozen_expired = 0                # views whose frozen evidence was discarded (unobserved > max gap)

    # ---------- helpers ----------
    def _new_alert(self, key, ev, t, reason, conf, box):
        seat = self.seat_lookup(key[0], box) if self.seat_lookup else ""
        a = Alert(self.next_id, key, ev, self.config, t, t, reason=reason, confidence=conf, seat=seat)
        self.next_id += 1
        self.alerts.append(a)
        return a

    def _maintain_baseline(self, tr, clock, ratio, turned):
        """B2/B3: keep each student's 'looking straight' right.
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

    def _window_fraction(self, st, clock):
        while st.window and st.window[0][0] < clock - self.vs.window_s:
            st.window.popleft()
        if not st.window:
            return 0.0, 0.0
        span = clock - st.window[0][0]
        frac = sum(v for _, v in st.window) / len(st.window)
        return frac, span

    # ---------- main entry ----------
    def update(self, t, view, observations):
        """t = capture time (s), view = active view index. Returns list of (action, Alert)."""
        events = []
        # ======================================================================================================
        # RULE 1 - OBSERVED TIME + FROZEN EVIDENCE                                       (all configs, B0-B3)
        #   Every view has its own clock that only runs while the robot looks at that view. A gap between two
        #   frames counts as at most MAX_DT = 0.5 s, so evidence is frozen (not reset, not counted as "honest")
        #   while the robot looks elsewhere. Limit: a view unseen for more than max_frozen_gap_s = 30 s has its
        #   alerts closed and its evidence thrown away (_expire_view).
        # ======================================================================================================
        last = self.view_last_t.get(view)
        if last is not None and t - last > self.vs.max_frozen_gap_s:
            events += self._expire_view(view, last)   # evidence too old to resume: start this view afresh
            last = None
        dt = 0.0 if last is None else min(max(t - last, 0.0), MAX_DT)
        self.view_last_t[view] = t
        self.view_clock[view] += dt
        clock = self.view_clock[view]

        for ob in observations:
            tr = self.tracks.get(ob.key)
            if tr is None:
                tr = self.tracks[ob.key] = _Track(first_clock=clock)
            # ==================================================================================================
            # RULE 2 - WHO COUNTS AS A STUDENT (context)                                      (B2, B3 only)
            #   a) people seen for less than min_track_age_s = 1 s are ignored (passers-by, invigilator)
            #   b) with exam_context.json: people inside an ignore zone (invigilator desk, door) are ignored
            # ==================================================================================================
            if self.context and clock - tr.first_clock < self.vs.min_track_age_s:
                continue
            if self.context and self.exam_context is not None and self.frame_wh:
                why = self.exam_context.ignored(view, ob.box, *self.frame_wh)
                if why:
                    self.context_skips["ignored person (%s)" % why] += 1
                    continue

            # ==================================================================================================
            # RULE 3 - IS THIS FRAME "PHONE-POSITIVE"? (E1)
            #   B0, B1: yes if a phone is near a wrist OR anywhere in the person's box
            #   B2, B3: yes ONLY if the phone is near a wrist (a phone lying on the desk is not phone use)
            #   ("near a wrist" is measured in detector.py: wrist within 1.5 x the phone box diagonal)
            # ==================================================================================================
            e1 = ob.phone_near if self.context else (ob.phone_near or ob.phone_in_box)
            events += self._feed(ob, E1, bool(e1), t, clock)

            # ==================================================================================================
            # RULE 4 - IS THIS FRAME "HEAD-TURNED"? (E3)
            #   head_ratio = (nose x - shoulder middle x) / shoulder width      (0 = looking straight at camera)
            #   B0, B1: deviation = head_ratio                (straight = 0)
            #   B2, B3: deviation = head_ratio - baseline     (baseline = this student's own "straight",
            #           the median of their first 15 frames, kept up to date by _maintain_baseline)
            #   turned  = deviation > right threshold (0.28)  or  deviation < -left threshold (0.28)
            #   B2, B3 with exam_context.json: a turn to an allowed side (clock, board) is not counted
            #   optional "down" (off by default): nose height drops below the student's own level
            # ==================================================================================================
            if ob.head_ratio is not None:
                down = self._looking_down(tr, ob)
                base = 0.0
                if self.context:
                    if tr.baseline is None:
                        tr.ratios.append(ob.head_ratio)
                        if len(tr.ratios) >= self.ds.head_calib_frames:
                            tr.baseline = float(np.median(tr.ratios))
                        continue
                    base = tr.baseline
                dev = ob.head_ratio - base
                turned = dev > self.ds.right_thr() or dev < -self.ds.left_thr()
                if self.context:
                    self._maintain_baseline(tr, clock, ob.head_ratio, turned)
                if turned and self.context and self.exam_context is not None \
                        and self.exam_context.look_allowed(view, ob.head_ratio - base):
                    self.context_skips["head turn to an allowed side"] += 1
                    turned = False
                if turned or down:
                    self.streams[(ob.key, E3)].head_what = "Head turned away" if turned else "Head down"
                events += self._feed(ob, E3, turned or down, t, clock)

        # ======================================================================================================
        # RULE 8 - WHEN DOES AN ALERT END? (hysteresis)                                   (B1, B2, B3)
        #   An open alert closes after close_after_s = 2 s (observed time) without a single positive frame,
        #   so one missed detection does not end it and start a new one.
        # ======================================================================================================
        if self.temporal:
            for (key, ev), st in self.streams.items():
                if key[0] != view or st.open_alert is None:
                    continue
                ref = st.last_pos_clock if st.last_pos_clock is not None else clock
                if clock - ref >= self.vs.close_after_s:
                    events.append(self._close(key, ev, st, t))
        return events

    def _feed(self, ob, ev, val, t, clock):
        st = self.streams[(ob.key, ev)]
        vs = self.vs
        out = []

        # ======================================================================================================
        # RULE 5 - B0 FRAME-LEVEL BASELINE                                                      (B0 only)
        #   Any positive frame raises an alert at once. The only limit: at most one alert per student and event
        #   every b0_cooldown_s = 5 s. This is how published per-frame systems behave; PROCTA is compared to it.
        # ======================================================================================================
        if not self.temporal:
            if val and t - st.last_b0_t >= vs.b0_cooldown_s:
                st.last_b0_t = t
                what = "Phone near hand or in view" if ev == E1 else st.head_what
                a = self._new_alert(ob.key, ev, t, what + " (single frame)", 1.0, ob.box)
                a.close_t = t
                out.append(("open", a))
            return out

        st.window.append((clock, 1 if val else 0))
        frac, span = self._window_fraction(st, clock)
        if val:
            st.last_pos_clock = clock

        fire, reason = False, ""
        # ======================================================================================================
        # RULE 6 - PHONE CONFIRMATION (temporal window)                                   (B1, B2, B3)
        #   Look at the last window_s = 3 s (observed time). Fire when at least min_fraction = 70% of those
        #   frames were phone-positive AND the window is at least 80% full (2.4 s), so a 1-frame flicker or a
        #   brief touch never becomes an alert.
        # ======================================================================================================
        if ev == E1:
            if span >= 0.8 * vs.window_s and frac >= vs.min_fraction:
                fire = True
                reason = "Phone near hand in %d%% of frames over %.1f s" % (round(frac * 100), span)
        # ======================================================================================================
        # RULE 7 - HEAD-TURN CONFIRMATION (episodes + repetition)                         (B1, B2, B3)
        #   A continuous turned run of >= head_episode_min_s = 1 s counts as ONE look (shorter = a glance,
        #   ignored). Fire when EITHER  one look lasts >= head_long_s = 5 s
        #                          OR   head_count = 3 looks happen within head_count_window_s = 30 s.
        # ======================================================================================================
        else:
            if val:
                if st.run_start is None:
                    st.run_start, st.run_counted = clock, False
                run = clock - st.run_start
                if run >= vs.head_episode_min_s and not st.run_counted:
                    st.run_counted = True
                    st.episodes.append(clock)
                while st.episodes and st.episodes[0] < clock - vs.head_count_window_s:
                    st.episodes.popleft()
                if run >= vs.head_long_s:
                    fire, reason = True, "%s for %.1f s" % (st.head_what, run)
                elif len(st.episodes) >= vs.head_count:
                    fire, reason = True, "%s %d times within %d s" % (st.head_what, len(st.episodes),
                                                                     vs.head_count_window_s)
                frac = max(frac, 0.7 if fire else frac)
            else:
                st.run_start = None

        if st.open_alert is not None:
            st.open_alert.last_t = t
            if fire:
                st.open_alert.confidence = max(st.open_alert.confidence, frac)
        elif fire:
            # ==================================================================================================
            # RULE 9 - CONSOLIDATION: ONE ALERT PER BEHAVIOUR                                     (B3 only)
            #   If the same student had an alert for the same event that closed less than consolidate_s = 30 s
            #   ago, re-open and EXTEND that alert ("repeat 2", "repeat 3") instead of creating a new one.
            #   Otherwise (B1, B2, or a first/late repeat) a new alert opens.
            # ==================================================================================================
            prev = self.recent_closed.get((ob.key, ev)) if self.consolidate else None
            if prev is not None and t - prev.close_t <= vs.consolidate_s:
                prev.close_t, prev.last_t = None, t
                prev.merged += 1
                prev.reason = reason + " (repeat %d)" % (prev.merged + 1)
                st.open_alert = prev
                out.append(("extend", prev))
            else:
                st.open_alert = self._new_alert(ob.key, ev, t, reason, frac, ob.box)
                out.append(("open", st.open_alert))
            if ev == E3:
                st.episodes.clear()  # evidence used; start counting fresh
        return out

    def _looking_down(self, tr, ob):
        """Head lowered compared with this student's own baseline (off when head_down_ratio is 0). Works in every
        config: there is no camera-independent 'level' value for the pitch, so the baseline is always per student."""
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
        """The view was not observed for longer than max_frozen_gap_s: close its open alerts at the moment it was
        last seen and discard its evidence (windows, head runs, counted deviations), so nothing resumes from stale
        evidence. Per-student head baselines are calibration, not evidence, and are kept."""
        out = []
        for (key, ev) in [k for k in self.streams if k[0][0] == view]:
            st = self.streams.pop((key, ev))
            if st.open_alert is not None:
                out.append(self._close(key, ev, st, t_last_seen))
        self.frozen_expired += 1
        return out

    def _close(self, key, ev, st, t):
        a = st.open_alert
        a.close_t = t
        st.open_alert = None
        self.recent_closed[(key, ev)] = a
        return ("close", a)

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
        out = []
        for (key, ev), st in self.streams.items():
            if st.open_alert is not None:
                out.append(self._close(key, ev, st, t))
        return out
