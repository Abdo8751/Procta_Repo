"""Perception for the simulated exam hall: two interchangeable modes, one output.

Both modes turn what the camera sees into PROCTA signals - {(identity, event_type): confidence}
for the current frame - which the unchanged temporal policies in procta/temporal.py consume.
Identity is the seat id ("R4S2"), or a sorted pair ("R2S5+R2S6") for material_exchange.

  yolo        the real pipeline: camera frame -> procta Detector (YOLOv8n-pose + phone detector)
              -> each person box gets the seat whose head, projected with the known camera pose,
              lies inside it -> procta SignalExtractor. Phase 1 showed that photo-trained
              detectors do not find simulated phones, so this mode is a demonstrator.
  sim_sensor  Webots Recognition (students, heads, phones, calculators, paper sheets, the
              invigilator; occlusion = line of sight) converted to the same signals through a
              noise model (NoiseModel): bursty misses that grow with distance, a minimum size on the
              image, false-positive bursts, confidence jitter, calculator-to-phone confusion and
              unreliable head direction when the face points away from the camera.

Webots-free: the controller converts recognition objects with seen_from_webots(); everything
else is plain Python so it is unit-tested.
"""

import math
import random
from dataclasses import dataclass, field

import hall_layout as H
from geometry import axis_angle_to_matrix, project, rows

INVIGILATOR = "INV"
CLOCK_XYZ = H.CLOCK_POS


@dataclass
class Seen:
    """One object the camera recognised, in the hall frame."""
    model: str                     # student | head | phone | calculator | paper | invigilator
    pos: tuple                     # (x, y, z) world
    fwd: tuple = (1.0, 0.0, 0.0)   # object's +x axis in the world (head: face direction)
    size: tuple = (0.0, 0.0)       # metres (recognition size)
    uv: tuple = (0.0, 0.0)         # centre on the image (px)
    size_px: tuple = (0.0, 0.0)    # size on the image (px)


@dataclass
class Perception:
    signals: dict = field(default_factory=dict)      # (identity, event) -> confidence, this frame (sensor mode)
    present: set = field(default_factory=set)        # seats seen in this frame
    dets: list = field(default_factory=list)         # for the in-sim display: {seat, label, uv, size_px, conf}
    notes: list = field(default_factory=list)        # (identity, kind, text) logged, not alerted (context)
    raw: dict = field(default_factory=dict)          # every detection, no exam knowledge (frame / temporal rules)
    ctx: dict = field(default_factory=dict)          # raw minus what the exam context explains (PROCTA rule)
    cues: dict = field(default_factory=dict)         # (seat, "hands_below_desk") -> conf: robot suspicion only


def seen_from_webots(objects, cam_pos, cam_rot_flat):
    """Webots CameraRecognitionObject list -> [Seen] in the hall frame."""
    R = rows(cam_rot_flat)
    out = []
    for o in objects:
        p = list(o.getPosition())
        pos = tuple(cam_pos[i] + sum(R[i][k] * p[k] for k in range(3)) for i in range(3))
        Ro = axis_angle_to_matrix(*o.getOrientation())
        fwd_cam = (Ro[0][0], Ro[1][0], Ro[2][0])
        fwd = tuple(sum(R[i][k] * fwd_cam[k] for k in range(3)) for i in range(3))
        out.append(Seen(o.getModel(), pos, fwd, tuple(o.getSize()), tuple(o.getPositionOnImage()),
                        tuple(o.getSizeOnImage())))
    return out


def nearest_seat(xy, max_d=0.7):
    best = min(H.seat_ids(), key=lambda s: math.dist(xy, H.student_xy(s)))
    return best if math.dist(xy, H.student_xy(best)) <= max_d else None


def pair_id(a, b):
    return "+".join(sorted((a, b)))


