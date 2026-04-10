#!/bin/bash
# Run pytest with Isaac Sim's Python, stripping system Jazzy packages
# that crash due to Python 3.12/3.11 ABI mismatch.
#
# Usage (inside Docker):
#   bash scripts/run_tests.sh                          # all tests
#   bash scripts/run_tests.sh tests/test_ooda_integration.py -v  # specific file

# Remove system Jazzy from PYTHONPATH before pytest discovers plugins
export PYTHONPATH=$(echo "$PYTHONPATH" | tr ':' '\n' | grep -v "python3.12" | tr '\n' ':')

exec /isaac-sim/python.sh -m pytest "$@"
