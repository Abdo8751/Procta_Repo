"""Build sim/protos/G1.proto from the official Unitree G1 URDF (unitree_ros, BSD-3).

  python sim/tools/build_g1_proto.py

Source: unitreerobotics/unitree_ros robots/g1_description/g1_29dof_rev_1_0.urdf + meshes
(downloaded to sim/robots/g1/). urdf2webots converts it; this script then
  * removes physics and collision shapes: the robot is moved KINEMATICALLY by a Supervisor
    (base pose along the path, joints for the walking animation), so it must not fall or collide
  * points the mesh urls at sim/robots/g1/meshes and gives the links the G1 colours
  * adds the head RGB camera at the real D435 mount (torso_link + [0.0576, 0.0175, 0.4299],
    ~1.27 m above the floor when standing); its pitch is a field (the real D435 is pitched
    47.6 deg down for walking - for observing seated students a smaller pitch is used)
  * exposes translation / rotation / name / controller / supervisor / camera fields and slots
"""

import re
import sys
from pathlib import Path

from urdf2webots.importer import convertUrdfFile

SIM = Path(__file__).resolve().parents[1]
URDF = SIM / "robots/g1/g1_29dof_rev_1_0.urdf"
OUT = SIM / "protos/G1.proto"

CAMERA = """
                        Pose {
                          translation 0.0576235 0.01753 0.42987
                          rotation IS cameraRotation
                          children [
                            Camera {
                              name "head_camera"
                              fieldOfView IS cameraFieldOfView
                              width IS cameraWidth
                              height IS cameraHeight
                              near 0.05
                              far 30
                              recognition IS cameraRecognition
                            }
                          ]
                        }
                        Group {
                          children IS headSlot
                        }"""

HEADER = """#VRML_SIM R2025a utf8
# license: BSD-3-Clause (Unitree Robotics, unitree_ros); conversion by sim/tools/build_g1_proto.py
# Unitree G1 humanoid (29 DoF, rev 1.0), kinematic: no physics, moved by a Supervisor.
# Generated - do not edit by hand.

PROTO G1 [
  field SFVec3f    translation        0 0 0.793
  field SFRotation rotation           0 0 1 0
  field SFString   name               "G1"
  field SFString   controller         "<extern>"
  field MFString   controllerArgs     []
  field SFBool     supervisor         TRUE
  field SFRotation cameraRotation     0 1 0 0.12     # pitch down (rad) of the head camera
  field SFFloat    cameraFieldOfView  1.204          # D435 RGB: 69 deg horizontal
  field SFInt32    cameraWidth        960
  field SFInt32    cameraHeight       540
  field SFNode     cameraRecognition  NULL
  field MFNode     headSlot           []             # extra devices on the torso
  field MFNode     bodySlot           []             # extra devices on the pelvis (e.g. Display)
]
{
"""


def strip_block(s, key):
    """Remove every `key {...}` block (brace-matched) and every `key USE x` line."""
    s = re.sub(rf"\n[ \t]*{key} USE \S+", "", s)
    while True:
        m = re.search(rf"\n[ \t]*{key} [^\n{{]*\{{", s)
        if not m:
            return s
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(s[i], 0)
            i += 1
        s = s[:m.start()] + s[i:]


def main():
    robot = convertUrdfFile(input=str(URDF), robotName="G1", boxCollision=True)
    if not robot or not robot.lstrip().startswith("Robot"):
        sys.exit("urdf2webots returned no robot")
    s = strip_block(robot, "physics")
    s = strip_block(s, "boundingObject")
    s = s.replace("\\", "/").replace('url "meshes/', 'url "../robots/g1/meshes/')
    s = re.sub(r"(DEF dark PBRAppearance \{\s*baseColor) [\d. ]+", r"\1 0.16 0.17 0.19", s)
    s = re.sub(r"(DEF white PBRAppearance \{\s*baseColor) [\d. ]+", r"\1 0.82 0.83 0.85", s)
    s = re.sub(r"Robot \{\n  translation 0 0 0\n  rotation 0 0 1 0\n  children \[",
               "Robot {\n  translation IS translation\n  rotation IS rotation\n  children [\n"
               "    Group {\n      children IS bodySlot\n    }", s, count=1)
    s = s.replace('  name "G1"\n  controller "<extern>"\n}',
                  '  name IS name\n  controller IS controller\n  controllerArgs IS controllerArgs\n'
                  '  supervisor IS supervisor\n}')
    torso = re.search(r"\n([ \t]*)geometry DEF torso_link_rev_1_0 Mesh \{\n[^\n]*\n[ \t]*\}\n[ \t]*\}", s)
    if not torso:
        sys.exit("torso shape not found")
    s = s[:torso.end()] + CAMERA + s[torso.end():]
    for need in ("IS translation", "IS supervisor", "head_camera", "waist_yaw_joint"):
        assert need in s, need
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(HEADER + s.rstrip() + "\n}\n", encoding="utf-8", newline="\n")
    print(f"-> {OUT}  ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
