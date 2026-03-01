#!/usr/bin/env python3
"""Dobot Dum-E Electronics Pedestal — FreeCAD macro.

Sits underneath the Dobot arm base, houses Arduino Mega + RAMPS 1.6 and
Raspberry Pi 4.

Three print-ready pieces:
  1. Tray     — base + walls + standoffs (prints right-side up)
  2. Lid      — top plate with nesting lip (prints flipped, lip up)
  3. Conduit  — bolt pass-through sleeve (print 4x)

Arm mounting bolts pass through: Dobot → lid → conduit → tray floor → mounting surface.
This transfers arm forces directly to the mounting surface through the conduits.

Run: freecad dobot-pedestal.py
"""

import FreeCAD as App
import Part

# ── Dobot Base (VERIFIED) ──────────────────────────────────────────
dobot_base_w = 150.0
dobot_base_d = 165.0
dobot_screw_inset = 30.5   # center from edge (25mm edge-to-hole + 5.5mm r)
dobot_screw_dia = 11.0
dobot_base_corner_r = 8.0

# ── Pedestal ───────────────────────────────────────────────────────
wall = 2.4
pedestal_h = 45.0
floor_t = 2.0
lid_t = 3.0
lip_h = 3.0
lip_clearance = 0.4

# ── Bolt Conduits ─────────────────────────────────────────────────
conduit_bore = dobot_screw_dia       # 11mm — matches bolt holes
conduit_od = conduit_bore + 4.0      # 15mm (2mm wall)
conduit_h = pedestal_h               # fills cavity height
socket_depth = 1.5                   # alignment socket in floor/lid
socket_dia = conduit_od + 0.4        # socket clearance

# Bolt positions (relative to enclosure center)
bolt_positions = []
for sx in [-1, 1]:
    for sy in [-1, 1]:
        bolt_positions.append((
            sx * (dobot_base_w / 2 - dobot_screw_inset),
            sy * (dobot_base_d / 2 - dobot_screw_inset)
        ))
# = [(-44.5, -52), (-44.5, 52), (44.5, -52), (44.5, 52)]

# ── Arduino Mega 2560 + RAMPS 1.6 (rotated 90° CW) ──────────────
mega_w = 53.3            # narrow side now spans X (fits 74mm conduit gap)
mega_d = 101.6           # long side runs front-to-back
# Holes rotated CW: (x,y) → (53.3-y, x)
mega_holes = [(50.76, 2.54), (2.50, 2.54), (50.76, 97.0), (17.74, 97.0)]
mega_standoff_h = 8.0
mega_standoff_od = 6.0
mega_screw_d = 2.8
ramps_stack_h = 35.0

# ── Raspberry Pi 4 (rotated 90° CW) ─────────────────────────────
pi_w = 56.0              # narrow side now spans X (fits 74mm conduit gap)
pi_d = 85.0              # long side runs front-to-back
# Holes rotated CW: (x,y) → (56-y, x)
pi_holes = [(52.5, 3.5), (3.5, 3.5), (52.5, 61.5), (3.5, 61.5)]
pi_standoff_h = 6.0
pi_standoff_od = 6.0
pi_screw_d = 2.5

# ── Cable Management ──────────────────────────────────────────────
cable_slot_w = 20.0
cable_slot_h = 15.0
usb_slot_w = 14.0
usb_slot_h = 10.0
vent_slot_w = 3.0
vent_slot_h = 20.0
vent_count = 5

# ── Derived ────────────────────────────────────────────────────────
extra_depth = 37.0       # expand depth to fit rotated PCBs front-to-back
outer_w = dobot_base_w + 2 * wall
outer_d = dobot_base_d + extra_depth + 2 * wall
outer_r = dobot_base_corner_r + wall
inner_w = dobot_base_w
inner_d = dobot_base_d + extra_depth

