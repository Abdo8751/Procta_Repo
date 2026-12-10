"""
Per-frame perception: YOLOv8n (phones) + YOLOv8n-pose with ByteTrack (people, keypoints, IDs).

Because the head turns between views, the same student looks different in each view and a single
tracker would mix identities. So there is ONE pose model (with its own tracker) PER VIEW: a person
is identified by (view, track_id), which is roughly a seat.

The detector only measures raw features. Rules and context live in verifier.py, so B0..B3 all
use exactly the same detections.

Per person it returns an Observation:
  phone_near      phone box within reach of a wrist (E1 phone interaction)
  phone_in_box    a phone anywhere inside the (slightly enlarged) person box
  head_ratio      horizontal nose offset from the shoulder midpoint / shoulder width
                  (0 = facing the camera; +/- = turned right/left; None = not measurable)
"""
from dataclasses import dataclass

import numpy as np

PERSON, PHONE = 0, 67
NOSE, L_SH, R_SH, L_WR, R_WR = 0, 5, 6, 9, 10
KP_MIN_CONF = 0.3


@dataclass
class Observation:
    key: tuple            # (view_idx, track_id)
    box: np.ndarray       # x1,y1,x2,y2
    phone_near: bool
    phone_in_box: bool
    head_ratio: object    # float or None
    kps: object = None    # (17,2) array for drawing, optional


def _diag(b):
    return float(np.hypot(b[2] - b[0], b[3] - b[1]))


def _center(b):
    return np.array([(b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0])


def features_from(view_idx, track_ids, boxes, kxy, kconf, phone_boxes, proximity_factor):
    """Pure function (no YOLO) so it can be unit-tested."""
    obs = []
    for i, tid in enumerate(track_ids):
        box, xy = boxes[i], kxy[i]
        cf = kconf[i] if kconf is not None else np.ones(len(xy))
        wrists = [xy[j] for j in (L_WR, R_WR) if cf[j] >= KP_MIN_CONF]

        w, h = box[2] - box[0], box[3] - box[1]
        big = np.array([box[0] - 0.2 * w, box[1] - 0.2 * h, box[2] + 0.2 * w, box[3] + 0.2 * h])
        phone_near = phone_in_box = False
        for pb in phone_boxes:
            pc = _center(pb)
            if big[0] <= pc[0] <= big[2] and big[1] <= pc[1] <= big[3]:
                phone_in_box = True
            thr = _diag(pb) * proximity_factor
            if any(np.linalg.norm(wr - pc) < thr for wr in wrists):
                phone_near = True

        head_ratio = None
        if cf[NOSE] >= KP_MIN_CONF and cf[L_SH] >= KP_MIN_CONF and cf[R_SH] >= KP_MIN_CONF:
            width = abs(xy[L_SH][0] - xy[R_SH][0])
            if width >= 10:
                mid = (xy[L_SH][0] + xy[R_SH][0]) / 2.0
                head_ratio = float((xy[NOSE][0] - mid) / width)

        obs.append(Observation((view_idx, int(tid)), box, phone_near, phone_in_box, head_ratio, xy))
    return obs


class Detector:
    def __init__(self, det_settings, n_views):
        from ultralytics import YOLO  # heavy import only when the real detector is used

        self.s = det_settings
        self.phone_model = YOLO(det_settings.det_model)
        # one pose model (= one tracker state) per view
        self.pose_models = [YOLO(det_settings.pose_model) for _ in range(max(1, n_views))]

    def __call__(self, frame, view_idx, phone_crop=None):
        """phone_crop = (x0, y0, x1, y1): run the PHONE model only on that region (digital zoom, focus
        mode); YOLO scales the crop up to imgsz, so small phones get more pixels. Boxes come back in
        full-frame coordinates. The pose model always sees the whole frame."""
        s = self.s
        x0, y0 = 0, 0
        img = frame
        if phone_crop is not None:
            x0, y0, x1, y1 = [int(v) for v in phone_crop]
            img = frame[y0:y1, x0:x1]
        det = self.phone_model.predict(img, classes=[PHONE], conf=s.phone_conf, imgsz=s.imgsz, verbose=False)[0]
        phone_boxes = det.boxes.xyxy.cpu().numpy() if det.boxes is not None and len(det.boxes) else np.zeros((0, 4))
        if len(phone_boxes):
            phone_boxes = phone_boxes + np.array([x0, y0, x0, y0], dtype=float)

        pose = self.pose_models[view_idx].track(
            frame, persist=True, classes=[PERSON], conf=s.person_conf, imgsz=s.imgsz,
            tracker="bytetrack.yaml", verbose=False
        )[0]
        if pose.boxes is None or pose.boxes.id is None or pose.keypoints is None:
            return [], phone_boxes
        ids = pose.boxes.id.cpu().numpy().astype(int)
        boxes = pose.boxes.xyxy.cpu().numpy()
        kxy = pose.keypoints.xy.cpu().numpy()
        kconf = pose.keypoints.conf.cpu().numpy() if pose.keypoints.conf is not None else None
        return features_from(view_idx, ids, boxes, kxy, kconf, phone_boxes, s.phone_proximity_factor), phone_boxes
