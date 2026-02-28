#!/bin/bash
# Dum-E self-test — run ROM sequence and report result.
# Intended for HA shell_command via SSH:
#   ssh shane@workstation '/home/shane/Code/open-dobot/application/python/self-test.sh'
#
# Exit codes: 0 = pass, 1 = fail
# Stdout: short summary suitable for TTS

cd /home/shane/Code/open-dobot/application/python

output=$(python3 range-of-motion.py 2>&1)
rc=$?

if [ $rc -ne 0 ]; then
    echo "Dum-E self test failed. Python error."
    exit 1
fi

total=$(echo "$output" | grep -c '^\s*\[')
blocked=$(echo "$output" | grep -c 'BLOCKED')
executed=$((total - blocked))

if echo "$output" | grep -q 'TEST COMPLETE'; then
    if [ "$blocked" -eq 0 ]; then
        echo "Dum-E self test passed. All ${total} waypoints executed successfully."
        exit 0
    else
        echo "Dum-E self test completed with ${blocked} blocked waypoints out of ${total}. ${executed} executed."
        exit 0
    fi
else
    echo "Dum-E self test did not complete. Check arm and power."
    exit 1
fi
