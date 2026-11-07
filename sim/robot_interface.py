"""Robot control behind one interface, so the PROCTA patrol logic can later run on the real G1.

    RobotInterface   - what the patrol / decision code may use (nothing Webots-specific)
    WebotsG1         - simulation: kinematic walking of the Unitree G1 model (Supervisor sets the
                       base pose along the path; legs and arms play a gait animation; the waist
                       yaw joint turns the upper body and the head camera towards a seat)
    UnitreeG1Real    - stub documenting how the same calls map to the Unitree SDK on hardware

All poses are in the hall frame of sim/hall_layout.py: x to the front, y to the students' left,
yaw = heading in radians (0 = facing the front of the hall).
"""

import math
from abc import ABC, abstractmethod

import settings

_R = settings.load("robot")
MAX_SPEED = _R["max_speed_mps"]    # m/s, walking speed limit (the real G1 walks up to ~2 m/s)
MAX_TURN = _R["max_turn_rps"]      # rad/s, heading change limit
MAX_BACK_SPEED = 0.4     # m/s, walking backwards
WAIST_YAW_LIMIT = 2.618  # rad, G1 waist_yaw_joint range (+-150 deg)
WAIST_YAW_SPEED = 1.2    # rad/s, torso turn speed used here
STAND_Z = 0.793          # pelvis height when standing (legs straight)


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


class RobotInterface(ABC):
    """Non-blocking commands; the controller calls step() once per control tick."""

    @abstractmethod
    def move_to(self, x, y, yaw, backward=False):
        """Walk to (x, y) and face yaw. Replaces the current goal. Straight line: path planning
        through the aisles is the caller's job (it sends one waypoint at a time). backward=True
        walks there backwards (slower), keeping the body facing away from the goal."""

    @abstractmethod
    def turn_torso(self, yaw):
        """Turn the upper body (and head camera) to yaw relative to the base heading."""

    @abstractmethod
    def stop(self):
        """Stop walking now (stand in place); the torso keeps its angle."""

    @abstractmethod
    def pose(self):
        """-> (x, y, yaw) of the base in the hall frame."""

    @abstractmethod
    def camera_frame(self):
        """-> latest head-camera image, numpy uint8 HxWx3 BGR (OpenCV order)."""

    @abstractmethod
    def time(self):
        """-> robot / simulation time in seconds."""

    # helpers with a default implementation
    def is_moving(self):
        return False

    def torso_yaw(self):
        return 0.0

    def tilt_camera(self, pitch):
        """Point the head camera down by pitch (rad), e.g. to look at a student's lap from beside the desk
        (real G1: lean the upper body forward). Default: fixed camera, no-op."""
        return None

    def step(self):
        """Advance one control tick. Returns False when the simulation / connection ends."""
        return True


