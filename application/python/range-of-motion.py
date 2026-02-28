#!/usr/bin/env python3
"""
Range of motion test for Dobot.

Exercises all axes through compound movements with varying speed:
  slow -> medium -> fast -> medium -> slow

Pushes close to calibrated joint limits. The workspace is dome-shaped:
high-Z positions at small reach, low-Z only at max forward extension.
Left-right crossings route through (260,0,250) center corridor.
Behind positions route via low-side approach points to stay within
shoulder (J3) step limits along the entire Cartesian path.

All paths validated against joint + Cartesian limits at 50 intermediate
samples per segment. SafeDobot provides runtime limit checking as backup.

Records video via webcam and captures a frame after each move.

Ctrl+C to abort -- arm stops after current move completes.
"""

import sys
import os
import time
import subprocess
import shutil

sys.path.insert(0, '.')
from dobot.SafeDobot import SafeDobot

PORT = '/dev/ttyACM0'
CAMERA = '/dev/video0'
FRAMES_DIR = '/tmp/rom_frames'
VIDEO_FILE = '/tmp/rom_test.mp4'

# Speed profiles: (maxSpeed mm/s, accel mm/s^2)
# SafeDobot auto-scales these down when joint velocity would be too high.
SLOW = (150, 100)
MED  = (350, 250)
FAST = (600, 400)

# Waypoints pushing near calibrated limits. 213° base, full arm range.
# Crossings route through center corridor (260,0,250).
# Behind positions via low-side approach to stay within J3 limits.
SEQUENCE = [
    # --- SLOW: extend forward, lowest Z, max height ---
    (260,    0,  250, SLOW, "Extend forward from home"),
    (340,    0,  150, SLOW, "Max forward reach (X=340)"),
    (340,    0,   95, SLOW, "Lowest Z at max reach"),
    (340,    0,  150, SLOW, "Rise at max extension"),
    (260,    0,  250, SLOW, "Back to center"),
    (200,    0,  320, SLOW, "Near-max height (Z=320)"),
    (260,    0,  250, SLOW, "Back to center"),

    # --- MEDIUM: right sweep ---
    (200, -150,  280, MED,  "Mid right high"),
    (110, -310,  185, MED,  "Far right sweep (Y=-310)"),

    # --- FAST: right-to-left full sweep via center ---
    (200, -150,  280, FAST, "Rise mid right"),
    (260,    0,  250, FAST, "Center crossing"),
    (200,  150,  280, FAST, "Mid left high"),
    (110,  310,  185, FAST, "Far left sweep (Y=+310)"),

    # --- MEDIUM: behind right via low-side route ---
    (200,  150,  250, MED,  "Rise mid left"),
    (260,    0,  250, MED,  "Center crossing"),
    (100, -300,  230, MED,  "Low right approach"),
    (-70, -285,  185, MED,  "Behind right (X=-70)"),

    # --- SLOW: behind left, return home ---
    (100, -300,  230, SLOW, "Rise low right"),
    (260,    0,  250, SLOW, "Center crossing"),
    (100,  280,  230, SLOW, "Low left approach"),
    (-25,  285,  190, SLOW, "Behind left (X=-25)"),
    (100,  280,  230, SLOW, "Rise low left"),
    (260,    0,  250, SLOW, "Return to center"),
]

PROFILE_NAMES = {id(SLOW): "SLOW", id(MED): "MEDIUM", id(FAST): "FAST"}


def capture_frame(index, label):
    """Capture a single webcam frame. Drops first 5 frames for exposure."""
    path = os.path.join(FRAMES_DIR, f'{index:02d}_{label}.jpg')
    subprocess.run(
        ['ffmpeg', '-f', 'v4l2', '-video_size', '1280x720',
         '-i', CAMERA, '-frames:v', '5', '-update', '1',
         '-y', path],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=10,
    )


def start_recording():
    """Start background video+audio recording."""
    # Warm up camera (auto-exposure)
    subprocess.run(
        ['ffmpeg', '-f', 'v4l2', '-video_size', '1280x720',
         '-i', CAMERA, '-frames:v', '15', '-update', '1',
         '-y', '/tmp/rom_warmup.jpg'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=10,
    )
    proc = subprocess.Popen(
        ['ffmpeg', '-f', 'v4l2', '-video_size', '1280x720', '-framerate', '30',
         '-i', CAMERA,
         '-f', 'alsa', '-i', 'hw:2,0',
         '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '23',
         '-c:a', 'aac', '-b:a', '128k',
         '-y', VIDEO_FILE],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    time.sleep(1)  # let recording stabilize
    return proc


def stop_recording(proc):
    """Stop background recording gracefully."""
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def main():
    print("=== DOBOT RANGE OF MOTION TEST ===")
    print(f"{len(SEQUENCE)} waypoints | slow -> med -> fast -> med -> slow")
    print("Extremes: X=340, Y=-310..+310, Z=95..320, behind X=-70")
    print()

    # Setup frame capture directory
    if os.path.exists(FRAMES_DIR):
        shutil.rmtree(FRAMES_DIR)
    os.makedirs(FRAMES_DIR)

    dobot = SafeDobot(PORT)
    print()

    # Start video recording
    print("Starting video recording...")
    rec = start_recording()
    print(f"Recording to {VIDEO_FILE}")

    # Capture starting position
    capture_frame(0, "home_start")
    print()

    current_phase = None

    try:
        for i, (x, y, z, profile, desc) in enumerate(SEQUENCE, 1):
            speed, accel = profile
            phase = PROFILE_NAMES[id(profile)]

            if phase != current_phase:
                current_phase = phase
                print(f"\n--- {phase} (v={speed} a={accel}) ---")

            print(f"  [{i:2d}/{len(SEQUENCE)}] {desc:40s} -> ({x:4.0f}, {y:4.0f}, {z:4.0f})")
            dobot.MoveWithSpeed(x, y, z, speed, accel)

            # Brief pause for arm to settle, then capture frame
            time.sleep(0.3)
            tag = desc.replace(' ', '_').replace('(', '').replace(')', '')
            capture_frame(i, tag)

        print("\nWaiting for arm to finish...")
        time.sleep(3)
        capture_frame(len(SEQUENCE) + 1, "final")
        print("\n=== TEST COMPLETE ===")

    except KeyboardInterrupt:
        print("\n\nAborted. Arm will finish current queued commands.")

    stop_recording(rec)
    print(f"Video saved: {VIDEO_FILE}")
    print(f"Frames saved: {FRAMES_DIR}/")
    print("Done.")


if __name__ == '__main__':
    main()
