"""Generate sim/worlds/exam_hall.wbt from sim/hall_layout.py.

  python sim/tools/build_world.py [--rigid-students]

The hall is generated rather than hand-written so seat positions, aisles and observation
points have a single source (hall_layout.py) shared with the controllers and the evaluation.
"""

import argparse
import math
import random
import sys
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM))
import hall_layout as H  # noqa: E402
from geometry import look_at, yaw_pitch_axis_angle  # noqa: E402

R25 = "https://raw.githubusercontent.com/cyberbotics/webots/R2025a/projects"
EXTERN = [f"{R25}/objects/floors/protos/Floor.proto",
          f"{R25}/appearances/protos/Roughcast.proto",
          f"{R25}/objects/apartment_structure/protos/Wall.proto",
          f"{R25}/objects/apartment_structure/protos/Window.proto",
          f"{R25}/objects/apartment_structure/protos/Door.proto",
          f"{R25}/objects/apartment_structure/protos/Ceiling.proto",
          f"{R25}/objects/tables/protos/Table.proto",
          f"{R25}/objects/tables/protos/Desk.proto",
          f"{R25}/objects/chairs/protos/WoodenChair.proto",
          f"{R25}/objects/chairs/protos/OfficeChair.proto",
          f"{R25}/objects/school_furniture/protos/Clock.proto",
          f"{R25}/objects/school_furniture/protos/Blackboard.proto",
          f"{R25}/objects/cabinet/protos/Cabinet.proto",
          f"{R25}/humans/pedestrian/protos/Pedestrian.proto",
          "../protos/SeatedStudent.proto",
          "../protos/G1.proto"]

SHIRTS = [(0.15, 0.25, 0.55), (0.55, 0.12, 0.12), (0.2, 0.45, 0.25), (0.85, 0.85, 0.82), (0.12, 0.12, 0.14),
          (0.65, 0.5, 0.25), (0.35, 0.2, 0.45), (0.25, 0.55, 0.6), (0.75, 0.4, 0.45), (0.45, 0.45, 0.48)]
PANTS = [(0.12, 0.14, 0.25), (0.1, 0.1, 0.1), (0.3, 0.28, 0.25), (0.2, 0.25, 0.4), (0.35, 0.3, 0.2)]
HAIRS = [(0.08, 0.06, 0.04), (0.2, 0.12, 0.06), (0.45, 0.3, 0.15), (0.05, 0.05, 0.05), (0.6, 0.45, 0.25)]
SKINS = [(1.0, 0.8, 0.7), (0.92, 0.7, 0.55), (0.75, 0.52, 0.38), (0.55, 0.37, 0.25), (0.4, 0.27, 0.18)]
# what students wear to an exam (share of the class), and realistic garment colours: dark, denim, earth tones
OUTFITS = [("hoodie", 0.32), ("tshirt", 0.28), ("jacket", 0.2), ("sweater", 0.2)]
OUTERS = [(0.1, 0.1, 0.11), (0.22, 0.24, 0.27), (0.13, 0.17, 0.3), (0.42, 0.42, 0.44), (0.35, 0.12, 0.12),
          (0.25, 0.3, 0.2), (0.55, 0.48, 0.38), (0.18, 0.28, 0.45), (0.62, 0.62, 0.6), (0.3, 0.2, 0.13),
          (0.5, 0.18, 0.25), (0.15, 0.3, 0.32)]
HAIRSTYLES = [("short", 0.4), ("long", 0.25), ("bun", 0.1), ("cap", 0.08), ("buzz", 0.17)]


def pick(rng, weighted):
    r, acc = rng.random(), 0.0
    for k, w in weighted:
        acc += w
        if r < acc:
            return k
    return weighted[-1][0]


def v(*a):
    return " ".join(f"{x:.4g}" for x in a)


