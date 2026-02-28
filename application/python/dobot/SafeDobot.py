"""
Safe wrapper around open-dobot SDK with soft limits and accelerometer homing.

Reads FPGA v1.0 boot-time accelerometers to determine actual joint angles,
then sets step counters accordingly. This replaces the original SDK's
unreliable multi-read averaging with a single reliable boot reading.

Home procedure: position arm fully retracted (rear arm back, front arm down,
base centered), power on, then instantiate SafeDobot.

Joint limits measured empirically via jog controller 2026-02-27.
10% safety margin applied to physical limits.

Uses freqToCmdVal for motion (same command path as jog controller) instead
of the SDK's MoveWithSpeed, which has IK and step-conversion bugs.
"""

import math
from dobot.DobotDriver import DobotDriver
from dobot.DobotSDK import Dobot
from dobot.DobotKinematics import (DobotKinematics, piTwo, piHalf,
                                    lengthRearArm, lengthFrontArm,
                                    distanceTool, heightFromGround)

ACCEL_OFFSET = 1024  # accelerometer zero-g offset (from SDK)

# Base limits relative to boot position (no base accelerometer available).
# Full calibrated range with 10% margin (213° total).
J1_REL_MIN = -9872
J1_REL_MAX = 9072

# Absolute step limits for rear (J2) and front (J3) — fixed physical stops.
# Derived from jog calibration (home accel rear≈950, front≈5408) with 5% margin.
# These don't depend on starting position since accels give absolute angles.
J2_ABS_MIN = -416
J2_ABS_MAX = 10996
J3_ABS_MIN = -2936
J3_ABS_MAX = 7432

STEPS_PER_REV = 32000.0

# Max joint stepping rate (steps/second).
MAX_JOINT_RATE = 800

# Firmware command cycle time (seconds). Derived from _freqCoeff = _stepCoeff * 25.
CYCLE_TIME = 0.04

# Cartesian outer bounds (loose, just for early rejection of impossible targets)
X_MIN = -340
X_MAX = 340
Y_MIN = -340
Y_MAX = 340
Z_MIN = 40
Z_MAX = 390