# ── Component Placement ───────────────────────────────────────────
# Both boards rotated 90° CW so their narrow dimension fits between
# bolt conduits in X (conduit inner edges at x=±37mm).
# Laid out front-to-back in Y, both centered on X.
# After CW rotation: Mega USB-B faces right side near front,
# Pi USB/Ethernet faces back wall, Pi GPIO faces left wall.
mega_x = -mega_w / 2                          # centered: x=-26.65 to 26.65
mega_y = -inner_d / 2 + 3                     # 3mm from front wall
# Mega extends from y≈-98 to y≈3.6

pi_x = -pi_w / 2                              # centered: x=-28 to 28
pi_y = mega_y + mega_d + 8                     # 8mm gap behind Mega
# Pi extends from y≈11.6 to y≈96.6


# ── Helpers ────────────────────────────────────────────────────────

def rounded_rect_wire(w, d, r):
    """Closed wire for a rounded rectangle centered on origin, in XY."""
    hw, hd = w / 2 - r, d / 2 - r
    edges = []
    corners = [
        (App.Vector( hw,  hd, 0), App.Vector( hw + r,  hd, 0), App.Vector( hw,  hd + r, 0)),
        (App.Vector(-hw,  hd, 0), App.Vector(-hw,  hd + r, 0), App.Vector(-hw - r,  hd, 0)),
        (App.Vector(-hw, -hd, 0), App.Vector(-hw - r, -hd, 0), App.Vector(-hw, -hd - r, 0)),
        (App.Vector( hw, -hd, 0), App.Vector( hw, -hd - r, 0), App.Vector( hw + r, -hd, 0)),
    ]
    for center, p1, p2 in corners:
        edges.append(Part.Arc(p1, center + (p1 - center + p2 - center).normalize() * r, p2).toShape())
    all_edges = []
    for i in range(4):
        all_edges.append(edges[i])
        next_i = (i + 1) % 4
        all_edges.append(Part.makeLine(edges[i].Vertexes[-1].Point, edges[next_i].Vertexes[0].Point))
    return Part.Wire(all_edges)


def rounded_rect_solid(w, d, h, r):
    """Extruded rounded rectangle centered on origin."""
    wire = rounded_rect_wire(w, d, r)
    face = Part.Face(wire)
    return face.extrude(App.Vector(0, 0, h))


def standoff(x, y, z, h, od, hole_d):
    """Hollow cylindrical standoff."""
    outer = Part.makeCylinder(od / 2, h, App.Vector(x, y, z))
    inner = Part.makeCylinder(hole_d / 2, h + 1, App.Vector(x, y, z - 0.5))
    return outer.cut(inner)


def vent_slots_shape(cx, cy, cz, length, count, sw, sh, axis="y"):
    """Fused vent slot cutout boxes along an axis."""
    spacing = length / (count + 1)
    slots = []
    for i in range(1, count + 1):
        offset = -length / 2 + i * spacing
        if axis == "y":
            box = Part.makeBox(wall + 2, sw, sh,
                               App.Vector(cx - (wall + 2) / 2,
                                          cy + offset - sw / 2,
                                          cz - sh / 2))
        else:
            box = Part.makeBox(sw, wall + 2, sh,
                               App.Vector(cx + offset - sw / 2,
                                          cy - (wall + 2) / 2,
                                          cz - sh / 2))
        slots.append(box)
    result = slots[0]
    for s in slots[1:]:
        result = result.fuse(s)
    return result


# ── Build Tray ─────────────────────────────────────────────────────