def walls():
    t, h = 0.2, H.HALL_Z
    out = []
    # front wall (board + door) and back wall (door)
    for x, door_y, nm in ((H.X_MAX + t / 2, H.Y_MIN + 1.2, "front"), (H.X_MIN - t / 2, H.Y_MAX - 1.5, "back")):
        segs = [(H.Y_MIN, door_y - 0.5), (door_y + 0.5, H.Y_MAX)]
        for i, (a, b) in enumerate(segs):
            out.append(f'Wall {{ translation {v(x, (a + b) / 2, 0)} name "{nm} wall {i}" size {v(t, b - a, h)} }}')
        out.append(f'Door {{ translation {v(x, door_y, 0)} name "{nm} door" size {v(t, 1.0, h)} canBeOpen FALSE }}')
    # left side wall (+y): plain, holds the clock
    out.append(f'Wall {{ translation {v(0, H.Y_MAX + t / 2, 0)} rotation 0 0 1 1.5708 name "left wall" '
               f'size {v(t, H.HALL_X + 2 * t, h)} }}')
    # right side wall (-y): 6 windows evenly spaced
    n_win, win_w = 6, 2.2
    length = H.HALL_X + 2 * t
    pier = (length - n_win * win_w) / (n_win + 1)
    x, i = H.X_MIN - t, 0
    for k in range(2 * n_win + 1):
        kind, w = ("wall", pier) if k % 2 == 0 else ("window", win_w)
        cx = x + w / 2
        if kind == "wall":
            out.append(f'Wall {{ translation {v(cx, H.Y_MIN - t / 2, 0)} rotation 0 0 1 1.5708 name "right wall {i}" '
                       f'size {v(t, w, h)} }}')
        else:
            out.append(f'Window {{ translation {v(cx, H.Y_MIN - t / 2, 0)} rotation 0 0 1 1.5708 name "window {i}" '
                       f'size {v(t, w, h)} bottomWallHeight 0.9 windowHeight 1.9 }}')
        x += w
        i += 1
    out.append(f'Ceiling {{ translation {v(0, 0, h)} size {v(H.HALL_X + 0.4, H.HALL_Y + 0.4)} }}')
    return out


def lights():
    out = ['DEF MAIN_LIGHT DirectionalLight { direction 0.25 -0.35 -1 intensity 1.6 castShadows FALSE }']
    i = 0
    for x in (-6.0, -2.0, 2.0, 6.0):
        for y in (-4.8, 0.0, 4.8):
            out.append(f'DEF LAMP_{i} PointLight {{ location {v(x, y, H.HALL_Z - 0.25)} intensity 1.6 '
                       f'attenuation 0 0 0.10 radius 10 castShadows FALSE }}')
            out.append(f'Solid {{ translation {v(x, y, H.HALL_Z - 0.03)} name "lamp {i}" children [ Shape {{ '
                       f'appearance PBRAppearance {{ baseColor 1 1 1 emissiveColor 1 1 0.95 emissiveIntensity 1.5 }} '
                       f'geometry Box {{ size 1.2 0.3 0.04 }} }} ] }}')
            i += 1
    return out


DESK_TOP = "PBRAppearance { baseColor 0.93 0.93 0.92 roughness 0.6 metalness 0 }"     # white table top
DESK_LEGS = "PBRAppearance { baseColor 0.05 0.05 0.05 roughness 0.5 metalness 0.2 }"   # black legs, frame, front panel
DESK_COLOURS = {"pencil_case": (0.15, 0.3, 0.7), "ruler": (0.85, 0.85, 0.6), "eraser": (0.9, 0.9, 0.92),
                "bottle": (0.55, 0.75, 0.9), "calculator": (0.18, 0.18, 0.2)}


