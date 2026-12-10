"""
Frame sources.

YansheeCamera  - reads the robot's MJPEG stream (http://<ip>:8000/stream.mjpg) in a background
                 thread and always hands out the newest frame (old frames are dropped, so a slow
                 laptop never builds up lag).
LocalCamera    - a webcam index or a video file, for testing without the robot.

Both expose: start(), read() -> (frame, t_capture) or (None, None), fps(), stop().
"""
import threading
import time
from collections import deque

import cv2
import numpy as np


class _LatestFrame:
    def __init__(self):
        self.lock = threading.Lock()
        self.frame = None
        self.t = None
        self.seq = 0
        self.stamps = deque(maxlen=60)

    def put(self, frame, t):
        with self.lock:
            self.frame, self.t = frame, t
            self.seq += 1
            self.stamps.append(t)

    def get(self, last_seq):
        with self.lock:
            if self.frame is None or self.seq == last_seq:
                return None, None, last_seq
            return self.frame, self.t, self.seq

    def fps(self):
        with self.lock:
            if len(self.stamps) < 2:
                return 0.0
            span = self.stamps[-1] - self.stamps[0]
            return (len(self.stamps) - 1) / span if span > 0 else 0.0


class YansheeCamera:
    def __init__(self, url, timeout_s=5.0):
        self.url = url
        self.timeout_s = timeout_s
        self.buf = _LatestFrame()
        self._stop = threading.Event()
        self._thread = None
        self._last_seq = 0
        self.status = "not started"
        self.reconnects = 0       # stream dropped and was re-opened (logged to health.csv)
        self._streamed = False

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        t0 = time.time()
        while time.time() - t0 < self.timeout_s:
            if self.buf.seq > 0:
                return True
            time.sleep(0.05)
        return False

    def _run(self):
        import requests  # imported here so LocalCamera works without requests installed

        while not self._stop.is_set():
            try:
                self.status = "connecting"
                with requests.get(self.url, stream=True, timeout=(3, 5)) as r:
                    r.raise_for_status()
                    if self._streamed:
                        self.reconnects += 1
                    self._streamed = True
                    self.status = "streaming"
                    data = b""
                    for chunk in r.iter_content(chunk_size=16384):
                        if self._stop.is_set():
                            return
                        data += chunk
                        # cut every complete JPEG out of the multipart stream
                        while True:
                            a = data.find(b"\xff\xd8")
                            b = data.find(b"\xff\xd9", a + 2)
                            if a == -1 or b == -1:
                                break
                            jpg, data = data[a:b + 2], data[b + 2:]
                            frame = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
                            if frame is not None:
                                self.buf.put(frame, time.time())
                        if len(data) > 4_000_000:  # garbage protection
                            data = b""
            except Exception as e:
                self.status = "reconnecting (%s)" % type(e).__name__
                time.sleep(1.0)

    def read(self):
        frame, t, self._last_seq = self.buf.get(self._last_seq)
        return frame, t

    def fps(self):
        return self.buf.fps()

    def stop(self):
        self._stop.set()


class LocalCamera:
    """Webcam (int index) or video file (path). For a file, frames are timestamped by the file's fps."""

    def __init__(self, source):
        self.source = source
        self.cap = None
        self.is_file = not str(source).isdigit()
        self.file_fps = 0.0
        self.n = 0
        self.t0 = None
        self.stamps = deque(maxlen=60)
        self.reconnects = 0

    def start(self):
        src = self.source if self.is_file else int(self.source)
        self.cap = cv2.VideoCapture(src)
        if not self.cap.isOpened():
            return False
        self.file_fps = self.cap.get(cv2.CAP_PROP_FPS) or 25.0
        self.t0 = time.time()
        return True

    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            return None, None
        self.n += 1
        t = (self.t0 + self.n / self.file_fps) if self.is_file else time.time()
        self.stamps.append(time.time())
        return frame, t

    def fps(self):
        if self.is_file:
            return self.file_fps
        if len(self.stamps) < 2:
            return 0.0
        span = self.stamps[-1] - self.stamps[0]
        return (len(self.stamps) - 1) / span if span > 0 else 0.0

    def stop(self):
        if self.cap is not None:
            self.cap.release()