def build_tray():
    """Base + walls + standoffs + bolt through-holes + conduit sockets."""
    shell = rounded_rect_solid(outer_w, outer_d, floor_t + pedestal_h, outer_r)
    cavity = rounded_rect_solid(inner_w, inner_d, pedestal_h + 1, dobot_base_corner_r)
    cavity.translate(App.Vector(0, 0, floor_t))
    tray = shell.cut(cavity)

    # ── Bolt through-holes + conduit alignment sockets in floor ──
    for bx, by in bolt_positions:
        # Through-hole in floor
        hole = Part.makeCylinder(conduit_bore / 2, floor_t + 2,
                                 App.Vector(bx, by, -1))
        tray = tray.cut(hole)
        # Alignment socket (shallow recess for conduit base)
        socket = Part.makeCylinder(socket_dia / 2, socket_depth,
                                   App.Vector(bx, by, floor_t))
        tray = tray.cut(socket)

    # ── Cable pass-throughs ──

    # Stepper cable slot — back wall, center, near top
    slot_w = cable_slot_w + 10
    stepper_slot = Part.makeBox(slot_w, wall * 3, cable_slot_h + 1,
                                App.Vector(-slot_w / 2,
                                           outer_d / 2 - wall * 1.5,
                                           floor_t + pedestal_h - cable_slot_h))
    tray = tray.cut(stepper_slot)

    # Pi USB + Ethernet — back wall (faces back after CW rotation)
    # Ports span roughly x=-27 to x=+23 in enclosure coords
    usb_eth = Part.makeBox(54, wall * 3, 18,
                           App.Vector(pi_x,
                                      outer_d / 2 - wall * 1.5,
                                      floor_t + pi_standoff_h))
    tray = tray.cut(usb_eth)

    # Power cable entry — back left
    pwr = Part.makeBox(20, wall * 3, 12,
                       App.Vector(-outer_w / 4 - 10,
                                  outer_d / 2 - wall * 1.5,
                                  floor_t + 5 - 6))
    tray = tray.cut(pwr)

    # Mega USB — front wall (cable pass-through for programming access)
    mega_usb = Part.makeBox(usb_slot_w, wall * 3, usb_slot_h,
                            App.Vector(mega_x + mega_w / 2 - usb_slot_w / 2,
                                       -outer_d / 2 - wall * 0.5,
                                       floor_t + mega_standoff_h - usb_slot_h / 2))
    tray = tray.cut(mega_usb)

    # ── Ventilation ──
    tray = tray.cut(vent_slots_shape(-outer_w / 2, 0,
                                     floor_t + pedestal_h / 2,
                                     inner_d * 0.6, vent_count,
                                     vent_slot_w, vent_slot_h, axis="y"))
    tray = tray.cut(vent_slots_shape(outer_w / 2, 0,
                                     floor_t + pedestal_h / 2,
                                     inner_d * 0.6, vent_count,
                                     vent_slot_w, vent_slot_h, axis="y"))
    tray = tray.cut(vent_slots_shape(0, -outer_d / 2,
                                     floor_t + pedestal_h / 2,
                                     inner_w * 0.6, vent_count,
                                     vent_slot_w, vent_slot_h, axis="x"))

    # ── PCB Standoffs ──
    for hx, hy in mega_holes:
        tray = tray.fuse(standoff(mega_x + hx, mega_y + hy, floor_t,
                                  mega_standoff_h, mega_standoff_od, mega_screw_d))
    for hx, hy in pi_holes:
        tray = tray.fuse(standoff(pi_x + hx, pi_y + hy, floor_t,
                                  pi_standoff_h, pi_standoff_od, pi_screw_d))

    return tray


# ── Build Lid ──────────────────────────────────────────────────────

def build_lid():
    """Top plate with nesting lip, bolt holes, and conduit sockets."""
    plate = rounded_rect_solid(outer_w, outer_d, lid_t, outer_r)

    # Nesting lip
    lip_w = inner_w - lip_clearance * 2
    lip_d = inner_d - lip_clearance * 2
    lip_r = dobot_base_corner_r - lip_clearance
    lip = rounded_rect_solid(lip_w, lip_d, lip_h, lip_r)
    lip.translate(App.Vector(0, 0, -lip_h))
    lid = plate.fuse(lip)

    # Bolt holes + conduit alignment sockets on underside
    for bx, by in bolt_positions:
        # Through-hole
        hole = Part.makeCylinder(conduit_bore / 2, lid_t + lip_h + 2,
                                 App.Vector(bx, by, -lip_h - 1))
        lid = lid.cut(hole)
        # Socket on underside for conduit top
        socket = Part.makeCylinder(socket_dia / 2, socket_depth,
                                   App.Vector(bx, by, -lip_h))
        lid = lid.cut(socket)

    return lid


