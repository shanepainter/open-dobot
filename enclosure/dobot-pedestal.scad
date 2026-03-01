// Dobot Dum-E Electronics Pedestal
// Sits underneath the Dobot arm base, houses Arduino Mega + RAMPS 1.6 and Raspberry Pi 4.
//
// VERIFY THESE MEASUREMENTS against your actual Dobot base before printing:
//   - dobot_base_w/d: measure the base plate outer dimensions
//   - dobot_screw_inset: distance from edge to center of mounting screws
//   - dobot_screw_dia: diameter of existing base mounting screws
//
// Print settings: 0.2mm layer height, 20% infill, no supports needed.

/* [Dobot Base - MEASURE AND VERIFY] */
dobot_base_w = 150;        // base plate width (mm) - VERIFIED
dobot_base_d = 165;        // base plate depth (mm) - VERIFIED
dobot_screw_inset = 30.5;  // screw center distance from edge (25mm edge-to-hole + 5.5mm radius) - VERIFIED
dobot_screw_dia = 11;      // 11mm pass-through holes for base mounting - VERIFIED
dobot_base_corner_r = 8;   // corner radius of base plate

/* [Pedestal Dimensions] */
wall = 2.4;                 // wall thickness (3 perimeters at 0.4mm nozzle)
pedestal_h = 45;            // internal height — enough for Mega+RAMPS stack
floor_t = 2.0;              // floor thickness
lid_t = 3.0;               // lid/top plate thickness (Dobot sits on this)

/* [Arduino Mega 2560 + RAMPS 1.6] */
mega_w = 101.6;             // PCB width
mega_d = 53.3;              // PCB depth
mega_hole_offset = [        // mounting hole positions from board corner (0,0)
    [2.54, 2.54],
    [2.54, 50.8],
    [97.0, 2.54],
    [97.0, 35.56]
];
mega_standoff_h = 8;        // standoff height (clearance for bottom components)
mega_standoff_d = 6;        // standoff outer diameter
mega_screw_d = 2.8;         // M2.5 tap hole
ramps_stack_h = 35;         // total height of Mega + RAMPS + headers

/* [Raspberry Pi 4] */
pi_w = 85;                  // PCB width
pi_d = 56;                  // PCB depth
pi_hole_offset = [          // mounting holes from board corner (0,0)
    [3.5, 3.5],
    [3.5, 52.5],
    [61.5, 3.5],
    [61.5, 52.5]
];
pi_standoff_h = 6;          // standoff height
pi_standoff_d = 6;
pi_screw_d = 2.5;           // M2.5 tap hole

/* [Cable Management] */
cable_slot_w = 20;          // slot width for stepper/power cables to arm
cable_slot_h = 15;          // slot height
usb_slot_w = 14;            // USB port access
usb_slot_h = 10;
sd_slot_w = 14;             // Pi SD card access
sd_slot_h = 4;
vent_slot_w = 3;            // ventilation slot width
vent_slot_h = 20;           // ventilation slot height
vent_count = 5;             // number of vent slots per side

$fn = 40;

// Derived
outer_w = dobot_base_w + 2 * wall;
outer_d = dobot_base_d + 2 * wall;
outer_r = dobot_base_corner_r + wall;
total_h = floor_t + pedestal_h + lid_t;

// Component placement (inside the pedestal)
// Front-to-back layout: Mega+RAMPS in front, Pi in back
// Pi shifted right so USB/Ethernet ports are near right wall
inner_w = dobot_base_w;
inner_d = dobot_base_d;

mega_x = -mega_w/2;                           // centered on width
mega_y = -inner_d/2 + 8;                      // front, 8mm from wall
pi_x = inner_w/2 - pi_w - 3;                  // USB/Ethernet 3mm from right wall
pi_y = mega_y + mega_d + 10;                  // behind Mega, 10mm gap

// ========== MODULES ==========

module rounded_rect(w, d, h, r) {
    hull() {
        for (x = [-w/2+r, w/2-r])
            for (y = [-d/2+r, d/2-r])
                translate([x, y, 0])
                    cylinder(r=r, h=h);
    }
}

module standoff(h, od, id) {
    difference() {
        cylinder(d=od, h=h);
        cylinder(d=id, h=h+1);
    }
}

