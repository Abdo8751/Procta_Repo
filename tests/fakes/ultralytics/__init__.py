# FAKE ultralytics: reads a marker pixel to decide what is "in" the frame (tests only)
import numpy as np
class _T:
    def __init__(self, a): self.a = np.asarray(a, dtype=float)
    def cpu(self): return self
    def numpy(self): return self.a
    def __len__(self): return len(self.a)
class _Boxes:
    def __init__(self, xyxy, ids=None):
        self.xyxy = _T(np.array(xyxy).reshape(-1, 4)); self.id = None if ids is None else _T(ids)
    def __len__(self): return len(self.xyxy)
class _K:
    def __init__(self, xy, conf): self.xy = _T(xy); self.conf = _T(conf)
class _R:
    def __init__(self, boxes, kps=None): self.boxes = boxes; self.keypoints = kps
class YOLO:
    def __init__(self, name): self.pose = "pose" in name
    def _state(self, frame):
        b, g, r = [int(x) for x in frame[2, 2]]
        return b > 128, g > 128   # phone-in-hand, head turned
    def predict(self, frame, **kw):
        if isinstance(frame, list):  # batch of crops: the marker pixel is only in full frames
            return [_R(_Boxes(np.zeros((0, 4)))) for _ in frame]
        phone, _ = self._state(frame)
        return [_R(_Boxes([[180, 240, 210, 280]] if phone else np.zeros((0, 4))))]
    def track(self, frame, **kw):
        _, turned = self._state(frame)
        xy = np.zeros((17, 2)); conf = np.ones(17)
        xy[5] = [160, 150]; xy[6] = [240, 150]                   # shoulders
        xy[0] = [200 + (40 if turned else 0), 110]               # nose
        xy[9] = [195, 255]; xy[10] = [230, 260]                  # wrists
        return [_R(_Boxes([[140, 80, 260, 320]], ids=[1]), _K(xy[None], conf[None]))]
