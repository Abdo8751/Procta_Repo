"""
Stream / robot health log (health.csv: t, kind, value, detail), written in small buffered batches.

  camera_reconnect  the MJPEG stream dropped and was re-opened        value = reconnects so far
  frame_gap         two camera frames more than GAP_S apart          value = gap in seconds
  head_command      every NeckLR command (from the head scanner)     value = angle, detail = view + reason
  head_error        a head command failed                            detail = error text
  battery           robot battery, every BATTERY_S                   value = percent (read in a thread)
  proc_fps          processed frames per second, every FPS_S         detail = frames skipped while the head
                                                                     moved + camera fps in that period
  skipped_moving_total   at the end: all frames skipped while the head moved
"""
import threading
import time

from .session import HEALTH_COLS, CsvLog

GAP_S = 0.5
BATTERY_S = 60.0
FPS_S = 10.0


class HealthMonitor:
    def __init__(self, path, link, cam):
        self.log = CsvLog(path, HEALTH_COLS)
        self.lock = threading.Lock()
        self.link, self.cam = link, cam
        self.last_t = None
        self.t_fps = self.t_batt = time.time()
        self.proc = self.skipped = self.skipped_total = 0
        self.reconnects = 0
        self.head_n = self.err_n = 0
        self.gaps = []

    def row(self, *vals):
        with self.lock:
            self.log.row(*vals)

    def frame(self, now, t, moving, processed, scanner):
        """Call once per camera frame (cheap: a few comparisons)."""
        if self.last_t is not None and t - self.last_t > GAP_S:
            self.gaps.append(t - self.last_t)
            self.row("%.3f" % t, "frame_gap", "%.2f" % (t - self.last_t), "")
        self.last_t = t
        if moving:
            self.skipped += 1
            self.skipped_total += 1
        if processed:
            self.proc += 1
        rc = getattr(self.cam, "reconnects", 0)
        if rc > self.reconnects:
            self.reconnects = rc
            self.row("%.3f" % now, "camera_reconnect", rc, getattr(self.cam, "status", ""))
        while self.head_n < len(scanner.log):
            r = scanner.log[self.head_n]
            self.row("%.3f" % r[0], "head_command", r[2], "view %d %s" % (r[1], r[3]))
            self.head_n += 1
        while self.err_n < len(scanner.errors):
            self.row("%.3f" % now, "head_error", "", scanner.errors[self.err_n])
            self.err_n += 1
        if now - self.t_fps >= FPS_S:
            self.row("%.3f" % now, "proc_fps", "%.2f" % (self.proc / (now - self.t_fps)),
                     "skipped_moving=%d cam_fps=%.1f" % (self.skipped, self.cam.fps()))
            self.t_fps, self.proc, self.skipped = now, 0, 0
        if now - self.t_batt >= BATTERY_S:
            self.t_batt = now
            threading.Thread(target=self._battery, daemon=True).start()

    def _battery(self):
        try:
            b = self.link.battery()
        except Exception as e:   # never break the session because of the battery
            b = "error: %s" % e
        self.row("%.3f" % time.time(), "battery", b, "")

    def start(self, battery):
        self.row("%.3f" % time.time(), "battery", battery, "start")

    def close(self, now):
        self.row("%.3f" % now, "skipped_moving_total", self.skipped_total, "")
        with self.lock:
            self.log.close()