module vent_slots(length, count, slot_w, slot_h) {
    spacing = length / (count + 1);
    for (i = [1:count]) {
        translate([0, -length/2 + i * spacing, 0])
            cube([wall+2, slot_w, slot_h], center=true);
    }
}

// ========== MAIN BODY (bottom tray) ==========

module pedestal_tray() {
    difference() {
        // Outer shell
        rounded_rect(outer_w, outer_d, floor_t + pedestal_h, outer_r);

        // Inner cavity
        translate([0, 0, floor_t])
            rounded_rect(inner_w, inner_d, pedestal_h + 1, dobot_base_corner_r);

        // --- Cable pass-throughs ---

        // Cable slot (stepper wires to arm) — centered on back wall, near top
        translate([0, outer_d/2, floor_t + pedestal_h - cable_slot_h])
            cube([cable_slot_w + 10, wall*3, cable_slot_h + 1], center=true);

        // Pi USB + Ethernet — right wall, single large cutout
        // Pi USB/Ethernet ports span ~50mm along the right edge
        translate([outer_w/2, pi_y + pi_d/2, floor_t + pi_standoff_h + 4])
            cube([wall*3, 52, 18], center=true);

        // Power cable entry — back left (12V supply + Pi USB-C power)
        translate([-outer_w/4, outer_d/2, floor_t + 5])
            cube([20, wall*3, 12], center=true);

        // Mega USB — front wall (programming access)
        translate([mega_x + 11, -outer_d/2, floor_t + mega_standoff_h])
            cube([usb_slot_w, wall*3, usb_slot_h], center=true);

        // --- Ventilation ---

        // Left side vents
        translate([-outer_w/2, 0, floor_t + pedestal_h/2])
            vent_slots(inner_d * 0.6, vent_count, vent_slot_w, vent_slot_h);

        // Right side vents
        translate([outer_w/2, 0, floor_t + pedestal_h/2])
            vent_slots(inner_d * 0.6, vent_count, vent_slot_w, vent_slot_h);

        // Front vents
        rotate([0, 0, 90])
        translate([-outer_d/2, 0, floor_t + pedestal_h/2])
            vent_slots(inner_w * 0.6, vent_count, vent_slot_w, vent_slot_h);
    }

    // --- Mega+RAMPS standoffs ---
    for (hole = mega_hole_offset) {
        translate([mega_x + hole[0], mega_y + hole[1], floor_t])
            standoff(mega_standoff_h, mega_standoff_d, mega_screw_d);
    }

    // --- Pi 4 standoffs ---
    for (hole = pi_hole_offset) {
        translate([pi_x + hole[0], pi_y + hole[1], floor_t])
            standoff(pi_standoff_h, pi_standoff_d, pi_screw_d);
    }
}

// ========== LID (Dobot sits on this) ==========

module pedestal_lid() {
    difference() {
        union() {
            // Top plate
            rounded_rect(outer_w, outer_d, lid_t, outer_r);

            // Lip that nests inside the tray
            translate([0, 0, -3])
                rounded_rect(inner_w - 0.4, inner_d - 0.4, 3, dobot_base_corner_r - 0.2);
        }

        // Dobot mounting screw pass-through holes (4 corners)
        for (x = [-dobot_base_w/2 + dobot_screw_inset, dobot_base_w/2 - dobot_screw_inset])
            for (y = [-dobot_base_d/2 + dobot_screw_inset, dobot_base_d/2 - dobot_screw_inset])
                translate([x, y, -4])
                    cylinder(d=dobot_screw_dia, h=lid_t + 5);

    }
}

// ========== RENDER ==========

// Show assembled (for preview)
color("DimGray", 0.9)
    pedestal_tray();

color("SlateGray", 0.7)
    translate([0, 0, floor_t + pedestal_h])
        pedestal_lid();

// Ghost outlines of PCBs for fitment check
%translate([mega_x, mega_y, floor_t + mega_standoff_h])
    cube([mega_w, mega_d, ramps_stack_h]);

%translate([pi_x, pi_y, floor_t + pi_standoff_h])
    cube([pi_w, pi_d, 17]);
