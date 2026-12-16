#!/bin/sh
# expect: 1
# A capsule that asks for transaction authority is refused: the toolkit does not grant it, and a
# manifest that requests it cannot describe something the product is willing to run.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
realm capsule validate "$here/transaction-authority.json"
