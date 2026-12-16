#!/bin/sh
# expect: 0
# The keeper remembers the windows it already requested: the policy says skip, so a
# restart, a second keeper, or a retry cannot open the same job twice.
set -e
here=$(cd "$(dirname "$0")" && pwd)
now=1797336000
interval=3600
python3 "$here/../../../scheduler.py" --interval "$interval" --now "$now" --existing "$((now / interval))"
