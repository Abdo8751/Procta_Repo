"""
All tunable settings for the Yanshee deployment in one place.

Every value here can be overridden from the command line of launch.py / replay.py,
so you normally never need to edit this file during the experiment.
"""
from dataclasses import dataclass, field, asdict


@dataclass
class RobotSettings:
    ip: str = "192.168.1.100"          # Yanshee IP on the lab router (find it with the Yanshee app or the router page)
    rest_port: int = 9090              # YanAPI REST port (http://<ip>:9090/v1/)
    stream_port: int = 8000            # MJPEG stream port (http://<ip>:8000/stream.mjpg)
    stream_resolution: str = "640x480" # open_vision_stream resolution; 640x480 is the reliable default
    neck_servo: str = "NeckLR"         # head-turn servo (servo 17, valid range 15-165, 90 = straight ahead)
    neck_min: int = 15
    neck_max: int = 165
    neck_center: int = 90
    neck_runtime_ms: int = 600         # how long one head turn takes (YanAPI allows 200-4000 ms)
    settle_s: float = 0.4              # extra wait after a turn before frames are used (motion blur)


@dataclass
class ScanSettings:
    mode: str = "sweep"                # static | sweep | adaptive
    views: list = field(default_factory=lambda: [60, 90, 120])  # NeckLR angles, one per "view" of the room
    static_angle: int = 90             # used when mode == static
    dwell_s: float = 8.0               # time spent looking at each view in sweep mode
    adaptive_max_dwell_s: float = 20.0 # adaptive mode: stay up to this long while a view has open suspicion


@dataclass
class DetectionSettings:
    det_model: str = "yolov8n.pt"
    pose_model: str = "yolov8n-pose.pt"
    imgsz: int = 416
    phone_conf: float = 0.25
    person_conf: float = 0.35
    phone_proximity_factor: float = 1.5   # [INPUT A] wrist within 1.5 x phone-box diagonal -> "phone in hand"
    head_turn_ratio: float = 0.28         # [RULE 4] |nose offset| / shoulder width above this -> head turned
    head_calib_frames: int = 15           # [RULE 4] per-student baseline for head direction (context, B2+)
    # Optional per-direction thresholds (editable live in the demo panel). "left"/"right" = as seen in the camera
    # picture (nose moves toward the image left / right). None = use head_turn_ratio for that side.
    head_left_ratio: object = None
    head_right_ratio: object = None
    # Looking down: nose height above the shoulder line / shoulder width drops by more than this below the
    # student's own baseline (median of the first head_calib_frames frames). 0 = off (the default: the thesis
    # results use left/right only). Counts as an E3 head deviation, with the reason "Head down".
    head_down_ratio: float = 0.0          # [RULE 4, optional]

    def left_thr(self):
        return self.head_turn_ratio if self.head_left_ratio is None else float(self.head_left_ratio)

    def right_thr(self):
        return self.head_turn_ratio if self.head_right_ratio is None else float(self.head_right_ratio)


MAX_FROZEN_GAP_S = 30.0  # per-view evidence frozen longer than this (head elsewhere / stream gap) is discarded


# ==========================================================================================================
# DECISION THRESHOLDS - the [RULE n] tag says which rule in verifier.py uses each number
# ==========================================================================================================
@dataclass
class VerifierSettings:
    config: str = "B3"                    # B0 | B1 | B2 | B3
    window_s: float = 3.0                 # [RULE 6] temporal confirmation window (observed seconds)
    min_fraction: float = 0.70            # [RULE 6] >= 70% of frames in the window must be positive
    close_after_s: float = 2.0            # [RULE 8] hysteresis: close after 2 s with no positive frame
    consolidate_s: float = 30.0           # [RULE 9] repeats within 30 s extend the same alert (B3)
    b0_cooldown_s: float = 5.0            # [RULE 5] frame-level baseline: max one alert per 5 s per student+event
    head_episode_min_s: float = 1.0       # [RULE 7] E3: a deviation counts if it lasts >= 1 s
    head_long_s: float = 5.0              # [RULE 7] E3: one deviation of >= 5 s is enough
    head_count: int = 3                   # [RULE 7] E3: or >= 3 deviations ...
    head_count_window_s: float = 30.0     # [RULE 7] ... within 30 s
    min_track_age_s: float = 1.0          # [RULE 2] context: ignore people seen for < 1 s (passers-by)
    max_frozen_gap_s: float = MAX_FROZEN_GAP_S  # [RULE 1] a view unobserved longer than this: close + discard its evidence


# ==========================================================================================================
# THE CONFIGURATION SWITCH - which rules of verifier.py each configuration uses
#   temporal    -> RULES 6, 7, 8 (confirmation over time, alert end); without it: RULE 5 (frame level)
#   context     -> RULES 2, 3 (phone near wrist only), 4 (per-student baseline, allowed sides)
#   consolidate -> RULE 9 (repeat within 30 s extends the same alert)
# ==========================================================================================================
CONFIG_FLAGS = {
    #       temporal  context  consolidate
    "B0": (False,     False,   False),
    "B1": (True,      False,   False),
    "B2": (True,      True,    False),
    "B3": (True,      True,    True),
}


def to_dict(*settings):
    out = {}
    for s in settings:
        out[type(s).__name__] = asdict(s)
    return out