class SafeDobot(Dobot):
    def __init__(self, port, rate=115200, timeout=0.025, debug=False):
        # Skip parent __init__ to avoid accelerometer init
        self._debugOn = debug
        self._fake = False
        self._driver = DobotDriver(port, rate)
        self._driver.Open(timeout)
        self._plot = False
        self._kinematics = DobotKinematics(debug=debug)
        self._toolRotation = 0
        self._gripper = 480
        self._lastBaseDirection = 0
        self._lastRearDirection = 0
        self._lastFrontDirection = 0

        # Wait for ready
        for i in range(100):
            ret = self._driver.isReady()
            if ret[0] and ret[1]:
                break

        # Read accelerometers (FPGA v1.0 reads once at boot)
        ret = (0,)
        attempts = 0
        while not ret[0] and attempts < 20:
            ret = self._driver.GetAccelerometers()
            attempts += 1
        if not ret[0]:
            raise RuntimeError('Could not read accelerometers')

        rearAngle = piHalf - self._driver.accelToRadians(ret[1], ACCEL_OFFSET)
        frontAngle = self._driver.accelToRadians(ret[4], ACCEL_OFFSET)

        self._baseSteps = 0
        self._rearSteps = int(rearAngle / piTwo * STEPS_PER_REV + 0.5)
        self._frontSteps = int(frontAngle / piTwo * STEPS_PER_REV + 0.5)
        self._driver.SetCounters(self._baseSteps, self._rearSteps, self._frontSteps)

        # Store home reference for relative limit checking
        self._homeBase = self._baseSteps
        self._homeRear = self._rearSteps
        self._homeFront = self._frontSteps
        print(f'  Accel init: rear={self._rearSteps} front={self._frontSteps}')

        self._zero = self._driver.freqToCmdVal(0)

        currBaseAngle = piTwo * self._baseSteps / STEPS_PER_REV
        currRearAngle = piHalf - piTwo * self._rearSteps / STEPS_PER_REV
        currFrontAngle = piTwo * self._frontSteps / STEPS_PER_REV
        x, y, z = self._kinematics.coordinatesFromAngles(currBaseAngle, currRearAngle, currFrontAngle)
        print(f'SafeDobot ready. Home: X={x:.1f} Y={y:.1f} Z={z:.1f}')

    def _corrected_ik(self, x, y, z):
        """IK matching the FK's z = h - L2*sin(front) + L1*sin(rear).

        Substitutes front'=-front to get standard 2-link form, solves, then
        converts back. Uses negative acos branch (elbow-down) matching the
        physical arm. Returns angles in the FK readback convention.
        """
        R = math.sqrt(x * x + y * y) - distanceTool
        Z = z - heightFromGround
        baseAngle = math.atan2(y, x)
        d2 = R * R + Z * Z
        cos_phi = (d2 - lengthRearArm**2 - lengthFrontArm**2) / (
            2.0 * lengthRearArm * lengthFrontArm)
        cos_phi = max(-1.0, min(1.0, cos_phi))
        phi = -math.acos(cos_phi)
        A = lengthRearArm + lengthFrontArm * cos_phi
        B = lengthFrontArm * math.sin(phi)
        rearAngle = math.atan2(Z * A - R * B, R * A + Z * B)
        frontAngle = -(phi + rearAngle)
        return (baseAngle, rearAngle, frontAngle)

    def _angles_to_steps(self, baseAngle, rearAngle, frontAngle):
        """Convert geometric joint angles to step counts."""
        return (
            baseAngle * STEPS_PER_REV / piTwo,
            (piHalf - rearAngle) * STEPS_PER_REV / piTwo,
            frontAngle * STEPS_PER_REV / piTwo,
        )

    def _check_move(self, x, y, z):
        """Validate target is within workspace using joint-level limits."""
        if x < X_MIN or x > X_MAX or y < Y_MIN or y > Y_MAX or z < Z_MIN or z > Z_MAX:
            print(f'LIMIT: ({x:.0f}, {y:.0f}, {z:.0f}) outside Cartesian bounds')
            return False

        try:
            baseAngle, rearAngle, frontAngle = self._corrected_ik(x, y, z)
        except (ValueError, ZeroDivisionError):
            print(f'LIMIT: ({x:.0f}, {y:.0f}, {z:.0f}) unreachable (IK failure)')
            return False

        baseSteps, rearSteps, frontSteps = self._angles_to_steps(baseAngle, rearAngle, frontAngle)

        j1_min = self._homeBase + J1_REL_MIN
        j1_max = self._homeBase + J1_REL_MAX

        if baseSteps < j1_min or baseSteps > j1_max:
            print(f'LIMIT: base {baseSteps:.0f} steps outside [{j1_min}, {j1_max}]')
            return False
        if rearSteps < J2_ABS_MIN or rearSteps > J2_ABS_MAX:
            print(f'LIMIT: elbow {rearSteps:.0f} steps outside [{J2_ABS_MIN}, {J2_ABS_MAX}]')
            return False
        if frontSteps < J3_ABS_MIN or frontSteps > J3_ABS_MAX:
            print(f'LIMIT: shoulder {frontSteps:.0f} steps outside [{J3_ABS_MIN}, {J3_ABS_MAX}]')
            return False

        return True

    def MoveWithSpeed(self, x, y, z, maxSpeed, accel=None, toolRotation=None):
        """Move to (x,y,z) using joint-space interpolation via freqToCmdVal.

        Uses the same command path as the jog controller (proven to work).
        maxSpeed is in mm/s (converted to joint stepping rate internally).
        Joints are coordinated so all arrive at the same time.
        """
        if not self._check_move(x, y, z):
            print(f'BLOCKED: move to ({x:.1f}, {y:.1f}, {z:.1f}) rejected')
            return

        # Compute target steps
        baseAngle, rearAngle, frontAngle = self._corrected_ik(x, y, z)
        targetBase, targetRear, targetFront = self._angles_to_steps(
            baseAngle, rearAngle, frontAngle)

        # Compute deltas
        db = targetBase - self._baseSteps
        dr = targetRear - self._rearSteps
        df = targetFront - self._frontSteps

        maxDelta = max(abs(db), abs(dr), abs(df))
        if maxDelta < 1:
            return

        # Convert Cartesian speed to max joint stepping rate
        # Estimate: steps/mm ratio from the largest delta vs Cartesian distance
        currBaseAngle = piTwo * self._baseSteps / STEPS_PER_REV
        currRearAngle = piHalf - piTwo * self._rearSteps / STEPS_PER_REV
        currFrontAngle = piTwo * self._frontSteps / STEPS_PER_REV
        cx, cy, cz = self._kinematics.coordinatesFromAngles(
            currBaseAngle, currRearAngle, currFrontAngle)
        dist = math.sqrt((x - cx)**2 + (y - cy)**2 + (z - cz)**2)
        if dist < 0.1:
            dist = 0.1
        steps_per_mm = maxDelta / dist
        jointRate = maxSpeed * steps_per_mm
        # Cap at MAX_JOINT_RATE
        if jointRate > MAX_JOINT_RATE:
            jointRate = MAX_JOINT_RATE

        # Total time for the move
        totalTime = maxDelta / jointRate

        # Direction bits (derived from jog controller behavior):
        #   J1 (base):  dir=1 → counter↑, dir=0 → counter↓
        #   J2 (rear):  dir=1 → counter↓ in firmware, but SDK tracks counter↑
        #               (SDK convention: dir=1 when delta>0)
        #   J3 (front): dir=0 → counter↑, dir=1 → counter↓
        baseDir = 1 if db >= 0 else 0
        rearDir = 1 if dr >= 0 else 0
        frontDir = 0 if df >= 0 else 1

        # Compute frequency for each joint (Hz)
        baseFreq = abs(db) / totalTime if abs(db) > 0.5 else 0
        rearFreq = abs(dr) / totalTime if abs(dr) > 0.5 else 0
        frontFreq = abs(df) / totalTime if abs(df) > 0.5 else 0

        # Clamp minimum frequency (firmware can't generate < ~1 Hz)
        if baseFreq > 0 and baseFreq < 1:
            baseFreq = 1
        if rearFreq > 0 and rearFreq < 1:
            rearFreq = 1
        if frontFreq > 0 and frontFreq < 1:
            frontFreq = 1

        baseCmdVal = self._driver.freqToCmdVal(baseFreq) if baseFreq > 0 else self._zero
        rearCmdVal = self._driver.freqToCmdVal(rearFreq) if rearFreq > 0 else self._zero
        frontCmdVal = self._driver.freqToCmdVal(frontFreq) if frontFreq > 0 else self._zero

        # Number of commands to fill the move duration
        numCommands = max(1, int(totalTime / CYCLE_TIME + 0.5))

        print(f'  MOVE: d=({db:.0f},{dr:.0f},{df:.0f}) f=({baseFreq:.0f},{rearFreq:.0f},{frontFreq:.0f})Hz n={numCommands}')

        for i in range(numCommands):
            ret = (0, 0)
            attempts = 0
            while not ret[1] and attempts < 20:
                ret = self._driver.Steps(baseCmdVal, rearCmdVal, frontCmdVal,
                                         baseDir, rearDir, frontDir,
                                         self._gripper, self._toolRotation)
                attempts += 1

        # Update software step counters to target
        self._baseSteps = targetBase
        self._rearSteps = targetRear
        self._frontSteps = targetFront
