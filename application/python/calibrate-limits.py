"""
Interactive limit finder for Dobot.
Moves one joint at a time slowly. User presses Enter to stop and record limit.
"""
from dobot import DobotDriver
import time, sys, select

driver = DobotDriver('/dev/ttyACM0')
driver.Open()
time.sleep(1)

for i in range(100):
    ret = driver.isReady()
    if ret[0] and ret[1]:
        break

gripper = 480
toolRotation = 0
freq = driver.freqToCmdVal(150)  # slow
zero = driver.freqToCmdVal(0)

def stdin_ready():
    return select.select([sys.stdin], [], [], 0)[0]

def move_until_enter(j1, j2, j3, d1, d2, d3, label):
    print(f'\n>>> {label}')
    print('    Press ENTER when joint reaches its mechanical limit.')
    # flush any buffered input
    while stdin_ready():
        sys.stdin.readline()
    
    steps = 0
    while True:
        if stdin_ready():
            sys.stdin.readline()
            break
        ret = (0, 0)
        while not ret[1]:
            ret = driver.Steps(j1, j2, j3, d1, d2, d3, gripper, toolRotation)
        steps += 1
    
    print(f'    Stopped after {steps} step commands.')
    return steps

limits = {}

print('='*50)
print('DOBOT LIMIT CALIBRATION')
print('='*50)
print()
print('Power must be ON.')
print('I will move each joint slowly in one direction.')
print('Press ENTER when it reaches the mechanical stop.')
print()
input('Press ENTER to begin...')

# Joint 1 - Base rotation
steps = move_until_enter(freq, zero, zero, 0, 0, 0, 'J1: Base rotating LEFT')
limits['j1_left'] = steps
time.sleep(0.5)

steps = move_until_enter(freq, zero, zero, 1, 0, 0, 'J1: Base rotating RIGHT')
limits['j1_right'] = steps
time.sleep(0.5)

# Joint 2 - Rear arm (shoulder)
steps = move_until_enter(zero, freq, zero, 0, 0, 0, 'J2: Rear arm going UP')
limits['j2_up'] = steps
time.sleep(0.5)

steps = move_until_enter(zero, freq, zero, 0, 1, 0, 'J2: Rear arm going DOWN')
limits['j2_down'] = steps
time.sleep(0.5)

# Joint 3 - Front arm (elbow)
steps = move_until_enter(zero, zero, freq, 0, 0, 0, 'J3: Front arm going UP')
limits['j3_up'] = steps
time.sleep(0.5)

steps = move_until_enter(zero, zero, freq, 0, 0, 1, 'J3: Front arm going DOWN')
limits['j3_down'] = steps
time.sleep(0.5)

print()
print('='*50)
print('RESULTS (step commands at freq=150)')
print('='*50)
for k, v in limits.items():
    print(f'  {k:12s}: {v}')

driver.Close()