# ── Build Conduit ──────────────────────────────────────────────────

def build_conduit():
    """Single bolt conduit sleeve. Print 4x."""
    outer = Part.makeCylinder(conduit_od / 2, conduit_h)
    bore = Part.makeCylinder(conduit_bore / 2, conduit_h + 2,
                             App.Vector(0, 0, -1))
    conduit = outer.cut(bore)

    # Alignment nubs at top and bottom (register into sockets)
    nub_h = socket_depth - 0.2   # slight clearance
    nub_r = socket_dia / 2 - 0.3  # fit clearance
    bottom_nub = Part.makeCylinder(nub_r, nub_h,
                                   App.Vector(0, 0, -nub_h))
    top_nub = Part.makeCylinder(nub_r, nub_h,
                                App.Vector(0, 0, conduit_h))
    # Hollow out the nubs
    bottom_bore = Part.makeCylinder(conduit_bore / 2, nub_h + 1,
                                    App.Vector(0, 0, -nub_h - 0.5))
    top_bore = Part.makeCylinder(conduit_bore / 2, nub_h + 1,
                                  App.Vector(0, 0, conduit_h - 0.5))
    conduit = conduit.fuse(bottom_nub.cut(bottom_bore))
    conduit = conduit.fuse(top_nub.cut(top_bore))

    return conduit


# ── Lid print orientation ─────────────────────────────────────────

def build_lid_print_orientation():
    """Lid flipped for printing — flat top on bed, lip points up."""
    lid = build_lid()
    lid.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 180)
    bb = lid.BoundBox
    lid.translate(App.Vector(0, 0, -bb.ZMin))
    return lid


# ── Ghost PCBs ────────────────────────────────────────────────────

def build_ghost_mega():
    return Part.makeBox(mega_w, mega_d, ramps_stack_h,
                        App.Vector(mega_x, mega_y, floor_t + mega_standoff_h))

def build_ghost_pi():
    return Part.makeBox(pi_w, pi_d, 17,
                        App.Vector(pi_x, pi_y, floor_t + pi_standoff_h))

def build_ghost_conduits():
    """Show conduits in assembled position."""
    result = None
    for bx, by in bolt_positions:
        c = build_conduit()
        c.translate(App.Vector(bx, by, floor_t + socket_depth))
        if result is None:
            result = c
        else:
            result = result.fuse(c)
    return result


# ── View helpers ──────────────────────────────────────────────────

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


# ── Assemble Document ─────────────────────────────────────────────

doc = App.newDocument("DobotPedestal")

# === Print Layout ===
# Three pieces laid out side by side for printing

# Tray — prints as-is
tray_shape = build_tray()
tray_obj = doc.addObject("Part::Feature", "Tray_Print")
tray_obj.Shape = tray_shape
set_view(tray_obj, color=(0.41, 0.41, 0.41))

# Lid — flipped, offset right
lid_print = build_lid_print_orientation()
lid_print.translate(App.Vector(outer_w + 15, 0, 0))
lid_obj = doc.addObject("Part::Feature", "Lid_Print")
lid_obj.Shape = lid_print
set_view(lid_obj, color=(0.44, 0.50, 0.56))

# Conduit — single piece, offset further right (print 4 copies)
conduit_print = build_conduit()
conduit_print.translate(App.Vector(outer_w * 2 + 30, 0, 0))
conduit_obj = doc.addObject("Part::Feature", "Conduit_Print_x4")
conduit_obj.Shape = conduit_print
set_view(conduit_obj, color=(0.6, 0.3, 0.1))

