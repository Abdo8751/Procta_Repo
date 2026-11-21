"""Exam-hall geometry, shared by the world builder, the controllers and the evaluation.

Everything is derived from sim/configs/hall.json (defaults in sim/settings.py): change the number
of rows / seats, the desk size or the gap there and rebuild the world (python sim/run.py does it).

Frame (Webots ENU, metres): x = towards the FRONT of the hall (board, invigilator desk),
y = to the students' left, z = up. Students face +x. The hall is centred on (0, 0).

  * ROWS x SEATS single desks (one student each); row 1 is nearest the front.
  * every desk is separated from its neighbours by a clear gap (default 1.25 m), sideways and
    front-to-back (exam spacing rule). Every sideways gap is a walkable aisle: on its centre
    line the robot is (gap + desk width) / 2 from the nearest student.
  * seat ids R<row>S<seat>; S1 is the seat with the largest y (students' left, image right
    when the room is seen from the front), S<SEATS> the smallest y.
  * side aisles along the walls, a front cross-aisle and a back area where the robot starts.
"""

import math

import settings

_C = settings.load("hall")
ROWS, SEATS = int(_C["rows"]), int(_C["seats_per_row"])
DESK_W, DESK_D, DESK_H = _C["desk_width_m"], _C["desk_depth_m"], _C["desk_height_m"]
GAP = _C["gap_m"]                                    # clear gap between neighbouring desks
COL_PITCH = DESK_W + GAP                             # between desk centres sideways
ROW_PITCH = DESK_D + GAP                             # between desk centres front-to-back
HALL_X = (ROWS - 1) * ROW_PITCH + _C["front_zone_m"] + _C["back_zone_m"]
HALL_Y = (SEATS - 1) * COL_PITCH + DESK_W + 2 * _C["side_aisle_m"]
HALL_Z = _C["ceiling_m"]
X_MIN, X_MAX, Y_MIN, Y_MAX = -HALL_X / 2, HALL_X / 2, -HALL_Y / 2, HALL_Y / 2
ROW1_DESK_X = X_MAX - _C["front_zone_m"]             # desk centre of row 1
SEAT_BACK = 0.50                                     # student pelvis is this far behind the desk centre
SEAT_H = 0.46                                        # chair seat height


def all_seat_ids():
    """Every desk in the hall (the world always has a student model at each; absent ones are removed)."""
    return [f"R{r}S{s}" for r in range(1, ROWS + 1) for s in range(1, SEATS + 1)]


_PRESENT = None                                      # None = every desk has a student


