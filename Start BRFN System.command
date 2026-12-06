#!/bin/bash
cd "$(dirname "$0")" || exit 1
python3 -B brfn-system/start_demo.py "$@"
result=$?
if [ "$result" -ne 0 ] && [ -t 0 ]; then
    printf '\nPress Return to close this window. '
    read -r _
fi
exit "$result"
