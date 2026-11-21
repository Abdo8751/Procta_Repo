"""Editable simulation settings: sim/configs/{hall,robot,sensor}.json.

Every value has a default here; a JSON file only needs the keys you want to change. Unknown keys
are an error (catches typos). The files are read when the modules are imported, so a Webots run
or a test always uses what is on disk.

  hall.json    exam-hall layout (rows, seats, desk size, 1.25 m gap, aisles) - the world is rebuilt
               from it by sim/run.py (sim/tools/build_world.py)
  robot.json   strategy (overview / patrol), speeds, dwell, sweeps, camera, active re-observation
  sensor.json  sim_sensor noise model (misses, false positives, confidence, head direction)
"""

import json
from pathlib import Path

CONFIGS = Path(__file__).resolve().parent / "configs"

HALL = {
    "rows": 5,                 # rows of desks (row 1 = front)
    "seats_per_row": 6,        # desks per row (S1 = students' left)
    "desk_width_m": 0.80,      # sideways
    "desk_depth_m": 0.50,
    "desk_height_m": 0.74,
    "gap_m": 1.25,             # clear gap between neighbouring desks, sideways and front-to-back
    "side_aisle_m": 2.475,     # from the outermost desk edge to the side wall
    "front_zone_m": 3.75,      # from the row-1 desk centre to the front wall (invigilator desk, board)
    "back_zone_m": 7.25,       # from the last-row desk centre to the back wall (robot start area)
    "ceiling_m": 3.6,
    "seed_for_clothes": 7,
}

ROBOT = {
    "strategy": "overview",    # overview: watch the hall from the front, go closer only to investigate
                               # patrol:   walk the loop of observation points P1-P6
    "start_point": "P0",       # where the robot stands when the exam starts: P0 (front, overview) or
                               # "" = the back of the hall; the patrol strategy starts at its nearest point
    "max_speed_mps": 0.6,
    "max_turn_rps": 0.9,
    "camera_pitch_rad": 0.12,  # head camera pitch down (real D435 mount: 0.83)
    "camera_fov_rad": 1.204,   # 69 deg horizontal (D435 RGB)
    "camera_width": 960,
    "camera_height": 540,
    "camera_period_ms": 64,    # ~15 frames per second
    "overview_sweep_rad": 1.0, # overview: torso sweeps +-this (whole hall from the front)
    "overview_sweep_period_s": 14.0,
    "patrol_dwell_s": 8.0,     # patrol: dwell at each point
    "patrol_sweep_rad": 0.45,
    "walk_look_rad": 1.3,      # torso turned sideways while walking towards the front
    "pause_s": 3.5,            # condition C: one look at an unconfirmed candidate
    "pause_every_s": 6.0,
    "active": {                # condition C (sim/active.py ActiveParams)
        "low_conf": 0.55, "far_m": 7.0, "occluded_s": 0.6, "max_extend_s": 6.0, "reobserve_s": 8.0,
        "reject_after_s": 3.5, "min_gain": 0.8, "max_detour_m": 14.0, "min_on_time_s": 0.5,
        "look_max_m": 6.0,     # nearer seats: look first (torso); farther: walk there straight away
        "walk_min_on_time_s": 1.2, "walk_min_conf": 0.4,
        "max_per_loop": 3,
        "look_again_s": 1e9,   # experiment: 12 (a repeated head turn gets a 2nd look)
    },
}

SENSOR = {                     # sim/perception.py NoiseModel
    "person_miss_near": 0.05, "person_miss_far": 0.65, "near_m": 3.0, "far_m": 12.0,
    "object_miss_near": 0.10, "object_miss_far": 0.90, "object_far_m": 10.0, "min_object_px": 6.0,
    "miss_burst_s": 0.4, "head_sigma": 0.07, "head_turn_thr": 0.45, "face_visible_cos": -0.15,
    "calc_as_phone": 0.12, "fp_rate_per_min": 0.12, "fp_mean_s": 0.8, "conf_jitter": 0.08,
    "exchange_reach_m": 0.55, "clock_cone_rad": 0.35, "head_smoothing": 0.5,
    # experiment: objects on the desks the detector sometimes reports as a phone (per frame, when visible);
    # calculator = calc_as_phone. Assumed values; the pencil case is the real confusion seen in Test_1.
    "as_phone": {"pencil_case": 0.06, "eraser": 0.02, "ruler": 0.01, "bottle": 0.01},
    "object_memory_s": 5.0,    # context: a "phone" where a known object was recognised in the last 5 s ...
    "object_memory_m": 0.12,   # ... within 12 cm is that object, not a phone
    "hand_conf": 0.75,         # confidence of the "hands below the desk" cue (pose: wrists under the desk edge)
    "face_as_phone": 0.15,     # v3: hand at the face -> per-frame phone false positive
    "face_head_turn": 0.10,    # v3: hand at the face -> head-direction error
    "arm_up_head_turn": 0.20,  # v3: arm over the head -> head-direction error
    "look_down_cue": False,    # v4: report a head bowed well below the writing posture (on in v4 runs only)
    "look_down_thr": 0.70,     # v4: head pitch (rad) counted as "looking down at the lap / under the hand"
    "pen_as_exchange": 0.5,    # v4: a pen held out between two desks read as a material exchange (per frame)
}


def _merge(defaults, user, where):
    out = dict(defaults)
    for k, v in user.items():
        if k.startswith("_"):              # "_comment" keys are allowed
            continue
        if k not in defaults:
            raise KeyError(f"{where}: unknown setting '{k}' (known: {', '.join(defaults)})")
        out[k] = _merge(defaults[k], v, f"{where}.{k}") if isinstance(defaults[k], dict) else v
    return out


def load(name):
    defaults = {"hall": HALL, "robot": ROBOT, "sensor": SENSOR}[name]
    p = CONFIGS / f"{name}.json"
    user = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return _merge(defaults, user, p.name)


def write_defaults(overwrite=False):
    """Write the three files with every default (a starting point for editing)."""
    for name, d in (("hall", HALL), ("robot", ROBOT), ("sensor", SENSOR)):
        p = CONFIGS / f"{name}.json"
        if overwrite or not p.exists():
            p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
