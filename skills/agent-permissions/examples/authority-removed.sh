#!/bin/sh
# expect: 0
# The same manifest with that one capability removed validates: the difference between the two
# files is the whole lesson, and the realm's own caller check is the thing that actually enforces it.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
realm capsule validate "$here/transaction-authority-removed.json"
