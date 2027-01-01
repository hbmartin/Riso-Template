#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
script=scripts/init_project.py
# Setup deletes the script before it finishes. Its backup can still roll back an interrupted run.
[[ -f $script ]] || script=.riso-init/before/$script
if [[ ! -f $script ]]; then
    echo 'Already initialized. Delete scripts/init-project.sh.' >&2
    exit 1
fi
exec python3 -B "$script" "$@"
