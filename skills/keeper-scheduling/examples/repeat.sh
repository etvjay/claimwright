#!/bin/sh
# expect: 1
# The failing example: the same window, with no memory of what is already on chain.
# The policy answers "request", so this keeper would open a second job for a window
# that already has one. The script exits 1 because that answer is the failure.
set -u
here=$(cd "$(dirname "$0")" && pwd)
now=1797336000
interval=3600
answer=$(python3 "$here/../../../scheduler.py" --interval "$interval" --now "$now")
echo "$answer"
case "$answer" in
  *action=skip*) echo "ok: this window already has a job"; exit 0 ;;
  *) echo "FAIL: a keeper with no window history repeats a job that exists"; exit 1 ;;
esac