class WebotsG1(RobotInterface):
    """Kinematic G1 in Webots. The controller must run with supervisor TRUE (it moves itself)."""

    LEG = ("hip_pitch", "knee", "ankle_pitch")
    ARM = ("shoulder_pitch", "elbow")

    def __init__(self, robot, camera_name="head_camera", camera_period_ms=None):
        import numpy as np  # noqa: F401  (fail early if the controller runs without numpy)
        self.robot = robot
        self.dt_ms = int(robot.getBasicTimeStep())
        self.dt = self.dt_ms / 1000.0
        self.node = robot.getSelf()
        self.trans = self.node.getField("translation")
        self.rot = self.node.getField("rotation")
        self.cam = robot.getDevice(camera_name)
        self.cam.enable(camera_period_ms or max(self.dt_ms, 64))
        self.motors = {}
        for side in ("left", "right"):
            for j in self.LEG + self.ARM:
                m = robot.getDevice(f"{side}_{j}_joint")
                if m is not None:
                    self.motors[f"{side}_{j}"] = m
        self.waist = robot.getDevice("waist_yaw_joint")
        x, y, _ = self.trans.getSFVec3f()
        ax, ay, az, ang = self.rot.getSFRotation()
        self._x, self._y, self._yaw = x, y, wrap(ang * (1 if az >= 0 else -1))
        self._goal = None
        self._backward = False
        self._torso_goal = self._torso = 0.0
        self._phase = 0.0
        self.distance_walked = 0.0
        self._apply()

    # ---- RobotInterface
    def move_to(self, x, y, yaw, backward=False):
        self._goal = (float(x), float(y), wrap(float(yaw)))
        self._backward = bool(backward)

    def turn_torso(self, yaw):
        self._torso_goal = max(-WAIST_YAW_LIMIT, min(WAIST_YAW_LIMIT, wrap(float(yaw))))

    def stop(self):
        self._goal = None

    def pose(self):
        return self._x, self._y, self._yaw

    def camera_frame(self):
        import numpy as np
        buf = self.cam.getImage()
        if not buf:
            return None
        h, w = self.cam.getHeight(), self.cam.getWidth()
        return np.frombuffer(buf, np.uint8).reshape(h, w, 4)[:, :, :3].copy()

    def time(self):
        return self.robot.getTime()

    def teleport(self, x, y, yaw):
        """Simulation only: place the robot (start position of a scripted demo)."""
        self._x, self._y, self._yaw, self._goal = float(x), float(y), wrap(float(yaw)), None
        self._apply()

    def is_moving(self):
        return self._goal is not None

    def torso_yaw(self):
        return self._torso

    def tilt_camera(self, pitch):
        pitch = round(float(pitch), 3)
        if pitch != getattr(self, "_pitch", None):
            self.node.getField("cameraRotation").setSFRotation([0, 1, 0, pitch])
            self._pitch = pitch

    def camera_pose(self):
        """-> (position xyz, 3x3 rotation row-major) of the head camera in the world (Supervisor)."""
        n = self.robot.getFromDevice(self.cam._tag)
        return n.getPosition(), n.getOrientation()

    def step(self):
        walking = self._advance_base()
        dtor = self._torso_goal - self._torso
        self._torso += max(-WAIST_YAW_SPEED * self.dt, min(WAIST_YAW_SPEED * self.dt, dtor))
        self._animate(walking)
        self._apply()
        return self.robot.step(self.dt_ms) != -1

    # ---- kinematics
    def _advance_base(self):
        if self._goal is None:
            return False
        gx, gy, gyaw = self._goal
        dx, dy = gx - self._x, gy - self._y
        dist = math.hypot(dx, dy)
        if dist > 0.02:
            heading = math.atan2(dy, dx)
            face = wrap(heading + math.pi) if self._backward else heading
            err = wrap(face - self._yaw)
            self._yaw = wrap(self._yaw + max(-MAX_TURN * self.dt, min(MAX_TURN * self.dt, err)))
            if abs(err) < 0.35:                          # walk once roughly facing the goal (or away from it)
                vmax = MAX_BACK_SPEED if self._backward else MAX_SPEED
                step = min(dist, vmax * self.dt * (1 - abs(err) / 0.35 * 0.6))
                self._x += step * math.cos(heading)
                self._y += step * math.sin(heading)
                self.distance_walked += step
                return True
            return True                                  # turning on the spot also animates the legs
        err = wrap(gyaw - self._yaw)
        if abs(err) > 0.01:
            self._yaw = wrap(self._yaw + max(-MAX_TURN * self.dt, min(MAX_TURN * self.dt, err)))
            return True
        self._x, self._y, self._goal = gx, gy, None
        return False

    def _animate(self, walking):
        """Simple gait: hips/knees swing in anti-phase, arms counter-swing. Settles when standing."""
        if walking:
            self._phase += 2 * math.pi * 1.6 * self.dt   # ~1.6 steps per second per leg
            amp = 1.0
        else:
            amp = 0.0
            self._phase = 0.0
        s = math.sin(self._phase)
        pose = {"left_hip_pitch": -0.35 * s * amp, "right_hip_pitch": 0.35 * s * amp,
                "left_knee": 0.55 * max(0.0, s) * amp + 0.05, "right_knee": 0.55 * max(0.0, -s) * amp + 0.05,
                "left_ankle_pitch": -0.25 * max(0.0, s) * amp, "right_ankle_pitch": -0.25 * max(0.0, -s) * amp,
                "left_shoulder_pitch": 0.25 * s * amp + 0.1, "right_shoulder_pitch": -0.25 * s * amp + 0.1,
                "left_elbow": 0.6, "right_elbow": 0.6}
        for k, a in pose.items():
            if k in self.motors:
                self.motors[k].setPosition(a)
        if self.waist is not None:
            self.waist.setPosition(self._torso)
        self._bob = 0.012 * abs(math.sin(self._phase)) * amp

    def _apply(self):
        z = STAND_Z - getattr(self, "_bob", 0.0) - 0.004
        self.trans.setSFVec3f([self._x, self._y, z])
        self.rot.setSFRotation([0, 0, 1, self._yaw])


class UnitreeG1Real(RobotInterface):
    """Not implemented - documents the mapping for a later physical integration.

    Locomotion (unitree_sdk2, high-level sport/loco client; or unitree_ros2 topics):
      move_to(x, y, yaw, backward) -> a pose controller on the robot's odometry (or a SLAM pose in the hall
                             map) sends LocoClient.Move(vx, vy, vyaw) at ~20 Hz with |v| <= 0.6 m/s,
                             |vyaw| <= 0.9 rad/s, stopping at the goal; obstacles via the MID-360
                             LiDAR / D435 depth (not needed in the kinematic simulation).
      stop()              -> LocoClient.StopMove() (stand, keep balance).
      pose()              -> odometry / localisation estimate (x, y, yaw) in the hall frame
                             (needs one-time registration of the hall map: seat zones are defined there).
    Upper body:
      turn_torso(yaw)     -> waist_yaw_joint through the arm/upper-body low-level interface
                             (unitree_sdk2 "arm_sdk" topic, which can command waist + arms while the
                             locomotion controller balances), rate-limited, within +-2.6 rad.
    Perception:
      camera_frame()      -> RealSense D435 RGB stream in the head (pyrealsense2 or the ROS 2
                             realsense node); calibrate intrinsics + head-to-torso extrinsics once.
      time()              -> robot clock (ROS time / time.monotonic()).
    Safety (must exist before any test with people): keep >= 1 m from students (same rule as in
    simulation), emergency stop on the remote, low speed, invigilator in the loop.
    """

    def __init__(self, *a, **k):
        raise NotImplementedError("Physical G1 integration is not part of the simulation study; "
                                  "see the class docstring for the SDK mapping.")

    def move_to(self, x, y, yaw):  # pragma: no cover
        raise NotImplementedError

    def turn_torso(self, yaw):  # pragma: no cover
        raise NotImplementedError

    def stop(self):  # pragma: no cover
        raise NotImplementedError

    def pose(self):  # pragma: no cover
        raise NotImplementedError

    def camera_frame(self):  # pragma: no cover
        raise NotImplementedError

    def time(self):  # pragma: no cover
        raise NotImplementedError
