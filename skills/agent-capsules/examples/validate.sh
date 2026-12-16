#!/bin/sh
# expect: 0
# The shipped capsule validates: purpose, pinned runtime, schemas, fixtures, no transaction
# authority and no custody. A valid manifest is not an authorization — nothing is run here.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
realm capsule validate "$here/capsule.json"