# ---------------------------------------------------------------- sim_sensor
@dataclass
class NoiseModel:
    """Detector behaviour for sim_sensor. Defaults loosely follow the Phase-1 YOLO person measurements
    on rendered frames (~80-95 % at 2-6 m, falling towards ~35 % at 12 m); tuned on seeds 1-5 only."""
    person_miss_near: float = 0.05      # miss probability up to near_m
    person_miss_far: float = 0.65       # miss probability at far_m (linear in between)
    near_m: float = 3.0
    far_m: float = 12.0
    object_miss_near: float = 0.10      # phone / calculator / paper, extra on top of the person
    object_miss_far: float = 0.90
    object_far_m: float = 10.0
    min_object_px: float = 6.0          # smaller on the image = never detected
    miss_burst_s: float = 0.4           # misses come in bursts (2-state Markov chain), mean length; like the
                                        # PROCTA detector-noise simulation - real detectors miss in runs, not iid
    head_sigma: float = 0.07            # rad, head-yaw measurement noise at near_m (grows with distance)
    head_turn_thr: float = 0.45         # rad, |head yaw| counted as turned (~26 deg)
    face_visible_cos: float = -0.15     # face must point at most ~100 deg away from the camera
    calc_as_phone: float = 0.12         # per-frame chance a visible calculator is reported as a phone
    fp_rate_per_min: float = 0.12       # false-positive bursts per visible student and event type per minute
    fp_mean_s: float = 0.8              # mean burst length (short: the temporal policy should reject most)
    conf_jitter: float = 0.08
    exchange_reach_m: float = 0.55      # paper this far sideways from the passer's centre = between two seats
    clock_cone_rad: float = 0.35        # gaze within this angle of the clock = looking at the clock
    head_smoothing: float = 0.5         # head yaw tracked over frames: new = a * measured + (1 - a) * previous
    as_phone: dict = field(default_factory=lambda: {"pencil_case": 0.06, "eraser": 0.02, "ruler": 0.01,
                                                    "bottle": 0.01})   # desk objects reported as a phone
    object_memory_s: float = 5.0        # context: remembered desk objects (see SimSensor._object)
    object_memory_m: float = 0.12
    hand_conf: float = 0.75
    # everyday movements confuse a real detector (experiment v3; sources in docs/external_evidence.md):
    face_as_phone: float = 0.15         # hand at the face (rubbing eyes, chin on hand): per-frame phone false positive
    face_head_turn: float = 0.10        # ... and a head-direction error (head resting on a hand, Hussein clips)
    arm_up_head_turn: float = 0.20      # arm raised over the head (stretching, scratching): head keypoints disturbed
    look_down_cue: bool = False         # v4: report a head bowed well below the writing posture ("looking_down")
    look_down_thr: float = 0.70         # v4: head pitch (rad) above which the head counts as bowed (writing ~0.42)
    pen_as_exchange: float = 0.5        # v4: a pen held out between two desks read as a material exchange


def default_noise():
    """NoiseModel with the values of sim/configs/sensor.json."""
    import settings
    return NoiseModel(**settings.load("sensor"))


