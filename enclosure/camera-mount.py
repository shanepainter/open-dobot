#!/usr/bin/env python3
"""Pi Camera 3 Wide — T-bar gripper mount.

Locking bar + cylindrical rod + solid arm + camera platform.
Insert bar through rect hole, rotate 90°, bar catches behind wall,
full-width beam stops against front face — no screw needed.
Camera faces BACK toward the gripper/mount and downward at 60°.

Arm is a single pentagon cross-section — no weak edge joints.

Run: freecad camera-mount.py
"""

import math
import FreeCAD as App
import Part

# ── Gripper Mount (measured) ─────────────────────────────
grip_w = 13.9
grip_screw_d = 3.0
grip_screw_from_top = 2.5
grip_rect_w = 11.0
grip_rect_h = 20.0
grip_top_to_rect_bottom = 35.0
grip_total_h = 135.0
grip_mount_t = 5.0           # wall thickness — ADJUST

# ── Pi Camera Module 3 Wide ─────────────────────────────
cam_pcb_w = 25.0
cam_pcb_d = 24.0
cam_hole_h_spacing = 21.0
cam_hole_v_spacing = 12.5
cam_lens_d = 7.0
cam_lens_h = 12.4
cam_pcb_t = 1.0

# ── Design ──────────────────────────────────────────────
wall = 2.0
tilt_deg = 60.0
fit_clear = 0.4
arm_reach = 28.0             # beam length from mount face
cam_fwd = 15.0               # camera wedge extension

# ── Derived ─────────────────────────────────────────────
tilt_rad = math.radians(tilt_deg)
cam_drop = cam_fwd * math.tan(tilt_rad)
arm_w = cam_pcb_w + 2 * wall + 2   # 31mm (camera platform width)

rect_top_from_top = grip_top_to_rect_bottom - grip_rect_h
screw_z = grip_rect_h / 2 + rect_top_from_top - grip_screw_from_top  # +22.5

bar_long = grip_rect_h - fit_clear     # 19.6mm (catches after 90°)
bar_short = grip_rect_w - fit_clear    # 10.6mm (fits through 11mm)
rod_dia = bar_short                    # 10.6mm
bar_thick = 3.0

beam_w = arm_w                         # full width — acts as stop against mount face
beam_thick = bar_short                   # match bar Z height for flat print bed
wz_top = -beam_thick / 2              # -3mm (beam bottom = wedge top)

# Camera face: hypotenuse faces TOWARD mount (+Y) and DOWN (-Z)
face_normal = App.Vector(0, math.sin(tilt_rad), -math.cos(tilt_rad))
face_up = App.Vector(0, math.cos(tilt_rad), math.sin(tilt_rad))
face_center = App.Vector(0,
                         -(arm_reach + cam_fwd / 2),
                         wz_top - cam_drop / 2)

cam_holes = [
    (-cam_hole_h_spacing / 2, -cam_hole_v_spacing / 2),
    ( cam_hole_h_spacing / 2, -cam_hole_v_spacing / 2),
    (-cam_hole_h_spacing / 2,  cam_hole_v_spacing / 2),
    ( cam_hole_h_spacing / 2,  cam_hole_v_spacing / 2),
]


def set_view(obj, color=None, transparency=None, visible=None):
    vo = getattr(obj, "ViewObject", None)
    if vo is None:
        return
    if color is not None:
        try: vo.ShapeColor = color
        except Exception: pass
    if transparency is not None:
        try: vo.Transparency = transparency
        except Exception: pass
    if visible is not None:
        try: vo.Visibility = visible
        except Exception: pass


# ── Build Mount ─────────────────────────────────────────

def build_mount():
    """T-bar: locking bar + rod + full-width pentagon arm + camera."""

    # ── 1. Locking bar (behind wall, in locked position) ──
    bar = Part.makeBox(bar_long, bar_thick, bar_short,
                       App.Vector(-bar_long / 2, grip_mount_t,
                                  -bar_short / 2))

    # ── 2. Rod (through hole + 2mm front extension for arm joint) ──
    rod = Part.makeCylinder(rod_dia / 2, grip_mount_t + 2,
                            App.Vector(0, -2, 0),
                            App.Vector(0, 1, 0))

    # ── 3. Arm (pentagon cross-section, full camera-platform width) ──
    # Pentagon: beam top → far end top → far end bottom → beam end
    #           bottom → rod bottom. One solid piece, no edge joints.
    far_y = -(arm_reach + cam_fwd)
    pts = [
        App.Vector(-beam_w / 2, 0, beam_thick / 2),           # 1: rod, top
        App.Vector(-beam_w / 2, far_y, beam_thick / 2),       # 2: far end, top
        App.Vector(-beam_w / 2, far_y, wz_top - cam_drop),    # 3: far end, bottom
        App.Vector(-beam_w / 2, -arm_reach, wz_top),          # 4: beam end, bottom
        App.Vector(-beam_w / 2, 0, -beam_thick / 2),          # 5: rod, bottom
        App.Vector(-beam_w / 2, 0, beam_thick / 2),           # close
    ]
    wire = Part.makePolygon(pts)
    arm_narrow = Part.Face(Part.Wire(wire)).extrude(
        App.Vector(beam_w, 0, 0))

    # ── Fuse everything ──
    mount = bar.fuse(rod).fuse(arm_narrow)

    # ── Camera M2 standoffs on hypotenuse face ──
    standoff_h = 5.0
    for hx, hy in cam_holes:
        fu = App.Vector(face_up.x * hy, face_up.y * hy, face_up.z * hy)
        pos = face_center + App.Vector(hx, 0, 0) + fu
        post = Part.makeCylinder(2.2, standoff_h, pos, face_normal)
        pilot = Part.makeCylinder(0.8, standoff_h + 30,
                                  pos - face_normal * 25, face_normal)
        mount = mount.fuse(post)
        mount = mount.cut(pilot)

    return mount


