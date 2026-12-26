#!/usr/bin/env bash
# Builds all modules of a Moodle and compares them with the build that Moodle ships.
# Usage: tests/compare_with_moodle.sh <clean git checkout of Moodle>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
moodle="$(cd "$1" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

mkdir "$work/mine" "$work/moodle"
cd "$moodle"
{
    find . -path ./node_modules -prune -o -path ./vendor -prune -o -path '*/amd/*' -name '*.js' -print
    find . -path ./node_modules -prune -o -path ./vendor -prune -o -name subplugins.json -print
    find . -maxdepth 5 -path ./node_modules -prune -o -path ./vendor -prune -o -name version.php -print
    ls -d lib/components.json lib/moodlelib.php public/lib/moodlelib.php 2>/dev/null || true
} > "$work/list"
tar -cf - -T "$work/list" | tar -xf - -C "$work/moodle"
tar -cf - -T "$work/list" | tar -xf - -C "$work/mine"
find "$work/mine" -path '*/amd/build/*' -name '*.js' -delete

python3 "$here/../build_moodle_amd.py" "$work/mine" 2> "$work/log" || { grep -v INFO "$work/log"; exit 1; }
tail -1 "$work/log"
if grep WARNING "$work/log"; then exit 1; fi
node "$here/compare.js" "$work/mine" "$work/moodle"
