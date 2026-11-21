"""Alert evidence for the phone: 3 annotated frames instead of a video.

FrameBuffer keeps the last `seconds` of camera frames, scaled to `height` px. When the verification layer opens
an alert, snapshot() picks three of them - the start of the behaviour, the middle of the confirmation window and
the moment of the alert - draws the student's box with a small label (seat + event) and returns them as JPEG
bytes. All three already exist when the alert fires, so the phone gets it without waiting. The phone cycles
through them like a short clip; the last one is the poster / thumbnail.
"""

from collections import deque

import cv2

BOX = (40, 170, 255)          # BGR, warm orange: stands out on the white desks of the simulation


class FrameBuffer:
    def __init__(self, seconds=8.0, height=480, fps=8.0, quality=70):
        self.seconds, self.height, self.fps, self.quality = seconds, height, fps, quality
        self.buf = deque()                     # (t, frame scaled to `height`, scale factor)
        self._last = None

    def push(self, t, frame):
        """Call once per camera frame (any size, BGR). Keeps at most `fps` frames per second."""
        if frame is None or (self._last is not None and t - self._last < 0.9 / self.fps):
            return
        self._last = t
        h, w = frame.shape[:2]
        s = self.height / h if h > self.height else 1.0
        small = cv2.resize(frame, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s != 1.0 else frame.copy()
        self.buf.append((t, small, s))
        while self.buf and t - self.buf[0][0] > self.seconds:
            self.buf.popleft()

    def _at(self, t):
        return min(self.buf, key=lambda x: abs(x[0] - t))

    def snapshot(self, t_start, t_alert, box=None, label=""):
        """-> [jpeg bytes] (up to 3, oldest first). box: (x1, y1, x2, y2) in the ORIGINAL frame's pixels."""
        if not self.buf:
            return []
        t0 = max(t_start, self.buf[0][0])
        t1 = min(t_alert, self.buf[-1][0])
        picks, seen = [], set()
        for t in (t0, (t0 + t1) / 2, t1):
            item = self._at(t)
            if id(item) not in seen:
                seen.add(id(item))
                picks.append(item)
        return [self._annotate(img, s, box, label, i, len(picks)) for i, (_, img, s) in enumerate(picks)]

    def _annotate(self, img, s, box, label, i, n):
        out = img.copy()
        h, w = out.shape[:2]
        if box is not None:
            x1, y1, x2, y2 = (int(round(v * s)) for v in box)
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w - 1, x2), min(h - 1, y2)
            cv2.rectangle(out, (x1, y1), (x2, y2), BOX, 2)
            anchor = (x1, max(0, y1 - 24))
        else:
            anchor = (8, 8)
        if label:
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
            x, y = min(anchor[0], max(0, w - tw - 10)), anchor[1]
            cv2.rectangle(out, (x, y), (x + tw + 10, y + th + 10), BOX, -1)
            cv2.putText(out, label, (x + 5, y + th + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (20, 20, 20), 1, cv2.LINE_AA)
        step = f"{i + 1}/{n}"                                   # which of the frames this is
        cv2.putText(out, step, (w - 44, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(out, step, (w - 44, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (30, 30, 30), 1, cv2.LINE_AA)
        ok, jpg = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        return jpg.tobytes() if ok else b""
