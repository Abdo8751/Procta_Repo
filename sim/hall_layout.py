"""Exam-hall geometry, shared by the world builder, the controllers and the evaluation.

Frame (Webots ENU, metres): x = towards the FRONT of the hall (board, invigilator desk),
y = to the students' left, z = up. Students face +x. The hall spans x in [-9, 9], y in [-8, 8].

  * 5 rows x 6 single desks (one student each); row 1 is nearest the front.
  * every desk is separated from its neighbours by a clear gap of 1.25 m, sideways and
    front-to-back (exam spacing rule). Every sideways gap is a walkable aisle: on its centre
    line the robot is 1.025 m from the nearest student.
  * seat ids R<row>S<seat>; S1 is the seat with the largest y (students' left, image right
    when the room is seen from the front), S6 the smallest y.
  * side aisles along the walls, a front cross-aisle and a back area where the robot starts.
"""

import math

HALL_X, HALL_Y, HALL_Z = 18.0, 16.0, 3.6          # inner size
X_MIN, X_MAX, Y_MIN, Y_MAX = -9.0, 9.0, -8.0, 8.0

ROWS, SEATS = 5, 6
DESK_W, DESK_D, DESK_H = 0.80, 0.50, 0.74          # single desk: width (y), depth (x), height
GAP = 1.25                                           # clear gap between neighbouring desks
COL_PITCH = DESK_W + GAP                             # 2.05 m between desk centres sideways
ROW_PITCH = DESK_D + GAP                             # 1.75 m between desk centres front-to-back
ROW1_DESK_X = 5.25                                   # desk centre of row 1
SEAT_BACK = 0.50                                     # student pelvis is this far behind the desk centre
SEAT_H = 0.46                                        # chair seat height


def seat_ids():
    return [f"R{r}S{s}" for r in range(1, ROWS + 1) for s in range(1, SEATS + 1)]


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
    return f"R{r}S{n}" if 1 <= n <= SEATS else None


def side_neighbours(seat):
    """Every seat directly left / right in the same row."""
    return [n for n in (neighbour(seat, "left"), neighbour(seat, "right")) if n]


# ---------------------------------------------------------------- aisles and patrol
# centre lines of the gaps between desk columns (S1|S2, S2|S3, ... S5|S6), largest y first
GAP_Y = tuple((desk_xy(f"R1S{s}")[1] + desk_xy(f"R1S{s + 1}")[1]) / 2 for s in range(1, SEATS))
SIDE_AISLE_Y = ((desk_xy("R1S1")[1] + DESK_W / 2 + Y_MAX) / 2, (desk_xy(f"R1S{SEATS}")[1] - DESK_W / 2 + Y_MIN) / 2)
FRONT_AISLE_X = ROW1_DESK_X + DESK_D / 2 + 1.0
BACK_AISLE_X = student_xy(f"R{ROWS}S1")[0] - 1.3
ROBOT_START = (-7.0, 0.0, 0.0)                     # back of the hall, facing the front
INNER_AISLE_Y = (GAP_Y[1], GAP_Y[3])               # the two gaps the default patrol uses

# Permitted observation points (x, y, yaw the robot faces). Every point faces the back of the
# hall (yaw = pi), i.e. the students' faces: from behind neither head direction nor a phone held
# in front of the body is visible. P1-P6 lie on the two main gaps (S2|S3 and S4|S5) and form the
# patrol loop; R1-R4 lie on the outer gaps and are used only for re-observation (close, frontal
# view of the outer columns). On a gap centre line the robot is >= 1.025 m from every student.
_X_12 = (student_xy("R1S1")[0] + desk_xy("R2S1")[0]) / 2            # between rows 1 and 2
_X_34 = (student_xy("R3S1")[0] + desk_xy("R4S1")[0]) / 2            # between rows 3 and 4
_X_23 = (student_xy("R2S1")[0] + desk_xy("R3S1")[0]) / 2
_X_45 = (student_xy("R4S1")[0] + desk_xy("R5S1")[0]) / 2
OBSERVATION_POINTS = {
    "P1": (_X_12, GAP_Y[1], math.pi),
    "P2": (_X_34, GAP_Y[1], math.pi),
    "P3": (FRONT_AISLE_X, GAP_Y[1], math.pi),
    "P4": (FRONT_AISLE_X, GAP_Y[3], math.pi),
    "P5": (_X_34, GAP_Y[3], math.pi),
    "P6": (_X_12, GAP_Y[3], math.pi),
}
REOBSERVATION_POINTS = {
    "R1": (_X_23, GAP_Y[0], math.pi),
    "R2": (_X_45, GAP_Y[0], math.pi),
    "R3": (_X_23, GAP_Y[4], math.pi),
    "R4": (_X_45, GAP_Y[4], math.pi),
}
PERMITTED_POINTS = {**OBSERVATION_POINTS, **REOBSERVATION_POINTS}
PATROL_ORDER = ["P3", "P1", "P2", "P5", "P6", "P4"]

# Static baseline camera: high on the front wall, looking back over the hall.
STATIC_CAMERA = {"position": (X_MAX - 0.15, 0.0, 3.3), "pitch": 0.42, "yaw": math.pi,
                 "fov": 1.75, "width": 1280, "height": 720}

CLOCK_POS = (1.0, Y_MAX - 0.06, 2.5)               # on the left side wall
INVIGILATOR_DESK = (7.7, 0.0)

MIN_STUDENT_DIST = 1.0                             # robot never closer to a student centre


def min_student_distance(x, y):
    return min(math.hypot(x - sx, y - sy) for sx, sy in map(student_xy, seat_ids()))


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
}
ITEMS = ("phone", "calculator", "paper")           # objects a student can hold (right hand)