# === Assembly Preview (hidden by default) ===

asm = doc.addObject("App::DocumentObjectGroup", "Assembly_Preview")

tray_asm = doc.addObject("Part::Feature", "Tray_Asm")
tray_asm.Shape = build_tray()
set_view(tray_asm, color=(0.41, 0.41, 0.41))

lid_asm_shape = build_lid()
lid_asm_shape.translate(App.Vector(0, 0, floor_t + pedestal_h))
lid_asm = doc.addObject("Part::Feature", "Lid_Asm")
lid_asm.Shape = lid_asm_shape
set_view(lid_asm, color=(0.44, 0.50, 0.56), transparency=30)

conduits_asm = doc.addObject("Part::Feature", "Conduits_Asm")
conduits_asm.Shape = build_ghost_conduits()
set_view(conduits_asm, color=(0.6, 0.3, 0.1))

mega_ghost = doc.addObject("Part::Feature", "Mega_RAMPS")
mega_ghost.Shape = build_ghost_mega()
set_view(mega_ghost, color=(0.0, 0.5, 0.0), transparency=70)

pi_ghost = doc.addObject("Part::Feature", "RaspberryPi")
pi_ghost.Shape = build_ghost_pi()
set_view(pi_ghost, color=(0.0, 0.0, 0.8), transparency=70)

asm.addObject(tray_asm)
asm.addObject(lid_asm)
asm.addObject(conduits_asm)
asm.addObject(mega_ghost)
asm.addObject(pi_ghost)

set_view(asm, visible=False)

doc.recompute()

# Fit view
try:
    import FreeCADGui
    if FreeCADGui.ActiveDocument:
        FreeCADGui.ActiveDocument.ActiveView.fitAll()
except Exception:
    pass

App.Console.PrintMessage("\n=== Dobot Pedestal ===\n")
App.Console.PrintMessage(f"Tray:    {outer_w:.1f} x {outer_d:.1f} x {floor_t + pedestal_h:.1f}mm\n")
App.Console.PrintMessage(f"Lid:     {outer_w:.1f} x {outer_d:.1f} x {lid_t + lip_h:.1f}mm\n")
App.Console.PrintMessage(f"Conduit: {conduit_od:.0f}mm OD x {conduit_bore:.0f}mm bore x {conduit_h:.0f}mm tall (print 4x)\n")
App.Console.PrintMessage(f"Bolts:   4x M10 x ~{lid_t + conduit_h + floor_t + 10:.0f}mm\n")
App.Console.PrintMessage(f"\nBoards rotated 90° CW — both fit between conduits (max {pi_w:.0f}mm vs {2*(dobot_base_w/2 - dobot_screw_inset) - conduit_od:.0f}mm gap).\n")
App.Console.PrintMessage(f"Enclosure depth expanded +{extra_depth:.0f}mm ({dobot_base_d:.0f}→{inner_d:.0f}mm inner) for front-to-back layout.\n")
App.Console.PrintMessage("Pi USB/Ethernet faces back wall. Mega USB pass-through on front wall.\n")
App.Console.PrintMessage("\nToggle 'Assembly_Preview' in tree for assembled view with ghost PCBs.\n")

# ── STL Export ────────────────────────────────────────────────────
import os

stl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stl")
os.makedirs(stl_dir, exist_ok=True)

stl_parts = {
    "tray.stl": build_tray(),
    "lid.stl": build_lid_print_orientation(),
    "conduit.stl": build_conduit(),
}

for name, shape in stl_parts.items():
    path = os.path.join(stl_dir, name)
    shape.exportStl(path)
    App.Console.PrintMessage(f"Exported: {path}\n")

App.Console.PrintMessage(f"\nSTL files written to {stl_dir}/\n\n")