def furniture(rng, rigid):
    out = []
    import random
    rng_look = random.Random("student-looks")      # own stream: the v3 colours stay the same
    items = H.desk_items()                     # objects on the desks (the sensor may mistake them for a phone)
    for seat in H.all_seat_ids():
        dx, dy = H.desk_xy(seat)
        sx, sy = H.student_xy(seat)
        out.append(f'Table {{ translation {v(dx, dy, 0)} name "desk {seat}" size {v(H.DESK_D, H.DESK_W, H.DESK_H)} '
                   f'feetSize 0.04 0.04 frameThickness 0.03 trayAppearance {DESK_TOP} legAppearance {DESK_LEGS} }}')
        ph = H.DESK_H - 0.03 - H.PANEL_LOW                    # front panel (optional, H.FRONT_PANELS)
        if H.FRONT_PANELS:
            out.append(f'Solid {{ translation {v(dx + H.DESK_D / 2 - 0.01, dy, H.PANEL_LOW + ph / 2)} name "panel {seat}" '
                       f'children [ Shape {{ appearance {DESK_LEGS} '
                       f'geometry Box {{ size 0.015 {H.DESK_W - 0.04} {ph} }} }} ] }}')
        out.append(f'Solid {{ translation {v(dx - 0.02, dy + 0.05 * rng.uniform(-1, 1), H.DESK_H + 0.001)} '
                   f'rotation 0 0 1 {rng.uniform(-0.12, 0.12):.3f} name "exam sheet {seat}" children [ Shape {{ '
                   f'appearance PBRAppearance {{ baseColor 0.97 0.97 0.95 roughness 0.9 metalness 0 }} '
                   f'geometry Box {{ size 0.297 0.21 0.001 }} }} ] }}')
        for model, ox, oy, yaw in items.get(seat, []):        # pencil case, ruler, eraser, bottle, calculator
            L, W, Hh = H.DESK_OBJECTS[model]
            col = DESK_COLOURS[model]
            geom = (f'Cylinder {{ height {Hh} radius {L / 2} }}' if model == "bottle"
                    else f'Box {{ size {L} {W} {Hh} }}')
            out.append(f'Solid {{ translation {v(dx + ox, dy + oy, H.DESK_H + Hh / 2 + 0.001)} rotation 0 0 1 {yaw} '
                       f'name "{model} {seat}" model "{model}" recognitionColors [ {v(*col)} ] children [ Shape {{ '
                       f'appearance PBRAppearance {{ baseColor {v(*col)} roughness 0.6 metalness 0 }} '
                       f'geometry {geom} }} ] }}')
        out.append(f'WoodenChair {{ translation {v(sx - 0.05, sy, 0)} rotation 0 0 1 0 name "chair {seat}" }}')
        if rigid:
            continue
        shirt, pants, skin, hair = rng.choice(SHIRTS), rng.choice(PANTS), rng.choice(SKINS), rng.choice(HAIRS)
        outfit, style = pick(rng_look, OUTFITS), pick(rng_look, HAIRSTYLES)
        outer, glasses = rng_look.choice(OUTERS), rng_look.random() < 0.3
        out.append(f'DEF S_{seat} SeatedStudent {{ translation {v(sx, sy, H.SEAT_H + 0.30)} name "student_{seat}" '
                   f'shirtColor {v(*shirt)} pantsColor {v(*pants)} skinColor {v(*skin)} hairColor {v(*hair)} '
                   f'outfit "{outfit}" outerColor {v(*outer)} hairStyle "{style}" '
                   f'glasses {"TRUE" if glasses else "FALSE"} }}')
    # invigilator: desk + chair at the front, the invigilator standing beside it
    ix, iy = H.INVIGILATOR_DESK
    out.append(f'Desk {{ translation {v(ix, iy, 0)} rotation 0 0 1 1.5708 name "invigilator desk" }}')
    out.append(f'OfficeChair {{ translation {v(ix + 0.6, iy, 0)} rotation 0 0 1 3.1416 name "invigilator chair" }}')
    out.append(f'DEF INVIGILATOR Pedestrian {{ translation {v(ix + 0.6, iy - 1.0, 1.27)} rotation 0 0 1 3.1416 '
               f'name "invigilator" controller "<none>" controllerArgs ["animated"] '
               f'shirtColor 0.85 0.85 0.85 pantsColor 0.15 0.15 0.18 bodySlot [ Solid {{ translation 0.13 -0.1 0.12 '
               f'name "staff badge" model "invigilator" recognitionColors [ 0 0.4 1 ] children [ Shape {{ '
               f'appearance PBRAppearance {{ baseColor 0.1 0.35 0.9 roughness 0.5 metalness 0 }} '
               f'geometry Box {{ size 0.01 0.07 0.1 }} }} ] }} ] }}')
    out.append(f'Blackboard {{ translation {v(H.X_MAX - 0.02, 1.0, 1.0)} rotation 0 0 1 3.1416 name "board" }}')
    cx, cy, cz = H.CLOCK_POS
    out.append(f'Clock {{ translation {v(cx, cy, cz)} rotation 0 0 1 -1.5708 name "wall clock" }}')
    out.append(f'Cabinet {{ translation {v(H.X_MIN + 0.25, -3.5, 0)} name "cabinet" }}')
    return out


