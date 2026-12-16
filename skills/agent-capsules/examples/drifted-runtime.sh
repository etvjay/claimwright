#!/bin/sh
# expect: 1
# The same capsule with a runtime that is not pinned: the manifest cannot say what code would
# run, so validation refuses it rather than describing a runtime that might not be there.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
realm capsule validate "$here/moving-runtime.json"
