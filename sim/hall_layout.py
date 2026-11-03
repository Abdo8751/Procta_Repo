"""Exam-hall geometry, shared by the world builder, the controllers and the evaluation.

Frame (Webots ENU, metres): x = towards the FRONT of the hall (board, invigilator desk),
y = to the students' left, z = up. Students face +x. The hall spans x in [-8, 8], y in [-6, 6].

  * 5 rows x 6 seats; row 1 is nearest the front. Seats are grouped in 3 column pairs
    (neighbours in a pair sit side by side - that is where paper is passed).
  * seat ids R<row>S<seat>; S1 is the seat with the largest y (students' left, image right
    when the room is seen from the front), S6 the smallest y.
  * aisles: 2 inner aisles between the pairs (1.6 m wide), 2 side aisles along the walls,
    a front cross-aisle and a wide back cross-aisle. The robot walks only in aisles.
"""

import math

HALL_X, HALL_Y, HALL_Z = 16.0, 12.0, 3.2          # inner size
X_MIN, X_MAX, Y_MIN, Y_MAX = -8.0, 8.0, -6.0, 6.0

ROWS, SEATS = 5, 6
DESK_W, DESK_D, DESK_H = 0.75, 0.50, 0.74          # desk width (y), depth (x), height
PAIR_GAP = 0.05                                      # gap between the two desks of a pair
INNER_AISLE = 1.6
ROW_PITCH = 1.6
ROW1_DESK_X = 4.0                                    # desk centre of row 1
SEAT_BACK = 0.50                                     # student pelvis is this far behind the desk centre
SEAT_H = 0.46                                        # chair seat height

PAIR_W = 2 * DESK_W + PAIR_GAP
PAIR_Y = (PAIR_W + INNER_AISLE, 0.0, -(PAIR_W + INNER_AISLE))     # pair centres, S1/S2 pair first
_HALF = (DESK_W + PAIR_GAP) / 2


def seat_ids():
    return [f"R{r}S{s}" for r in range(1, ROWS + 1) for s in range(1, SEATS + 1)]


def parse(seat):
    r, s = seat[1:].split("S")
    return int(r), int(s)


def desk_xy(seat):
    r, s = parse(seat)
    pair = PAIR_Y[(s - 1) // 2]
    y = pair + (_HALF if s % 2 == 1 else -_HALF)
    return ROW1_DESK_X - (r - 1) * ROW_PITCH, y


def student_xy(seat):
    x, y = desk_xy(seat)
    return x - SEAT_BACK, y


def head_xyz(seat):
    x, y = student_xy(seat)
    return x + 0.05, y, SEAT_H + 0.30 + 0.37 + 0.09     # seat + pelvis offset + neck + head centre (writing pose)


def neighbour(seat):
    """Pair neighbour (the student paper can be passed to)."""
    r, s = parse(seat)
    return f"R{r}S{s + 1 if s % 2 == 1 else s - 1}"


def side_neighbours(seat):
    """Every seat directly left / right in the same row (pair neighbour and across the aisle)."""
    r, s = parse(seat)
    return [f"R{r}S{n}" for n in (s - 1, s + 1) if 1 <= n <= SEATS]


# ---------------------------------------------------------------- aisles and patrol
INNER_AISLE_Y = (PAIR_Y[0] - PAIR_W / 2 - INNER_AISLE / 2, PAIR_Y[2] + PAIR_W / 2 + INNER_AISLE / 2)
SIDE_AISLE_Y = ((PAIR_Y[0] + PAIR_W / 2 + Y_MAX) / 2, (PAIR_Y[2] - PAIR_W / 2 + Y_MIN) / 2)
FRONT_AISLE_X = ROW1_DESK_X + DESK_D / 2 + 0.9
BACK_AISLE_X = student_xy(f"R{ROWS}S1")[0] - 1.2
ROBOT_START = (-6.5, 0.0, 0.0)                     # back of the hall, facing the front

# Permitted observation points (x, y, yaw the robot faces). In the aisles, never closer than
# 1 m to a student. Ids are used in logs and the in-sim map.
OBSERVATION_POINTS = {
    "P1": (BACK_AISLE_X, INNER_AISLE_Y[0], 0.0),            # back of left inner aisle
    "P2": (1.2, INNER_AISLE_Y[0], 0.0),                     # middle of left inner aisle
    "P3": (FRONT_AISLE_X, INNER_AISLE_Y[0] + 0.9, math.pi), # front, facing the students
    "P4": (FRONT_AISLE_X, INNER_AISLE_Y[1] - 0.9, math.pi),
    "P5": (1.2, INNER_AISLE_Y[1], 0.0),                     # middle of right inner aisle
    "P6": (BACK_AISLE_X, INNER_AISLE_Y[1], 0.0),
}
PATROL_ORDER = ["P1", "P2", "P3", "P4", "P5", "P6"]

# Static baseline camera: high on the front wall, looking back over the hall.
STATIC_CAMERA = {"position": (X_MAX - 0.15, 0.0, 2.9), "pitch": 0.38, "yaw": math.pi,
                 "fov": 1.40, "width": 1280, "height": 720}

CLOCK_POS = (1.0, Y_MAX - 0.06, 2.3)               # on the left side wall
INVIGILATOR_DESK = (6.6, 0.0)

MIN_STUDENT_DIST = 1.0                             # robot never closer to a student centre


def min_student_distance(x, y):
    return min(math.hypot(x - sx, y - sy) for sx, sy in map(student_xy, seat_ids()))


# ---------------------------------------------------------------- student poses
# SeatedStudent joint fields (radians); 0 = Pedestrian rest pose (arms hanging, head straight).
# Measured conventions (sim/worlds/pose_test.wbt): shoulder pitch < 0 swings the arm forward/up,
# elbow < 0 bends the forearm forward, head pitch > 0 looks down, head yaw > 0 looks to the
# student's left (+y), right shoulder roll < 0 moves the right arm out to the right (-y), left
# shoulder roll > 0 moves the left arm out to the left. Missing fields in a pose = WRITING.
WRITING = {"headYaw": 0.0, "headPitch": 0.42, "rightShoulderPitch": -0.42, "rightShoulderRoll": 0.0,
           "rightElbow": -1.25, "leftShoulderPitch": -0.38, "leftShoulderRoll": 0.0, "leftElbow": -1.3}
POSES = {
    "writing": {},
    "head_left": {"headYaw": 0.9, "headPitch": 0.2},
    "head_right": {"headYaw": -0.9, "headPitch": 0.2},
    "raise_hand": {"headPitch": 0.0, "rightShoulderPitch": -2.95, "rightShoulderRoll": -0.1, "rightElbow": -0.25},
    "hold_phone": {"headPitch": 0.6, "rightShoulderPitch": -0.55, "rightElbow": -1.6, "leftShoulderPitch": -0.3,
                   "leftElbow": -1.2},                  # phone above the desk at chest height, screen to the face
    "hold_calculator": {"headPitch": 0.5, "rightShoulderPitch": -0.3, "rightElbow": -1.5},
    "pass_right": {"headYaw": -0.6, "headPitch": 0.25, "rightShoulderPitch": -0.95, "rightShoulderRoll": -0.85,
                   "rightElbow": -0.45},
    "pass_left": {"headYaw": 0.6, "headPitch": 0.25, "leftShoulderPitch": -0.95, "leftShoulderRoll": 0.85,
                  "leftElbow": -0.45},
    "look_clock": {"headYaw": 1.2, "headPitch": -0.3},
}
ITEMS = ("phone", "calculator", "paper")           # objects a student can hold (right hand)
