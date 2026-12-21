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
  head_pitch      nose height above the shoulder line / shoulder width (drops when the head goes down)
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
    person_conf: object = None  # pose model's person-box confidence (logged; not used by the rules)
    head_pitch: object = None   # nose height above the shoulder line / shoulder width (lower = head down)


def _diag(b):
    return float(np.hypot(b[2] - b[0], b[3] - b[1]))


def _center(b):
    return np.array([(b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0])


def features_from(view_idx, track_ids, boxes, kxy, kconf, phone_boxes, proximity_factor, person_confs=None):
    """Pure function (no YOLO) so it can be unit-tested."""
    obs = []
    for i, tid in enumerate(track_ids):
        box, xy = boxes[i], kxy[i]
        cf = kconf[i] if kconf is not None else np.ones(len(xy))
        wrists = [xy[j] for j in (L_WR, R_WR) if cf[j] >= KP_MIN_CONF]

        w, h = box[2] - box[0], box[3] - box[1]
        big = np.array([box[0] - 0.2 * w, box[1] - 0.2 * h, box[2] + 0.2 * w, box[3] + 0.2 * h])
        # ======================================================================================================
        # INPUT A - PHONE MEASUREMENTS (facts only; the decision is RULE 3 in verifier.py)
        #   phone_in_box : the phone's centre is inside this person's box (enlarged by 20%)
        #   phone_near   : a wrist is closer to the phone's centre than 1.5 x the phone box diagonal
        # ======================================================================================================
        phone_near = phone_in_box = False
        for pb in phone_boxes:
            pc = _center(pb)
            if big[0] <= pc[0] <= big[2] and big[1] <= pc[1] <= big[3]:
                phone_in_box = True
            thr = _diag(pb) * proximity_factor
            if any(np.linalg.norm(wr - pc) < thr for wr in wrists):
                phone_near = True

        # ======================================================================================================
        # INPUT B - HEAD MEASUREMENTS (facts only; the decision is RULE 4 in verifier.py)
        #   needs nose + both shoulders visible (confidence >= 0.3) and shoulders >= 10 px apart
        #   head_ratio = (nose x - shoulder middle x) / shoulder width   -> left/right (0 = straight)
        #   head_pitch = (shoulder middle y - nose y) / shoulder width   -> drops when the head goes down
        # ======================================================================================================
        head_ratio = head_pitch = None
        if cf[NOSE] >= KP_MIN_CONF and cf[L_SH] >= KP_MIN_CONF and cf[R_SH] >= KP_MIN_CONF:
            width = abs(xy[L_SH][0] - xy[R_SH][0])
            if width >= 10:
                mid = (xy[L_SH][0] + xy[R_SH][0]) / 2.0
                head_ratio = float((xy[NOSE][0] - mid) / width)
                mid_y = (xy[L_SH][1] + xy[R_SH][1]) / 2.0
                head_pitch = float((mid_y - xy[NOSE][1]) / width)   # image y grows downward

        pc = float(person_confs[i]) if person_confs is not None else None
        obs.append(Observation((view_idx, int(tid)), box, phone_near, phone_in_box, head_ratio, xy, pc, head_pitch))
    return obs


class Detector:
    def __init__(self, det_settings, n_views, person_crops=False):
        """person_crops=True: the PHONE model ALSO runs on a 2x zoom crop around every detected person,
        and phones found either way are kept. On a robot recording the crops found 2.4x more phones,
        but the whole frame caught some the crops missed, so both are used (never fewer detections
        than without crops). The pose model always sees the whole frame."""
        from ultralytics import YOLO  # heavy import only when the real detector is used

        self.s = det_settings
        self.person_crops = person_crops
        self.phone_model = YOLO(det_settings.det_model)
        # one pose model (= one tracker state) per view
        self.pose_models = [YOLO(det_settings.pose_model) for _ in range(max(1, n_views))]

    def _phones(self, images, offsets):
        """Run the phone model on one or more images; return boxes in full-frame coordinates."""
        s = self.s
        out = []
        if not images:
            return np.zeros((0, 4))
        src = images[0] if len(images) == 1 else images  # one image: same call as before
        for res, (x0, y0) in zip(self.phone_model.predict(src, classes=[PHONE], conf=s.phone_conf,
                                                          imgsz=s.imgsz, verbose=False), offsets):
            if res.boxes is not None and len(res.boxes):
                out.append(res.boxes.xyxy.cpu().numpy() + np.array([x0, y0, x0, y0], dtype=float))
        return np.vstack(out) if out else np.zeros((0, 4))

    def __call__(self, frame, view_idx, phone_crop=None):
        """phone_crop = (x0, y0, x1, y1): run the PHONE model only on that region (used by replay.py
        for sessions recorded with a single zoom crop). Boxes come back in full-frame coordinates."""
        s = self.s
        h, w = frame.shape[:2]
        if phone_crop is not None:
            x0, y0, x1, y1 = [int(v) for v in phone_crop]
            phone_boxes = self._phones([frame[y0:y1, x0:x1]], [(x0, y0)])
        else:
            phone_boxes = self._phones([frame], [(0, 0)])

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
        if self.person_crops and phone_crop is None:  # also zoom in on every person for the phone model
            from .focus import crop_around
            crops = [crop_around(b, w, h, 2.0) for b in boxes]
            more = self._phones([frame[y0:y1, x0:x1] for x0, y0, x1, y1 in crops],
                                [(x0, y0) for x0, y0, _, _ in crops])
            phone_boxes = np.vstack([phone_boxes, more]) if len(more) else phone_boxes
        pconf = pose.boxes.conf.cpu().numpy() if getattr(pose.boxes, "conf", None) is not None else None
        return features_from(view_idx, ids, boxes, kxy, kconf, phone_boxes, s.phone_proximity_factor,
                             pconf), phone_boxes
