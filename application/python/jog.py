#!/usr/bin/env python3
"""
Keyboard jog controller for Dobot.

Controls:
  W/S  - Joint 2 (front arm / elbow) up/down
  A/D  - Joint 1 (base) left/right
  Q/E  - Joint 3 (rear arm / shoulder) up/down
  +/-  - Increase/decrease speed
  R    - Record current position as a limit
  P    - Print all recorded limits
  ESC  - Quit

Step counters track position relative to start.
Move each joint to its physical limits and press R to record.
"""

import curses
import time
import sys
import json
from datetime import datetime

sys.path.insert(0, '.')
from dobot import DobotDriver

LIMITS_FILE = 'dobot-limits.json'


def main(stdscr):
    curses.cbreak()
    curses.noecho()
    stdscr.nodelay(True)
    stdscr.keypad(True)
    curses.curs_set(0)

    driver = DobotDriver('/dev/ttyACM0')
    driver.Open()
    time.sleep(1)

    for i in range(100):
        ret = driver.isReady()
        if ret[0] and ret[1]:
            break

    driver.SetCounters(0, 0, 0)

    freq_level = 3
    freq_table = [50, 100, 150, 200, 300, 400, 600]
    zero = driver.freqToCmdVal(0)

    limits = []
    gripper = 480
    tool_rot = 0

    stdscr.addstr(0, 0, "=== DOBOT JOG CONTROLLER ===", curses.A_BOLD)
    stdscr.addstr(2, 0, "  A/D    Joint 1 (base)      left / right")
    stdscr.addstr(3, 0, "  W/S    Joint 2 (elbow)      up / down")
    stdscr.addstr(4, 0, "  Q/E    Joint 3 (shoulder)   up / down")
    stdscr.addstr(5, 0, "  +/-    Speed up / down")
    stdscr.addstr(6, 0, "  R      Record limit at current position")
    stdscr.addstr(7, 0, "  P      Print recorded limits")
    stdscr.addstr(8, 0, "  ESC    Quit")
    stdscr.addstr(10, 0, "-" * 50)

    last_counter_read = 0
    j1, j2, j3 = 0, 0, 0
    j1d, j2d, j3d = 0, 0, 0
    moving = False

    while True:
        key = stdscr.getch()

        j1, j2, j3 = 0, 0, 0
        j1d, j2d, j3d = 0, 0, 0

        if key == 27:  # ESC
            break
        elif key == ord('a') or key == ord('A'):
            j1 = 1; j1d = 0  # left
            moving = True
        elif key == ord('d') or key == ord('D'):
            j1 = 1; j1d = 1  # right
            moving = True
        elif key == ord('w') or key == ord('W'):
            j2 = 1; j2d = 0  # elbow up
            moving = True
        elif key == ord('s') or key == ord('S'):
            j2 = 1; j2d = 1  # elbow down
            moving = True
        elif key == ord('q') or key == ord('Q'):
            j3 = 1; j3d = 0  # shoulder up
            moving = True
        elif key == ord('e') or key == ord('E'):
            j3 = 1; j3d = 1  # shoulder down
            moving = True
        elif key == ord('+') or key == ord('='):
            freq_level = min(freq_level + 1, len(freq_table) - 1)
        elif key == ord('-') or key == ord('_'):
            freq_level = max(freq_level - 1, 0)
        elif key == ord('r') or key == ord('R'):
            c = driver.GetCounters()
            if c[0]:
                entry = {'j1': c[1], 'j2': c[2], 'j3': c[3]}
                limits.append(entry)
                # Write to file on every record
                with open(LIMITS_FILE, 'w') as f:
                    summary = {
                        'recorded_at': datetime.now().isoformat(),
                        'points': limits,
                    }
                    if limits:
                        j1v = [l['j1'] for l in limits]
                        j2v = [l['j2'] for l in limits]
                        j3v = [l['j3'] for l in limits]
                        summary['ranges'] = {
                            'j1': {'min': min(j1v), 'max': max(j1v)},
                            'j2': {'min': min(j2v), 'max': max(j2v)},
                            'j3': {'min': min(j3v), 'max': max(j3v)},
                        }
                    json.dump(summary, f, indent=2)
                stdscr.addstr(18, 0, f"RECORDED & SAVED: J1={c[1]:+6d}  J2={c[2]:+6d}  J3={c[3]:+6d}  (#{len(limits)})")
                stdscr.clrtoeol()
        elif key == ord('p') or key == ord('P'):
            row = 20
            stdscr.addstr(row, 0, "--- Recorded Limits ---")
            for i, lim in enumerate(limits):
                row += 1
                stdscr.addstr(row, 0, f"  #{i+1}: J1={lim['j1']:+6d}  J2={lim['j2']:+6d}  J3={lim['j3']:+6d}")
                stdscr.clrtoeol()
            stdscr.clrtoeol()

        if moving:
            freq = driver.freqToCmdVal(freq_table[freq_level])
            j1v = freq if j1 else zero
            j2v = freq if j2 else zero
            j3v = freq if j3 else zero

            for _ in range(5):
                ret = (0, 0)
                attempts = 0
                while not ret[1] and attempts < 10:
                    ret = driver.Steps(j1v, j2v, j3v, j1d, j2d, j3d, gripper, tool_rot)
                    attempts += 1

            moving = False

        # Update display
        now = time.time()
        if now - last_counter_read > 0.2:
            c = driver.GetCounters()
            if c[0]:
                stdscr.addstr(12, 0, f"  J1 (base):     {c[1]:+7d} steps", curses.A_BOLD)
                stdscr.addstr(13, 0, f"  J2 (elbow):    {c[2]:+7d} steps", curses.A_BOLD)
                stdscr.addstr(14, 0, f"  J3 (shoulder): {c[3]:+7d} steps", curses.A_BOLD)
                stdscr.addstr(16, 0, f"  Speed: {freq_table[freq_level]:4d} Hz  [{'+' * (freq_level+1):.<7s}]")
            last_counter_read = now

        stdscr.refresh()
        time.sleep(0.02)

    driver.Close()

    # Print limits summary to stdout after curses exits
    if limits:
        print("\n=== RECORDED LIMITS ===")
        j1_vals = [l['j1'] for l in limits]
        j2_vals = [l['j2'] for l in limits]
        j3_vals = [l['j3'] for l in limits]
        print(f"J1 (base):     {min(j1_vals):+6d} to {max(j1_vals):+6d}")
        print(f"J2 (shoulder): {min(j2_vals):+6d} to {max(j2_vals):+6d}")
        print(f"J3 (elbow):    {min(j3_vals):+6d} to {max(j3_vals):+6d}")
        print()
        for i, lim in enumerate(limits):
            print(f"  #{i+1}: J1={lim['j1']:+6d}  J2={lim['j2']:+6d}  J3={lim['j3']:+6d}")


if __name__ == '__main__':
    curses.wrapper(main)
