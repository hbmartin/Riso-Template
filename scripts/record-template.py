"""Refresh the reviewed inventory after changing the template source."""
import json
from pathlib import Path

from init_project import AGENTS, GRADLE, INVENTORY, README, REMOVE, SCRIPT, SETTINGS, STRINGS, digest, intro

files = {AGENTS, GRADLE, README, SCRIPT, SETTINGS, STRINGS} | REMOVE | set(Path('app/src').rglob('*.kt'))
record = dict(schema=1, version="0.1.0", intro=digest(intro(README.read_text()).encode()),
              files={str(path): digest(path.read_bytes()) for path in sorted(files)})
INVENTORY.write_text(json.dumps(record, indent=2) + '\n')
