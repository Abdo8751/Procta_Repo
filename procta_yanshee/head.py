"""
Head-scan controller for the stationary robot (it never walks, it only turns its head).

Modes
  static    - look at one angle the whole session (baseline for RQ3: full view of fewer seats)
  sweep     - cycle through the view angles, dwell_s seconds each
  adaptive  - like sweep, but stay on a view (up to adaptive_max_dwell_s) while the verifier
              reports something suspicious there that is not yet confirmed or still open
  focus     - live tracker: patrol between the lowest and highest view angle in small steps
              (PATROL_STEP_DEG, pausing dwell_s after each step); while `tracking` is True the
              patrol stops and focus.FocusController moves the head with nudge(). Everything is
              ONE view (view 0, one tracker), so evidence is never reset by a head move.

The servo call blocks for ~0.3 s over Wi-Fi, so it runs in a worker thread; the main loop
never stalls. While the head is moving (plus a short settle time), `moving` is True and the
pipeline skips those frames (they are blurred and belong to no view).
"""
import threading
import time

PATROL_STEP_DEG = 6      # focus mode: size of one patrol step
STEP_RUNTIME_MS = 200    # focus mode: small moves are fast (YanAPI minimum)
STEP_SETTLE_S = 0.15     # focus mode: small moves blur little
TRACK_MARGIN_DEG = 15    # focus mode: following may go at most this far beyond the patrol range


class HeadScanner:
    def __init__(self, link, scan_settings, robot_settings):
        self.link = link
        self.sc = scan_settings
        self.rs = robot_settings
        if self.sc.mode == "static":
            self.views = [link.clamp_neck(self.sc.static_angle)]
        else:
            self.views = [link.clamp_neck(a) for a in self.sc.views]
        self.view_idx = 0
        self.angle = self.views[0]
        self.moving_until = 0.0
        self.view_since = time.time()
        self._lock = threading.Lock()
        self._busy = False
        self.errors = []
        self.log = []  # (t, view_idx, angle, event)
        # focus mode (live tracker)
        self.focus = self.sc.mode == "focus"
        self.n_trackers = 1 if self.focus else len(self.views)
        self.tracking = False
        if self.focus:
            self.patrol_lo, self.patrol_hi = min(self.views), max(self.views)
            self.angle = link.clamp_neck((self.patrol_lo + self.patrol_hi) / 2.0)
            self.patrol_dir = 1
            self.next_step_t = 0.0

    # ---- servo command in background ----
    def _command(self, angle, runtime_ms=None):
        def work():
            try:
                self.link.set_neck(angle, runtime_ms)
            except Exception as e:
                self.errors.append("%s: %s" % (time.strftime("%H:%M:%S"), e))
            finally:
                with self._lock:
                    self._busy = False

        with self._lock:
            if self._busy:
                return False
            self._busy = True
        threading.Thread(target=work, daemon=True).start()
        return True

    def start(self):
        now = time.time()
        self._command(self.angle)
        self.moving_until = now + self.rs.neck_runtime_ms / 1000.0 + self.rs.settle_s + 0.5
        self.view_since = self.moving_until
        if self.focus:
            self.next_step_t = self.moving_until + self.sc.dwell_s
        self.log.append((now, self.view_idx, self.angle, "start"))

    @property
    def moving(self):
        return time.time() < self.moving_until

    def goto_view(self, idx, now=None, reason="sweep"):
        now = now or time.time()
        idx = idx % len(self.views)
        target = self.views[idx]
        if not self._command(target):
            return False
        travel = abs(target - self.angle)
        runtime = self.rs.neck_runtime_ms / 1000.0
        self.view_idx, self.angle = idx, target
        self.moving_until = now + (runtime if travel > 0 else 0) + self.rs.settle_s
        self.view_since = self.moving_until
        self.log.append((now, idx, target, reason))
        return True

    def update(self, now, suspicious_in_view=False):
        """Call every loop. Returns current (view_idx, angle, moving)."""
        if self.focus:
            if not self.tracking and not self.moving and now >= self.next_step_t:
                nxt = self.angle + self.patrol_dir * PATROL_STEP_DEG
                if not self.patrol_lo <= nxt <= self.patrol_hi:
                    self.patrol_dir = -self.patrol_dir
                    nxt = self.angle + self.patrol_dir * PATROL_STEP_DEG
                self._small_move(max(self.patrol_lo, min(self.patrol_hi, nxt)), now, "patrol")
            return self.view_idx, self.angle, self.moving
        if len(self.views) > 1 and not self.moving:
            dwell = now - self.view_since
            limit = self.sc.dwell_s
            if self.sc.mode == "adaptive" and suspicious_in_view:
                limit = self.sc.adaptive_max_dwell_s
            if dwell >= limit:
                self.goto_view(self.view_idx + 1, now, "adaptive-next" if self.sc.mode == "adaptive" else "sweep")
        return self.view_idx, self.angle, self.moving

    # ---- focus mode ----
    def _small_move(self, angle, now, reason, settle_s=STEP_SETTLE_S):
        angle = self.link.clamp_neck(angle)
        if angle == self.angle or not self._command(angle, STEP_RUNTIME_MS):
            return False
        self.angle = angle
        self.moving_until = now + STEP_RUNTIME_MS / 1000.0 + settle_s
        self.next_step_t = self.moving_until + self.sc.dwell_s
        self.log.append((now, self.view_idx, angle, reason))
        return True

    def nudge(self, delta_deg, now):
        """Focus mode: turn the head by a small amount (rounded to whole degrees) to follow a student."""
        if self.moving:
            return False
        lo, hi = self.patrol_lo - TRACK_MARGIN_DEG, self.patrol_hi + TRACK_MARGIN_DEG
        # no extra settle: tracking steps are small, and skipping frames costs evidence
        return self._small_move(max(lo, min(hi, self.angle + int(round(delta_deg)))), now, "track", 0.0)

    def center(self):
        try:
            self.link.set_neck(self.rs.neck_center)
        except Exception as e:
            self.errors.append(str(e))
