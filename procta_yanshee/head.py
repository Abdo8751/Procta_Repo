"""
Head-scan controller for the stationary robot (it never walks, it only turns its head).

Modes
  static    - look at one angle the whole session (baseline for RQ3: full view of fewer seats)
  sweep     - cycle through the view angles, dwell_s seconds each
  adaptive  - like sweep, but stay on a view (up to adaptive_max_dwell_s) while the verifier
              reports something suspicious there that is not yet confirmed or still open
  focus     - like sweep, but when launch.py sees a phone in hand it calls focus_on(): the head
              turns to centre that student (an extra view index, focus_idx, with its own tracker),
              stays at least FOCUS_MIN_S and while it is suspicious (at most focus_max_s), then
              returns to the view it came from and continues the sweep

The servo call blocks for ~0.3 s over Wi-Fi, so it runs in a worker thread; the main loop
never stalls. While the head is moving (plus a short settle time), `moving` is True and the
pipeline skips those frames (they are blurred and belong to no view).
"""
import threading
import time

FOCUS_MIN_S = 6.0  # time to confirm in the focus view (3 s window + 1 s track age + margin)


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
        # focus mode: one extra view index for "looking at a specific student"
        self.focus_idx = len(self.views)
        self.n_trackers = len(self.views) + (1 if self.sc.mode == "focus" else 0)
        self.focus_until = 0.0
        self.return_idx = 0

    @property
    def in_focus(self):
        return self.view_idx == self.focus_idx

    def focus_on(self, target_angle, now, max_s):
        """Turn to target_angle and treat it as the focus view. Returns the angle, or None if busy."""
        if self.sc.mode != "focus" or self.in_focus:
            return None
        target = self.link.clamp_neck(target_angle)
        if not self._command(target):
            return None
        travel = abs(target - self.angle)
        self.return_idx = self.view_idx
        self.view_idx, self.angle = self.focus_idx, target
        self.moving_until = now + (self.rs.neck_runtime_ms / 1000.0 if travel > 0 else 0) + self.rs.settle_s
        self.view_since = self.moving_until
        self.focus_until = self.moving_until + max_s
        self.log.append((now, self.focus_idx, target, "focus"))
        return target

    # ---- servo command in background ----
    def _command(self, angle):
        def work():
            try:
                self.link.set_neck(angle)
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
        if self.in_focus:
            if not self.moving:
                stayed = now - self.view_since
                if now >= self.focus_until or (stayed >= FOCUS_MIN_S and not suspicious_in_view):
                    self.goto_view(self.return_idx, now, "focus-end")
            return self.view_idx, self.angle, self.moving
        if len(self.views) > 1 and not self.moving:
            dwell = now - self.view_since
            limit = self.sc.dwell_s
            if self.sc.mode == "adaptive" and suspicious_in_view:
                limit = self.sc.adaptive_max_dwell_s
            if dwell >= limit:
                self.goto_view(self.view_idx + 1, now, "adaptive-next" if self.sc.mode == "adaptive" else "sweep")
        return self.view_idx, self.angle, self.moving

    def center(self):
        try:
            self.link.set_neck(self.rs.neck_center)
        except Exception as e:
            self.errors.append(str(e))
