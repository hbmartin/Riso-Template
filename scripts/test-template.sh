#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s scripts/tests -p test_init.py -v
if [[ ${1:-} != --build ]]; then exit 0; fi
workspace=$(mktemp -d)
trap 'rm -rf "$workspace"' EXIT
sdk_path() {
    python3 -c 'import sys; sys.path.insert(0, "scripts"); from android import sdk; print(sdk().resolve())'
}
generate() (
    # Copies exclude local.properties. Give Gradle just one canonical SDK path.
    ANDROID_HOME=$(sdk_path)
    export ANDROID_HOME
    unset ANDROID_SDK_ROOT
    python3 -c 'import sys; sys.path.insert(0, "scripts/tests"); from test_init import copy_project; copy_project(sys.argv[1])' "$workspace/Generated $2"
    cd "$workspace/Generated $2"
    scripts/init-project.sh --name "$1" --package "$2" "${@:3}" --dry-run
    scripts/init-project.sh --name "$1" --package "$2" "${@:3}"
    scripts/verify.sh
    python3 - "$1" "$2" <<'PY'
from pathlib import Path
import os
import re
import sys

sys.path.insert(0, 'scripts')
from android import apk_in, inspect, require

label, package = sys.argv[1:]
require('ANDROID_SDK_ROOT' not in os.environ, 'The generated build inherited a second SDK path')
badging, _ = inspect(apk_in('debug'), package + '.debug')
require(f"application-label:'{label}'" in badging.splitlines(), 'Unexpected app label')
test_xml = inspect(apk_in('androidTest/debug'), package + '.debug.test')[1]
require(re.findall(r'android:targetPackage[^=]*="([^"]+)"', test_xml) == [package + '.debug'],
        'Unexpected debug test target')

if package == 'me.example.fieldnotes':
    home = Path('app/src/main/kotlin', *package.split('.'), 'Home.kt')
    text = home.read_text().replace('import androidx.compose.ui.res.stringResource\n', '')
    welcome = 'Text(stringResource(R.string.welcome))'
    require(text.count(welcome) == 1, 'Update the feature replacement test')
    home.write_text(text.replace(welcome, 'Text("No notes yet")'))
PY
    if [[ $2 == me.example.fieldnotes ]]; then
        ./gradlew :app:assembleDebug :app:testDebugUnitTest
    fi
)
generate "Field Notes" me.example.fieldnotes
# Exercise the legacy environment through a symlink. AGP rejects two spellings of the same SDK.
ln -s "$(sdk_path)" "$workspace/sdk"
# Do not prefix a function call with these assignments. Bash can reveal an
# older exported value when the function unsets a temporary assignment.
export ANDROID_HOME="$workspace/sdk" ANDROID_SDK_ROOT="$workspace/sdk"
generate "L'été & Ink" org.example.paper.reader --sample empty