def occupied_seats(n):
    """The desks used when only n students sit the exam: spread over every row (front rows first if n does not
    divide evenly), a contiguous block in each row so that every student keeps a side neighbour, centred, with
    alternate rows shifted by one when the block cannot be exactly centred."""
    n = max(0, min(int(n), ROWS * SEATS))
    out = []
    for r in range(1, ROWS + 1):
        k = min(SEATS, n // ROWS + (1 if r <= n % ROWS else 0))
        free = SEATS - k
        start = free // 2 + 1 + ((r + 1) % 2 if free % 2 else 0)
        out += [f"R{r}S{s}" for s in range(start, start + k)]
    return out


def set_students(n=None):
    """Seat n students (None or a full hall: everyone). Every module that asks seat_ids() then sees only them."""
    global _PRESENT
    _PRESENT = None if n is None or int(n) >= ROWS * SEATS else set(occupied_seats(n))


def n_students():
    return ROWS * SEATS if _PRESENT is None else len(_PRESENT)


def seat_ids():
    """Seats with a student (all desks unless set_students() seated fewer)."""
    return [s for s in all_seat_ids() if _PRESENT is None or s in _PRESENT]


def parse(seat):
    r, s = seat[1:].split("S")
    return int(r), int(s)


def desk_xy(seat):
    r, s = parse(seat)
    return ROW1_DESK_X - (r - 1) * ROW_PITCH, ((SEATS + 1) / 2 - s) * COL_PITCH


def student_xy(seat):
    x, y = desk_xy(seat)
    return x - SEAT_BACK, y


def head_xyz(seat):
    x, y = student_xy(seat)
    return x + 0.05, y, SEAT_H + 0.30 + 0.37 + 0.09     # seat + pelvis offset + neck + head centre (writing pose)


def neighbour(seat, side="right"):
    """Seat directly to the student's right (smaller y, S+1) or left (S-1), or None at the edge."""
    r, s = parse(seat)
    n = s + 1 if side == "right" else s - 1
    seat = f"R{r}S{n}"
    return seat if 1 <= n <= SEATS and (_PRESENT is None or seat in _PRESENT) else None


def side_neighbours(seat):
    """Every seat directly left / right in the same row."""
    return [n for n in (neighbour(seat, "left"), neighbour(seat, "right")) if n]


# ---------------------------------------------------------------- aisles and patrol
# centre lines of the gaps between desk columns (S1|S2, S2|S3, ...), largest y first
GAP_Y = tuple((desk_xy(f"R1S{s}")[1] + desk_xy(f"R1S{s + 1}")[1]) / 2 for s in range(1, SEATS))
SIDE_AISLE_Y = ((desk_xy("R1S1")[1] + DESK_W / 2 + Y_MAX) / 2, (desk_xy(f"R1S{SEATS}")[1] - DESK_W / 2 + Y_MIN) / 2)
FRONT_AISLE_X = ROW1_DESK_X + DESK_D / 2 + 1.0
BACK_AISLE_X = student_xy(f"R{ROWS}S1")[0] - 1.3
ROBOT_START = (X_MIN + 2.0, 0.0, 0.0)              # back of the hall, facing the front
_N = len(GAP_Y)
_GA = round((_N - 1) / 4) if _N > 1 else 0         # the two main gaps of the patrol (default S2|S3, S4|S5)
_GB = _N - 1 - _GA
INNER_AISLE_Y = (GAP_Y[_GA], GAP_Y[_GB]) if _N else (0.0, 0.0)


def _between(r):
    """x between row r (its students) and row r + 1 (its desks)."""
    return (student_xy(f"R{r}S1")[0] + desk_xy(f"R{r + 1}S1")[0]) / 2


# Permitted observation points (x, y, yaw the robot faces). Every point faces the back of the
# hall (yaw = pi), i.e. the students' faces: from behind neither head direction nor a phone held
# in front of the body is visible.
#   P0      overview point: centre of the front aisle (strategy "overview")
#   P1-P6   patrol loop on the two main gaps (strategy "patrol")
#   R1-R4   on the outer gaps, used for re-observation (close, frontal view of the outer columns)
_R_A, _R_B = 1, max(2, ROWS - 2)                   # default: between rows 1-2 and 3-4
_R_C, _R_D = min(2, ROWS - 1), ROWS - 1            # default: between rows 2-3 and 4-5
OVERVIEW_POINT = (FRONT_AISLE_X, min(list(GAP_Y) or [0.0], key=abs), math.pi)
OBSERVATION_POINTS = {
    "P1": (_between(_R_A), INNER_AISLE_Y[0], math.pi),
    "P2": (_between(_R_B), INNER_AISLE_Y[0], math.pi),
    "P3": (FRONT_AISLE_X, INNER_AISLE_Y[0], math.pi),
    "P4": (FRONT_AISLE_X, INNER_AISLE_Y[1], math.pi),
    "P5": (_between(_R_B), INNER_AISLE_Y[1], math.pi),
    "P6": (_between(_R_A), INNER_AISLE_Y[1], math.pi),
}
REOBSERVATION_POINTS = {
    "R1": (_between(_R_C), GAP_Y[0], math.pi),
    "R2": (_between(_R_D), GAP_Y[0], math.pi),
    "R3": (_between(_R_C), GAP_Y[-1], math.pi),
    "R4": (_between(_R_D), GAP_Y[-1], math.pi),
} if _N >= 2 and ROWS >= 3 else {}
PERMITTED_POINTS = {"P0": OVERVIEW_POINT, **OBSERVATION_POINTS, **REOBSERVATION_POINTS}
PATROL_ORDER = ["P3", "P1", "P2", "P5", "P6", "P4"]

# Static baseline camera: high on the front wall, looking back over the hall.
STATIC_CAMERA = {"position": (X_MAX - 0.15, 0.0, HALL_Z - 0.3), "pitch": 0.42, "yaw": math.pi,
                 "fov": 1.75, "width": 1280, "height": 720}

CLOCK_POS = (1.0, Y_MAX - 0.06, min(2.5, HALL_Z - 0.6))   # on the left side wall
INVIGILATOR_DESK = (X_MAX - 1.3, 0.0)

MIN_STUDENT_DIST = 1.0                             # robot never closer to a student centre


def min_student_distance(x, y):
    return min(math.hypot(x - sx, y - sy) for sx, sy in map(student_xy, seat_ids()))


def right_line_y(seat):
    """y of the walkable line on the student's right (the gap to S+1, or the side aisle for the last seat).
    A phone hidden in the lap is held in the right hand: from there the camera looks under the desk edge."""
    s = parse(seat)[1]
    return GAP_Y[s - 1] if s < SEATS else SIDE_AISLE_Y[1]


# Side points (experiment, sim/experiment.py): beside every student, level with the chair, on the line to
# the student's right - the only standpoints from which a phone in the lap is visible (desk_blocks_view).
SIDE_POINTS = {}
for _r in range(1, ROWS + 1):
    for _s in range(1, SEATS + 1):
        _x, _ = student_xy(f"R{_r}S{_s}")
        SIDE_POINTS.setdefault(f"W{_r}_{_s}", (_x, right_line_y(f"R{_r}S{_s}"), math.pi))


def side_point_for(seat):
    r, s = parse(seat)
    return f"W{r}_{s}"


FRONT_PANELS = False                               # open desks (white top, black legs), no front panel
PANEL_LOW = 0.30                                   # with FRONT_PANELS: a panel from 0.30 m up to the top


def desk_blocks_view(cam, obj, margin=0.0):
    """True if the straight line from the camera to an object below the desk tops passes through a desk top or
    a desk's front panel (an object in the lap is hidden from the front; from beside the desk the line passes
    the desk's side edge)."""
    top = DESK_H
    if obj[2] >= top:
        return False
    if cam[2] > top:                                   # through a desk top
        f = (cam[2] - top) / (cam[2] - obj[2])
        x, y = cam[0] + f * (obj[0] - cam[0]), cam[1] + f * (obj[1] - cam[1])
        for seat in all_seat_ids():                    # empty desks block the view too
            dx, dy = desk_xy(seat)
            if abs(x - dx) <= DESK_D / 2 + margin and abs(y - dy) <= DESK_W / 2 + margin:
                return True
    for seat in (all_seat_ids() if FRONT_PANELS else ()):  # through a front panel (plane x = desk front edge)
        dx, dy = desk_xy(seat)
        px = dx + DESK_D / 2
        if (cam[0] - px) * (obj[0] - px) >= 0:
            continue
        f = (px - cam[0]) / (obj[0] - cam[0])
        y, z = cam[1] + f * (obj[1] - cam[1]), cam[2] + f * (obj[2] - cam[2])
        if abs(y - dy) <= DESK_W / 2 + margin and PANEL_LOW <= z <= top:
            return True
    return False


LAP_FRONT_M = 1.2                                  # lap visible from at most this far in front of the chair
LAP_SIDE_M = 0.45                                  # ... and only from the student's right side
LAP_REACH_M = 0.55                                 # objects farther from the student's centre are not in the lap


def lap_visible(cam, obj):
    """An object in the lap (below the desk top) is hidden by the desk top and the student's own body and hands
    (held low, screen turned towards the student): it is visible only from the student's right (the phone is in
    the right hand), level with the chair (at most LAP_FRONT_M in front of it), and not through a desk top."""
    if obj[2] >= DESK_H:
        return True
    sx, sy = min((student_xy(s) for s in seat_ids()), key=lambda p: math.dist(p, obj[:2]))
    if math.dist((sx, sy), obj[:2]) > LAP_REACH_M:      # held out between the desks (e.g. a sheet being passed)
        return not desk_blocks_view(cam, obj)
    return cam[0] - sx <= LAP_FRONT_M and cam[1] < sy - LAP_SIDE_M and not desk_blocks_view(cam, obj)


# objects lying on the desks (build_world.py places them, seeded); the sensor may mistake them for a phone
DESK_OBJECTS = {"pencil_case": (0.20, 0.07, 0.05), "ruler": (0.30, 0.03, 0.005), "eraser": (0.05, 0.025, 0.012),
                "bottle": (0.07, 0.07, 0.22), "calculator": (0.16, 0.08, 0.015)}


def desk_items(seed=None):
    """seat -> [(model, dx, dy, yaw)] offsets from the desk centre: 1-3 objects per desk."""
    import random
    rng = random.Random(_C["seed_for_clothes"] if seed is None else seed)
    out = {}
    for seat in all_seat_ids():
        k = rng.choice((1, 2, 2, 3))
        models = rng.sample(["pencil_case", "ruler", "eraser", "bottle", "calculator", "pencil_case"], k)
        spots = rng.sample([(-0.12, 0.28), (0.1, 0.3), (-0.12, -0.28), (0.12, -0.3), (0.15, 0.0)], k)
        out[seat] = [(m, dx, dy, round(rng.uniform(-0.5, 0.5), 2)) for m, (dx, dy) in zip(dict.fromkeys(models), spots)]
    return out


# ---------------------------------------------------------------- student poses
# SeatedStudent joint fields (radians); 0 = Pedestrian rest pose (arms hanging, head straight).
# Measured conventions (sim/worlds/pose_test.wbt): shoulder pitch < 0 swings the arm forward/up,
# elbow < 0 bends the forearm forward, head pitch > 0 looks down, head yaw > 0 looks to the
# student's left (+y), right shoulder roll < 0 moves the right arm out to the right (-y), left
# shoulder roll > 0 moves the left arm out to the left, torso lean > 0 leans to the right (-y).
# Missing fields in a pose = WRITING. Passing paper across the 1.25 m gap needs both students to
# lean and stretch (hands meet ~1.0 m from each student centre).
WRITING = {"torsoLean": 0.0, "headYaw": 0.0, "headPitch": 0.42, "rightShoulderPitch": -0.42, "rightShoulderRoll": 0.0,
           "rightElbow": -1.25, "leftShoulderPitch": -0.38, "leftShoulderRoll": 0.0, "leftElbow": -1.3}
POSES = {
    "writing": {},
    "head_left": {"headYaw": 0.9, "headPitch": 0.2},
    "head_right": {"headYaw": -0.9, "headPitch": 0.2},
    "raise_hand": {"headPitch": 0.0, "rightShoulderPitch": -2.95, "rightShoulderRoll": -0.1, "rightElbow": -0.25},
    "hold_phone": {"headPitch": 0.6, "rightShoulderPitch": -0.55, "rightElbow": -1.6, "leftShoulderPitch": -0.3,
                   "leftElbow": -1.2},                  # phone above the desk at chest height, screen to the face
    "hold_calculator": {"headPitch": 0.5, "rightShoulderPitch": -0.3, "rightElbow": -1.5},
    "pass_right": {"torsoLean": 0.32, "headYaw": -0.7, "headPitch": 0.15, "rightShoulderPitch": -0.35,
                   "rightShoulderRoll": -1.35, "rightElbow": -0.15},
    "pass_left": {"torsoLean": -0.32, "headYaw": 0.7, "headPitch": 0.15, "leftShoulderPitch": -0.35,
                  "leftShoulderRoll": 1.35, "leftElbow": -0.15},
    "look_clock": {"headYaw": 1.2, "headPitch": -0.3},
    # secretive phone use: both hands in the lap below the desk edge, head down at the lap
    "phone_lap": {"headPitch": 0.75, "rightShoulderPitch": 0.0, "rightShoulderRoll": -0.2, "rightElbow": -1.15,
                  "leftShoulderPitch": 0.0, "leftElbow": -1.15},
    "hands_lap": {"headPitch": 0.6, "rightShoulderPitch": 0.05, "rightElbow": -1.1,
                  "leftShoulderPitch": 0.05, "leftElbow": -1.1},       # innocent: resting / searching the bag
    # everyday movements of honest students (experiment v3: everyone does some, at random)
    "stretch": {"headPitch": -0.25, "rightShoulderPitch": -2.85, "rightElbow": -0.25,
                "leftShoulderPitch": -2.85, "leftElbow": -0.25},
    "fix_clothes": {"headPitch": 0.55, "rightShoulderPitch": -0.75, "rightShoulderRoll": 0.45, "rightElbow": -2.1,
                    "leftShoulderPitch": -0.25, "leftElbow": -0.7},     # collar / sleeve
    "touch_face": {"headPitch": 0.15, "rightShoulderPitch": -1.15, "rightShoulderRoll": 0.3, "rightElbow": -2.35},
    "scratch_head": {"headPitch": 0.3, "rightShoulderPitch": -2.45, "rightShoulderRoll": -0.35, "rightElbow": -2.0},
    "head_on_hand": {"headPitch": 0.2, "headYaw": -0.2, "torsoLean": 0.1, "rightShoulderPitch": -0.65,
                     "rightElbow": -2.45},                              # chin resting on the hand
    "posture_shift": {"torsoLean": -0.16, "headPitch": 0.25, "leftShoulderPitch": -0.15, "leftElbow": -0.8},
    "arrange_papers": {"headPitch": 0.6, "torsoLean": 0.05, "rightShoulderPitch": -0.95, "rightElbow": -0.95,
                       "leftShoulderPitch": -0.95, "leftElbow": -0.95},   # hands on the desk top, not below it
    # v4 (realistic students): quick looks around, subtle cheating
    "glance_left": {"headYaw": 0.55, "headPitch": 0.1},
    "glance_right": {"headYaw": -0.55, "headPitch": 0.1},
    "glance_back_left": {"headYaw": 1.25, "headPitch": 0.0, "torsoLean": -0.08},     # over the shoulder
    "glance_back_right": {"headYaw": -1.25, "headPitch": 0.0, "torsoLean": 0.08},
    "look_up": {"headPitch": -0.22},                                                  # at the invigilator / robot
    "peek_left": {"headYaw": 0.62, "headPitch": 0.5},                                 # at the neighbour's paper
    "peek_right": {"headYaw": -0.62, "headPitch": 0.5},
    # phone held between the knees under the desk, head bowed over it (the desk hides the phone from the front)
    "phone_lap_down": {"headPitch": 1.0, "rightShoulderPitch": 0.05, "rightShoulderRoll": -0.15, "rightElbow": -1.05,
                       "leftShoulderPitch": 0.05, "leftElbow": -1.05},
    # reading a slip under the left hand on the desk: head down and slightly to the left, left hand flat
    "sheet_peek": {"headPitch": 0.82, "headYaw": 0.28, "leftShoulderPitch": -0.5, "leftElbow": -1.15},
}
POSES.update({
    # v4 everyday behaviour of honest students (experiment v4: every student, every ~15 s)
    "adjust_chair": {"torsoLean": 0.06, "headPitch": 0.35, "rightShoulderPitch": 0.25, "rightShoulderRoll": -0.35,
                     "rightElbow": -0.35, "leftShoulderPitch": 0.25, "leftShoulderRoll": 0.35, "leftElbow": -0.35},
                     # both hands at the seat edges, below the desk: pulls the chair in / shifts back
    "think_up": {"headPitch": -0.18, "headYaw": 0.1, "rightShoulderPitch": -1.05, "rightShoulderRoll": 0.25,
                 "rightElbow": -2.3},                       # pen at the chin, looking up while thinking
    "read_close": {"headPitch": 0.64, "torsoLean": 0.03, "rightShoulderPitch": -0.5, "rightElbow": -1.2},
                 # leaning in to read the question: head lower than writing, just above the head-down cue
    "rub_eyes": {"headPitch": 0.3, "rightShoulderPitch": -1.3, "rightShoulderRoll": 0.2, "rightElbow": -2.4,
                 "leftShoulderPitch": -1.3, "leftShoulderRoll": -0.2, "leftElbow": -2.4},
    "drink": {"headPitch": -0.35, "rightShoulderPitch": -1.2, "rightShoulderRoll": 0.15, "rightElbow": -2.2},
    "turn_page": {"headPitch": 0.5, "torsoLean": -0.04, "leftShoulderPitch": -0.75, "leftShoulderRoll": 0.3,
                  "leftElbow": -0.9},
    "lean_back": {"torsoLean": 0.0, "headPitch": 0.05, "rightShoulderPitch": -0.15, "rightElbow": -0.9,
                  "leftShoulderPitch": -0.15, "leftElbow": -0.9},  # sits back, arms on the lap edge, looks ahead
    "pen_pause": {"headPitch": 0.42, "rightShoulderPitch": -0.55, "rightElbow": -1.45, "headYaw": -0.15},
})
FIDGETS = ("stretch", "fix_clothes", "touch_face", "scratch_head", "head_on_hand", "posture_shift",
           "arrange_papers", "look_around")                             # look_around = short head turn (head_left/right)
ITEMS = ("phone", "calculator", "paper", "pen", "note")   # held objects (note: left hand)
GLANCES = ("glance_left", "glance_right", "look_up", "glance_back_left", "glance_back_right")