def robots():
    sx, sy, syaw = H.ROBOT_START
    import settings
    rc = settings.load("robot")
    out = [f'DEF G1 G1 {{ translation {v(sx, sy, 0.793)} rotation 0 0 1 {syaw:.4f} controller "g1_patrol" '
           f'cameraRotation 0 1 0 {rc["camera_pitch_rad"]} cameraFieldOfView {rc["camera_fov_rad"]} '
           f'cameraWidth {rc["camera_width"]} cameraHeight {rc["camera_height"]} '
           f'cameraRecognition Recognition {{ maxRange 14 maxObjects 400 occlusion 2 frameThickness 0 }} '
           f'bodySlot [ Display {{ name "hud" width 960 height 540 }} Display {{ name "map" width 320 height 240 }} ] }}']
    c = H.STATIC_CAMERA
    px, py, pz = c["position"]
    out.append(f'DEF STATIC_CAM Robot {{ translation {v(px, py, pz)} rotation {v(*yaw_pitch_axis_angle(c["yaw"], c["pitch"]))} '
               f'name "static camera" controller "static_camera" supervisor TRUE children [ '
               f'Shape {{ appearance PBRAppearance {{ baseColor 0.1 0.1 0.1 }} geometry Box {{ size 0.12 0.1 0.08 }} }} '
               f'Camera {{ name "camera" fieldOfView {c["fov"]} width {c["width"]} height {c["height"]} far 30 '
               f'recognition Recognition {{ maxRange 20 maxObjects 400 occlusion 2 frameThickness 0 }} }} '
               f'Display {{ name "hud" width {c["width"]} height {c["height"]} }} ] }}')
    out.append('DEF DIRECTOR Robot { translation -8.5 -7.3 3.3 name "director" controller "hall_director" '
               'supervisor TRUE children [ Camera { name "photo" fieldOfView 1.0 width 1280 height 720 far 40 } ] }')
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rigid-students", action="store_true", help="no students (performance baseline)")
    ap.add_argument("--seed", type=int, default=None, help="clothing colours (default: hall.json)")
    ap.add_argument("--out", default=str(SIM / "worlds/exam_hall.wbt"))
    args = ap.parse_args()
    import settings
    rng = random.Random(args.seed if args.seed is not None else settings.load("hall")["seed_for_clothes"])
    eye, tgt = (-8.5, -7.3, 3.3), (2.5, 0.5, 0.4)
    lines = ["#VRML_SIM R2025a utf8", ""] + [f'EXTERNPROTO "{p}"' for p in EXTERN] + [""]
    lines += ['WorldInfo { info [ "PROCTA exam hall: 30 students, Unitree G1 patrol robot, static front camera" ] '
              'title "PROCTA exam hall" basicTimeStep 32 FPS 30 }',
              f'DEF VIEW Viewpoint {{ orientation {v(*look_at(eye, tgt))} position {v(*eye)} near 0.1 }}',
              'Background { skyColor [ 0.78 0.82 0.86 ] luminosity 0.6 }',
              f'Floor {{ size {v(H.HALL_X + 0.4, H.HALL_Y + 0.4)} tileSize 1 1 '
              'appearance PBRAppearance { baseColor 0.55 0.56 0.58 roughness 0.85 metalness 0 } }']
    lines += walls() + lights() + furniture(rng, args.rigid_students) + robots()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