class SimSensor:
    FP_EVENTS = ("phone_in_hand", "head_turned")

    def __init__(self, noise=None, mode="improved", seed=0, dt=0.064):
        self.n = noise or default_noise()
        self.mode = mode                         # frame / baseline / improved / context (context adds notes)
        self.rng = random.Random(seed)
        self.dt = dt
        self.fp_until = {}                       # (seat, event) -> end time of a running FP burst
        self.missing = {}                        # detection key -> currently in a miss burst
        self.head_track = {}                     # seat -> (smoothed yaw, time last measured)
        self.known = []                          # context memory: (t, (x, y, z), model) of recognised non-phones

    @staticmethod
    def _put(d, key, conf):
        d[key] = max(d.get(key, 0), conf)

    def _sig(self, res, key, conf, explained=None):
        """A detection: always in raw; in ctx only if the exam context does not explain it (explained = note)."""
        self._put(res.raw, key, conf)
        if explained is None:
            self._put(res.ctx, key, conf)
        else:
            res.notes.append((key[0], *explained))

    def _remember(self, t, pos, model):
        self.known = [k for k in self.known if t - k[0] <= self.n.object_memory_s] + [(t, tuple(pos), model)]

    def _known_at(self, t, pos):
        """Context: the non-phone object recently recognised at this position, or None."""
        for t0, p, model in reversed(self.known):
            if t - t0 <= self.n.object_memory_s and math.dist(p, pos) <= self.n.object_memory_m:
                return model
        return None

    # -- probabilities
    def _lerp(self, d, lo, hi, d0, d1):
        return lo + (hi - lo) * min(1.0, max(0.0, (d - d0) / max(d1 - d0, 1e-6)))

    def p_person_miss(self, d):
        return self._lerp(d, self.n.person_miss_near, self.n.person_miss_far, self.n.near_m, self.n.far_m)

    def p_object_miss(self, d, size_px):
        if max(size_px) < self.n.min_object_px:
            return 1.0
        return self._lerp(d, self.n.object_miss_near, self.n.object_miss_far, self.n.near_m, self.n.object_far_m)

    def _missed(self, key, p):
        """Bursty misses: a 2-state chain per detection key whose long-run miss share is p."""
        if p >= 1.0:
            self.missing[key] = True
            return True
        r = min(1.0, self.dt / self.n.miss_burst_s)          # leave a burst
        q = min(1.0, r * p / max(1e-6, 1.0 - p))             # enter a burst
        m = self.missing.get(key, self.rng.random() < p)
        m = (self.rng.random() >= r) if m else (self.rng.random() < q)
        self.missing[key] = m
        return m

    def _conf(self, d, base=0.85):
        c = base - 0.035 * max(0.0, d - self.n.near_m) + self.rng.gauss(0, self.n.conf_jitter)
        return round(min(0.99, max(0.05, c)), 3)

    def __call__(self, seen, cam_pos, t):
        """seen: [Seen] from this frame; cam_pos: camera position (world); t: sim time (s)."""
        res = Perception()
        rng, n = self.rng, self.n
        self._t = t
        students = {}
        for s in seen:
            if s.model == "student":
                seat = nearest_seat(s.pos[:2])
                if seat is None:
                    continue
                d = math.dist(cam_pos, H.head_xyz(seat))
                if not self._missed(("person", seat), self.p_person_miss(d)):
                    students[seat] = d
                    res.present.add(seat)
                    res.dets.append({"seat": seat, "label": "student", "uv": s.uv, "size_px": s.size_px,
                                     "conf": self._conf(d, 0.8)})
        invig = [s for s in seen if s.model == "invigilator"]

        hands, heads = {}, {}
        for s in seen:
            if s.model == "head":
                heads[nearest_seat(s.pos[:2], 0.6)] = s.pos
                self._head(s, students, cam_pos, res)
            elif s.model == "hand":
                seat = nearest_seat(s.pos[:2], 0.8)
                if seat in students:
                    hands.setdefault(seat, []).append(s)
            elif (s.model in ("phone", "calculator", "paper", "pen") or s.model in self.n.as_phone) and max(s.size) > 0.02:
                if not H.lap_visible(cam_pos, s.pos):          # in the lap: only visible from beside the student
                    continue
                self._object(s, students, invig, cam_pos, res)
        # pose: wrists below the desk edge (in the lap) = a suspicion for the robot, never an alert
        for seat, hs in hands.items():
            low = [h for h in hs if h.pos[2] < H.DESK_H - 0.03]
            if low and len(low) == len(hs) and not self._missed(("hands", seat), self.p_person_miss(students[seat])):
                res.cues[(seat, "hands_below_desk")] = self._conf(students[seat], n.hand_conf)

        # everyday movements: a hand at the face or above the head confuses the detector (never the truth)
        for seat, hs in hands.items():
            hp = heads.get(seat)
            if hp is None:
                continue
            for h in hs:
                conf = self._conf(students[seat], 0.45)
                if math.dist(h.pos, hp) < 0.3 and h.pos[2] < hp[2] + 0.05:
                    if rng.random() < n.face_as_phone:
                        self._sig(res, (seat, "phone_in_hand"), round(conf * rng.uniform(0.7, 1.0), 3))
                        res.dets.append({"seat": seat, "label": "phone?", "uv": h.uv, "size_px": h.size_px,
                                         "conf": conf})
                    if rng.random() < n.face_head_turn:
                        self._sig(res, (seat, "head_turned"), round(conf * rng.uniform(0.8, 1.1), 3))
                elif h.pos[2] > hp[2] + 0.08 and rng.random() < n.arm_up_head_turn:
                    self._sig(res, (seat, "head_turned"), round(conf * rng.uniform(0.8, 1.1), 3))

        # false-positive bursts on students that are in view
        p_start = n.fp_rate_per_min / 60.0 * self.dt
        for seat in students:
            for ev in self.FP_EVENTS:
                key = (seat, ev)
                if t < self.fp_until.get(key, -1) or rng.random() < p_start:
                    if key not in self.fp_until or t >= self.fp_until[key]:
                        self.fp_until[key] = t + rng.expovariate(1.0 / n.fp_mean_s)
                    c = round(rng.uniform(0.25, 0.5), 3)
                    res.raw.setdefault(key, c)
                    res.ctx.setdefault(key, c)
        res.signals = dict(res.ctx if self.mode == "context" else res.raw)
        return res

    def _head(self, s, students, cam_pos, res):
        seat = nearest_seat(s.pos[:2], 0.6)
        if seat not in students:                     # the person itself was not detected
            return
        d = students[seat]
        to_cam = [c - p for c, p in zip(cam_pos, s.pos)]
        nc = math.sqrt(sum(c * c for c in to_cam)) or 1.0
        facing = sum(f * c for f, c in zip(s.fwd, to_cam)) / nc
        if facing < self.n.face_visible_cos:          # back of the head: no reliable direction
            return
        sigma = self.n.head_sigma * (1 + max(0.0, d - self.n.near_m) / 4) * (1.8 if facing < 0.3 else 1.0)
        yaw = math.atan2(s.fwd[1], s.fwd[0]) + self.rng.gauss(0, sigma)
        prev = self.head_track.get(seat)
        if prev is not None and self._t - prev[1] < 0.5:            # tracked: smooth over frames
            a = self.n.head_smoothing
            yaw = a * yaw + (1 - a) * prev[0]
        self.head_track[seat] = (yaw, self._t)
        if self.n.look_down_cue and abs(yaw) < 0.6:          # v4: head bowed over the lap / a slip on the desk
            pitch = math.asin(max(-1.0, min(1.0, -s.fwd[2]))) + self.rng.gauss(0, sigma)
            if pitch > self.n.look_down_thr:
                c = self._conf(d, 0.5 + min(0.3, pitch - self.n.look_down_thr))
                self._sig(res, (seat, "looking_down"), c)
                res.dets.append({"seat": seat, "label": "head down", "uv": s.uv, "size_px": s.size_px, "conf": c})
        if abs(yaw) < self.n.head_turn_thr:
            return
        gaze_to_clock = self._angle(s.fwd, [c - p for c, p in zip(CLOCK_XYZ, s.pos)])
        conf = self._conf(d, 0.55 + min(0.35, abs(yaw) - self.n.head_turn_thr))
        clock = gaze_to_clock < self.n.clock_cone_rad
        self._sig(res, (seat, "head_turned"), conf, ("allowed_look", "looking at the wall clock") if clock else None)
        res.dets.append({"seat": seat, "label": "clock look" if clock else f"head {'left' if yaw > 0 else 'right'}",
                         "uv": s.uv, "size_px": s.size_px, "conf": conf})

    def _object(self, s, students, invig, cam_pos, res):
        owner = nearest_seat(s.pos[:2], 1.2)
        d = math.dist(cam_pos, s.pos)
        if owner is None or owner not in students or self._missed((owner, s.model, round(s.pos[0], 1)),
                                                                  self.p_object_miss(d, s.size_px)):
            return
        conf = self._conf(d)
        key = (owner, "phone_in_hand")
        det = {"seat": owner, "uv": s.uv, "size_px": s.size_px}
        if s.model == "phone":
            self._sig(res, key, conf)
            res.dets.append({**det, "label": "phone", "conf": conf})
        elif s.model == "calculator" or s.model in self.n.as_phone:
            p_conf = self.n.calc_as_phone if s.model == "calculator" else self.n.as_phone[s.model]
            name = s.model.replace("_", " ")
            if self.rng.random() < p_conf:                     # lookalike confusion (detector error)
                c = round(conf * 0.7, 3)
                known = self._known_at(self._t, s.pos)       # context: this spot holds a known object
                self._sig(res, key, c, ("known_object", f"{known.replace('_', ' ')} mistaken for a phone")
                          if known else None)
                res.dets.append({**det, "label": "phone?", "conf": c})
            else:
                self._remember(self._t, s.pos, s.model)
                res.dets.append({**det, "label": name, "conf": conf})
                if s.model == "calculator" and s.pos[2] > H.DESK_H + 0.05:
                    res.notes.append((owner, "permitted_device", "calculator in hand (permitted)"))
        elif s.model == "pen":                          # v4: a pen passed across the gap can look like an exchange
            dy = s.pos[1] - H.student_xy(owner)[1]
            other = H.neighbour(owner, "left" if dy > 0 else "right") if abs(dy) >= self.n.exchange_reach_m else None
            if other is not None and self.rng.random() < self.n.pen_as_exchange:
                k = (pair_id(owner, other), "material_exchange")
                self._sig(res, k, round(conf * 0.8, 3))
                res.dets.append({**det, "seat": k[0], "label": "exchange?", "conf": conf})
        elif s.model == "paper":
            dy = s.pos[1] - H.student_xy(owner)[1]
            if any(math.dist(s.pos[:2], v.pos[:2]) < 0.9 for v in invig):
                self._sig(res, (pair_id(owner, INVIGILATOR), "material_exchange"), conf,
                          ("authorised_exchange", "paper handed to the invigilator"))
                return
            if abs(dy) < self.n.exchange_reach_m:
                return                                  # sheet at the student's own desk
            other = H.neighbour(owner, "left" if dy > 0 else "right")
            if other is None:
                return
            k = (pair_id(owner, other), "material_exchange")
            self._sig(res, k, conf)
            res.dets.append({**det, "seat": k[0], "label": "paper exchange", "conf": conf})

    @staticmethod
    def _angle(a, b):
        na = math.sqrt(sum(c * c for c in a)) or 1.0
        nb = math.sqrt(sum(c * c for c in b)) or 1.0
        return math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)) / (na * nb))))


