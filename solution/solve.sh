#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cp "$HERE/reference_solver.py" /app/planner/src/planner.py
chmod +x /app/planner/src/planner.py /app/planner/bin/planner
