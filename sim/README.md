# PROCTA in Webots: G1 patrol robot in a simulated exam hall

A Unitree G1 humanoid patrols an exam hall with 30 students, detects observable behaviour,
reacts to uncertainty and logs evidence for a human invigilator. The decision code reuses
the PROCTA pipeline (`procta/temporal.py`, `events.py`, `evaluation.py`, `alert_log.py`,
`scripts/dashboard.py`). Status: **Phase 1 done** (hall, robot, students, perception feasibility).

## Setup (once, Windows / PowerShell)

```powershell
cd "C:\Users\Ar\Downloads\procta_repo (1)\procta"
.\.venv\Scripts\Activate.ps1
python sim\tools\fetch_g1.py          # official G1 URDF + meshes (pinned commit) -> sim\protos\G1.proto
python sim\tools\build_world.py       # -> sim\worlds\exam_hall.wbt (already in the repo)
```
Webots R2025a must be installed. The first start downloads the Webots furniture / human
protos (internet needed once, then cached).

## Run

```powershell
powershell -ExecutionPolicy Bypass -File sim\run_webots.ps1          # GUI
powershell -ExecutionPolicy Bypass -File sim\run_webots.ps1 -Batch   # fast, minimised
python sim\tools\feasibility.py                                      # YOLO on the saved frames
```
`run_webots.ps1` puts the repo venv first on PATH, so Webots starts the Python controllers
with numpy / OpenCV / ultralytics. Controllers read `sim/run_config.json` (optional; defaults
in `sim/simcfg.py`) and log to `results/sim_phase1/logs/`.

## Files

| file | what |
|---|---|
| `hall_layout.py` | single source of the hall geometry: seats R1S1..R5S6, aisles, observation points, static camera, student poses |
| `tools/build_world.py` | generates `worlds/exam_hall.wbt` from the layout |
| `protos/SeatedStudent.proto` | seated student (Webots Pedestrian meshes) with head yaw/pitch, shoulder pitch/roll, elbows, face, hair, phone / calculator / paper in the right hand |
| `protos/G1.proto` | Unitree G1 29-DoF rev 1.0, converted with urdf2webots by `tools/build_g1_proto.py`: kinematic (no physics), head RGB camera at the D435 mount |
| `robot_interface.py` | `RobotInterface` (move_to, turn_torso, stop, pose, camera_frame, time), `WebotsG1`, stub `UnitreeG1Real` with the SDK mapping |
| `controllers/g1_patrol` | robot controller (Phase 1: walk to 3 aisle positions, save camera frames + exact camera pose) |
| `controllers/hall_director` | Supervisor: student poses, speed measurement, screenshots |
| `controllers/static_camera` | front-wall baseline camera |
| `controllers/pose_test`, `worlds/pose_test.wbt` | one student, every pose photographed (tuning aid) |
| `tools/feasibility.py` | runs YOLOv8n-pose and the PROCTA phone detectors on the saved frames, per row / distance |

## Hall frame and conventions

x towards the front (board, invigilator), y to the students' left, z up; hall x in [-8, 8],
y in [-6, 6], ceiling 3.2 m. Students face +x. Row 1 is at the front; S1 is the seat with
the largest y. Seats come in pairs (S1+S2, S3+S4, S5+S6); paper is passed within a pair.
Inner aisles 1.6 m wide (desk edges 0.8 m from the aisle centre), side aisles ~2 m, front
cross-aisle and a 4 m back area. Every observation point keeps the robot >= 1.37 m from the
nearest student (rule: never closer than 1 m).

## Robot model

* Official model: `unitreerobotics/unitree_ros`, `robots/g1_description/g1_29dof_rev_1_0.urdf`
  (BSD-3-Clause, see `robots/g1/LICENSE`). Webots R2025a does not ship a G1.
* Moved kinematically: a Supervisor sets the base pose (max 0.6 m/s, max 0.9 rad/s turn,
  turn-then-walk), legs and arms play a simple gait, `waist_yaw_joint` turns the upper body and
  camera (+-150 deg). Pelvis height 0.793 m (straight legs, from the URDF).
* Head camera: position of the real RealSense D435 mount (torso + [0.058, 0.018, 0.430] m,
  1.27 m above the floor), 960x540, 69 deg horizontal FOV. **Deviation:** the real D435 is
  pitched 47.6 deg down (for walking); here it is pitched 0.12 rad (7 deg) down so seated
  students at 2-9 m fill the image. On the real robot this needs a second camera or a head mount.

## Phase 1 results (GTX 1650 Ti, Webots R2025a, fast mode)

Speed with the G1 head camera (960x540, 15 Hz) and the static camera (1280x720, 15 Hz)
rendering: **4.3x real time without students, 1.45x with all 30 students** (`results/sim_phase1/perf_*.json`).
The detailed models are fast enough for every student, so no lighter stand-ins are needed;
the main cost is the Supervisor updating student joints from Python.

Perception on rendered frames (`results/sim_phase1/feasibility.md`):

| check | result |
|---|---|
| persons (YOLOv8n-pose, 1280 px) | 50-76 % of visible students at every distance from 0 to 12 m; static camera 21/30 |
| face keypoints (nose + both eyes) | 33-55 %, only when the face is towards the camera (none from the back aisle) |
| head yaw | usable from the front: turned heads +0.28 / +0.35 vs +0.04 for writing students (static camera); from behind not measurable |
| phone, YOLOv8n COCO | never detected in the hall frames; close-up test max 0.16 (3 m, side view) |
| phone, YOLO-World + CLIP | hall frames: none; close-up test 0.37-0.48 from the side at 3-5 m, never from the front; the simulated **calculator is called "cell phone" (0.61-0.70)** |

Conclusion: real detectors trained on photos find the simulated students but not the
simulated phones (sim-to-real gap; the low-poly students are also often scored "teddy bear").
Phase 2 therefore implements both perception modes behind the same signals: `yolo` (real
pipeline, kept as a demonstrator) and `sim_sensor` (Webots Recognition + noise model), which
the decision-making experiments will use.

## Component status

| component | status |
|---|---|
| exam hall, 30 students with 9 poses, invigilator, static camera | implemented & tested in simulation |
| G1 model, kinematic walking, torso turn, head camera | simulation only (kinematic; no balance / contact) |
| `RobotInterface` / `WebotsG1` | implemented & unit-tested (fake Supervisor) |
| `UnitreeG1Real` | stub: needs the physical robot (unitree_sdk2 loco + arm_sdk, D435, localisation) |