# ── Ghost objects ───────────────────────────────────────

def build_ghost_camera():
    pcb = Part.makeBox(cam_pcb_w, cam_pcb_d, cam_pcb_t,
                       App.Vector(-cam_pcb_w / 2, -cam_pcb_d / 2, 0))
    lens = Part.makeCylinder(cam_lens_d / 2, cam_lens_h - cam_pcb_t,
                             App.Vector(0, -2.0, cam_pcb_t))
    return pcb.fuse(lens)


def build_ghost_gripper():
    z_top = grip_rect_h / 2 + rect_top_from_top
    z_bottom = z_top - grip_total_h
    stub = Part.makeBox(grip_w, grip_mount_t, grip_total_h,
                        App.Vector(-grip_w / 2, 0, z_bottom))
    hole = Part.makeBox(grip_rect_w, grip_mount_t + 2, grip_rect_h,
                        App.Vector(-grip_rect_w / 2, -1, -grip_rect_h / 2))
    screw = Part.makeCylinder(grip_screw_d / 2, grip_mount_t + 2,
                              App.Vector(0, -1, screw_z),
                              App.Vector(0, 1, 0))
    return stub.cut(hole).cut(screw)


# ── Document ────────────────────────────────────────────

doc = App.newDocument("CameraMount")

mount_obj = doc.addObject("Part::Feature", "Mount_Print")
mount_obj.Shape = build_mount()
set_view(mount_obj, color=(0.41, 0.41, 0.41))

# Assembly preview
asm = doc.addObject("App::DocumentObjectGroup", "Assembly_Preview")

mount_asm = doc.addObject("Part::Feature", "Mount_Asm")
mount_asm.Shape = build_mount()
set_view(mount_asm, color=(0.41, 0.41, 0.41))

grip_obj = doc.addObject("Part::Feature", "Gripper_Ghost")
grip_obj.Shape = build_ghost_gripper()
set_view(grip_obj, color=(0.7, 0.7, 0.7), transparency=70)

# Ghost camera on angled face
cam_ghost = build_ghost_camera()
# Rotate: camera +Z (lens direction) → face_normal direction
# face_normal = (0, sin60, -cos60). From +Z: rotate around X by -(90+tilt)
cam_ghost.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), -(90 + tilt_deg))
cam_ghost.translate(face_center + face_normal * 5.5)
cam_obj = doc.addObject("Part::Feature", "Camera_Ghost")
cam_obj.Shape = cam_ghost
set_view(cam_obj, color=(0.0, 0.6, 0.0), transparency=50)

asm.addObject(mount_asm)
asm.addObject(grip_obj)
asm.addObject(cam_obj)
set_view(asm, visible=False)

doc.recompute()

try:
    import FreeCADGui
    if FreeCADGui.ActiveDocument:
        FreeCADGui.ActiveDocument.ActiveView.fitAll()
except Exception:
    pass

tab_overhang = (bar_long - grip_rect_w) / 2
App.Console.PrintMessage("\n=== Pi Camera 3 Wide — T-Bar Gripper Mount ===\n")
App.Console.PrintMessage(f"Bar:     {bar_long:.1f} x {bar_short:.1f} x {bar_thick:.0f}mm "
                         f"({tab_overhang:.1f}mm catch per side)\n")
App.Console.PrintMessage(f"Rod:     {rod_dia:.1f}mm dia x {grip_mount_t:.0f}mm\n")
App.Console.PrintMessage(f"Arm:     pentagon cross-section, {beam_w:.0f}mm full width\n")
App.Console.PrintMessage(f"Camera:  faces toward mount + down at {tilt_deg:.0f}°, "
                         f"4x M2 standoffs\n")
App.Console.PrintMessage(f"Lock:    bar catches behind wall, beam stops against front face\n")
App.Console.PrintMessage("\nToggle 'Assembly_Preview' for assembled view.\n")

import os
stl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stl")
os.makedirs(stl_dir, exist_ok=True)
path = os.path.join(stl_dir, "camera-mount.stl")
build_mount().exportStl(path)
App.Console.PrintMessage(f"Exported: {path}\n\n")