# ---------------------------------------------------------------- yolo
def assign_seats_by_projection(persons, cam_pos, cam_rot, wh, fov):
    """Give every person box the seat whose projected head lies inside it (nearest box centre
    wins, one person per seat); a box with no seat head inside is the invigilator / unknown."""
    heads = {}
    for seat in H.seat_ids():
        p = project(H.head_xyz(seat), cam_pos, cam_rot, wh[0], wh[1], fov)
        if p is not None and 0 <= p[0] < wh[0] and 0 <= p[1] < wh[1]:
            heads[seat] = p
    taken = {}
    for j, pe in enumerate(persons):
        x1, y1, x2, y2 = pe["box"]
        best = None
        for seat, (u, v, d) in heads.items():
            if x1 - 5 <= u <= x2 + 5 and y1 - 15 <= v <= y1 + 0.45 * (y2 - y1):
                score = abs((x1 + x2) / 2 - u) + 0.02 * d
                if best is None or score < best[0]:
                    best = (score, seat)
        if best and (best[1] not in taken or taken[best[1]][0] > best[0]):
            taken[best[1]] = (best[0], j)
    seat_of = {j: seat for seat, (_, j) in taken.items()}
    return [seat_of.get(j, INVIGILATOR) for j in range(len(persons))]


class YoloPerception:
    """Real detector + PROCTA SignalExtractor on camera frames, seats from the camera pose."""

    def __init__(self, cfg, mode, context, point, detector=None):
        from procta.detect import Detector
        from procta.signals import SignalExtractor
        from procta.temporal import signal_mode
        self.det = detector or Detector(cfg)
        self.sig = SignalExtractor(cfg, signal_mode(mode), context=context, point=point)

    def set_point(self, point):
        """New observation point = new viewpoint: the head-pose calibration restarts."""
        self.sig.set_point(point)

    def __call__(self, frame, cam_pos, cam_rot_flat, fov, t):
        h, w = frame.shape[:2]
        dets = self.det(frame, t)
        seats = assign_seats_by_projection(dets["persons"], cam_pos, rows(cam_rot_flat), (w, h), fov)
        for pe, seat in zip(dets["persons"], seats):
            pe["id"] = seat                       # identity = seat (no seat zones on a moving camera)
        signals = self.sig(dets)
        res = Perception(signals=dict(signals), present=set(self.sig.present))
        for pe in dets["persons"]:
            if pe["id"] != INVIGILATOR:
                x1, y1, x2, y2 = pe["box"]
                res.dets.append({"seat": pe["id"], "label": "student", "uv": ((x1 + x2) / 2, (y1 + y2) / 2),
                                 "size_px": (x2 - x1, y2 - y1), "conf": pe["conf"]})
        for ph in dets["phones"]:
            x1, y1, x2, y2 = ph["box"]
            res.dets.append({"seat": "", "label": "phone", "uv": ((x1 + x2) / 2, (y1 + y2) / 2),
                             "size_px": (x2 - x1, y2 - y1), "conf": ph["conf"]})
        res.notes = [(who, kind, text) for _, who, kind, text in self.sig.notes]
        self.sig.notes.clear()
        return res
