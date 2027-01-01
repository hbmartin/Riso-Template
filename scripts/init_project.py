"""One-time project initialization. The last atomic replace installs a tiny identity check."""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = 'me.haroldmartin.einkapp'
SOURCE = BASE.replace('.', '/')
REFERENCE = re.compile(r'\b(?:' + re.escape(BASE) + '|' + re.escape(SOURCE) + r')\b')
INVENTORY = Path('scripts/template-files.json')
SCRIPT = Path('scripts/init_project.py')
JOURNAL = Path('.riso-init')
RECORD = Path('.riso.json')
GRADLE = Path('app/build.gradle.kts')
SETTINGS = Path('settings.gradle.kts')
STRINGS = Path('app/src/main/res/values/strings.xml')
README = Path('README.md')
AGENTS = Path('AGENTS.md')
CHANGELOG = Path('CHANGELOG.md')
AGENT_SETUP = re.compile(
    r'^<!-- begin template setup -->\r?\n.*?^<!-- end template setup -->(?:\r?\n|$)(?:\r?\n)?',
    re.M | re.S,
)
REMOVE = {Path(name) for name in (
    '.github/workflows/template.yml', 'scripts/tests/test_init.py', 'scripts/test-template.sh',
    'scripts/record-template.py', 'scripts/tests/replace_items.py',
)} | {CHANGELOG}
KEYWORDS = set("""
abstract actual annotation as assert boolean break byte by case catch char class companion const
constructor continue crossinline data default delegate do double dynamic else enum expect extends
external false field file final finally float for fun get goto if implements import in infix init
inline inner instanceof int interface internal is lateinit long native new noinline null object open
operator out override package param permits private protected public receiver record reified return
sealed set setparam short static strictfp super suspend switch synchronized tailrec this throw throws
transient true try typealias typeof val var vararg void volatile when where while yield
""".split())

STUB = b'''"""Verify identity on repeat runs. The template generator has been removed."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
if sys.argv[1:] == ["--rollback"]:
    backup = Path(".riso-init/before/scripts/init_project.py")
    if (not backup.is_file() or backup.resolve() != backup.absolute()
            or hashlib.sha256(backup.read_bytes()).hexdigest() != "GENERATOR_DIGEST"):
        parser.error("No intact interrupted initialization to roll back.")
    os.execv(sys.executable, [sys.executable, "-I", "-B", str(backup), "--rollback"])

parser.add_argument("--name", required=True)
parser.add_argument("--package", required=True)
if any(arg == "--sample" or arg.startswith("--sample=") for arg in sys.argv[1:]):
    parser.error("The Items starter is automatic. Retry without --sample empty.")
parser.add_argument("--dry-run", action="store_true")
args = parser.parse_args()
saved = json.loads(Path(".riso.json").read_text(encoding="utf-8"))
if (args.name, args.package) != (saved["name"], saved["package"]):
    parser.error("Already initialized with a different identity. No files changed.")
print("Already initialized")
'''


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def safe(path):
    check(not path.is_absolute() and '..' not in path.parts and path.parts and
          path.parts[0] not in {'.git', '.gradle'}, f'Unsafe path: {path}')
    for part in (path, *path.parents):
        check(not part.is_symlink(), f'Symlink on managed path: {part}')
    return path


def contents(path):
    return safe(path).read_bytes() if path.exists() or path.is_symlink() else None


def validate(name, package):
    check(name.strip() and name.isprintable() and name == name.strip(), 'Supply a nonempty name without outer spaces.')
    parts = package.split('.')
    check(len(parts) >= 2 and package != BASE and not package.startswith(BASE + '.')
          and not package.startswith('com.example.') and package not in {'com.example', 'your.package'},
          'Choose a unique dotted package instead of a placeholder.')
    # Match Detekt's PackageNaming and ktlint's PackageName before moving sources.
    for index, part in enumerate(parts):
        pattern = '[a-z]+' if index == 0 else '[a-z][a-z0-9]*'
        check(re.fullmatch(pattern, part) and part not in KEYWORDS,
              f'Invalid package segment or reserved word: {part!r}')


def unique(pattern, text, replacement, path):
    matches = list(re.finditer(pattern, text, re.M))
    check(len(matches) == 1, f'Expected one unambiguous identity field in {path}: {pattern}')
    start, end = matches[0].span(1)
    return text[:start] + replacement + text[end:]


def intro(text):
    match = re.search(r'\A# Riso Template\n.*?^<!-- end template -->\n', text, re.M | re.S)
    check(match, 'Missing template introduction in README.md')
    return match[0]


def render(path, text, name, package, manifest):
    if path == GRADLE:
        for key in ['namespace', 'applicationId']:
            check(len(re.findall(r'^\s*' + key + r'\s*=', text, re.M)) == 1, f'Ambiguous {key} in {path}')
            text = unique(r'^\s*' + key + r'\s*=\s*"(' + re.escape(BASE) + r')"[ \t]*(?://.*)?$', text, package, path)
    elif path == SETTINGS:
        check(len(re.findall(r'^\s*rootProject\.name\s*=', text, re.M)) == 1, 'Ambiguous Gradle project name')
        slug = re.sub('[^a-z0-9]+', '-', name.lower()).strip('-') or package.replace('.', '-')
        text = unique(r'^\s*rootProject\.name\s*=\s*"(eink-app-template)"[ \t]*(?://.*)?$', text, slug, path)
    elif path == STRINGS:
        attrs = r'<string name="app_name" translatable="false" formatted="false">'
        label = name.replace('\\', '\\\\').replace('"', '\\"').replace("'", "\\'")
        text = unique(attrs + r'(Riso Template)</string>', text, '"' + html.escape(label, quote=False) + '"', path)
        entries = ET.fromstring(text).findall("string[@name='app_name']")
        check(len(entries) == 1, 'Conflicting app labels')
    elif path == README:
        header = intro(text)
        check(digest(header.encode()) == manifest['intro'], 'Edited README template introduction would be removed')
        title = re.sub(r'([\\*_\x60\[\]#!|])', r'\\\1', html.escape(name, quote=False))
        text = f'# {title}\n\nAndroid application `{package}`.\n' + text[len(header):]
    elif path == AGENTS:
        return AGENT_SETUP.sub('', text, count=1).encode()
    elif path.suffix == '.kt':
        if SOURCE in path.as_posix():
            expected = BASE + ''.join('.' + part for part in path.parent.as_posix().split(SOURCE, 1)[1].split('/') if part)
            declarations = re.findall(r'^\s*package\s+([\w.]+)', text, re.M)
            check(declarations == [expected], f'Unexpected package in {path}')
        text = re.sub(r'^([ \t]*(?:package|import)[ \t]+)' + re.escape(BASE) + r'(?=\.|\s|$)',
                      lambda match: match[1] + package, text, flags=re.M)
        # Changing the package can move project imports across library imports.
        # Reorder only a contiguous block of plain imports, preserving any inline annotations.
        def ordered(match):
            lines = match[0].splitlines()
            def group(line):
                return (line.startswith(('import java.', 'import javax.', 'import kotlin.', 'import kotlinx.')), line)
            return '\n'.join(sorted(lines, key=group)) + '\n'
        text = re.sub(r'^(?:import [a-zA-Z0-9_.*]+\n)+', ordered, text, flags=re.M)
    check(not REFERENCE.search(text), f'Unrecognized reference to the template package in {path}')
    return text.encode()


def plan(name, package):
    validate(name, package)
    check(safe(Path('gradle/wrapper/gradle-wrapper.jar')).is_file(), 'Missing Gradle wrapper')
    inventory = safe(INVENTORY).read_bytes()
    manifest = json.loads(inventory)
    check(manifest['schema'] == 1, 'Unsupported template inventory')
    files = {safe(Path(key)) for key in manifest['files']}
    identity_files = {GRADLE, SETTINGS, STRINGS, README}
    retired_files = REMOVE | {SCRIPT}
    check(identity_files | retired_files <= files, 'Incomplete template inventory')
    sources = {p for p in files if p.suffix == '.kt'}
    for extra in set(safe(Path('app/src')).rglob('*.kt')) - sources:
        check(not REFERENCE.search(str(extra)) and not REFERENCE.search(safe(extra).read_text()),
              f'Additional Kotlin file needs a package decision: {extra}')
    changes = {}
    for path in sorted(files - retired_files):
        check(path in identity_files or path in sources or path == AGENTS, f'Unknown managed path: {path}')
        if path == AGENTS and not path.exists():
            continue
        data = safe(path).read_bytes()
        target = safe(Path(str(path).replace(SOURCE + '/', package.replace('.', '/') + '/')))
        rendered = render(path, data.decode(), name, package, manifest)
        if target != path:
            check(not target.exists() and target not in changes, f'Destination collision: {target}')
            changes[target] = (None, rendered, path.stat().st_mode)
            changes[path] = (data, None, path.stat().st_mode)
        elif data != rendered:
            changes[path] = (data, rendered, path.stat().st_mode)
    identity = dict(template=manifest['version'], schema=1, profile='items', name=name, package=package)
    check(not safe(RECORD).exists(), 'Existing initialization record')
    changes[RECORD] = (None, (json.dumps(identity, ensure_ascii=False, indent=2) + '\n').encode(), 0o644)
    for path in sorted(REMOVE):
        if path == CHANGELOG and not path.exists():
            continue
        data = safe(path).read_bytes()
        check(path != CHANGELOG or digest(data) == manifest['files'][str(path)],
              f'Edited {path} would be removed. Rename it, then rename it back after initialization')
        changes[path] = (data, None, path.stat().st_mode)
    changes[INVENTORY] = (inventory, None, INVENTORY.stat().st_mode)
    script = safe(SCRIPT).read_bytes()
    changes[SCRIPT] = (script, STUB.replace(b'GENERATOR_DIGEST', digest(script).encode()), SCRIPT.stat().st_mode)
    return changes


def replace(path, staged):
    if staged is None:
        path.unlink()
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged, path)


def retire_journal():
    # Commit the outcome with one same-filesystem rename. Interrupted deletion
    # can leave ignored scratch files, never a half-deleted recovery journal.
    with tempfile.TemporaryDirectory(dir=Path.cwd(), prefix='.riso-stage-') as scratch:
        JOURNAL.rename(Path(scratch) / 'retired')


def rollback():
    journal = json.loads(safe(JOURNAL / 'plan.json').read_bytes())
    active = safe(JOURNAL / 'active').is_file()
    directories = [safe(Path(name)) for name in journal['directories']]
    restore = []
    # Check the entire plan before changing even the launcher or identity.
    for entry in reversed(journal['files']):
        path = safe(Path(entry['path']))
        current = digest(contents(path))
        if not active:
            # A replacement consumes its staged payload, even if a subsequent edit
            # hides the installed content. Keep the backups if activation is ambiguous.
            intact = entry['after'] is None or digest(contents(JOURNAL / 'after' / path)) == entry['after']
            check(intact and current != entry['after'],
                  f'Missing active marker with possible changes in {path}. Preserving recovery files.')
            continue
        if current == entry['before']:
            continue  # Never applied or already restored by an interrupted rollback.
        check(current == entry['after'], f'New edits in {path}. Resolve them before retrying --rollback.')
        backup = None
        if entry['before'] is not None:
            backup = safe(JOURNAL / 'before' / path)
            check(digest(contents(backup)) == entry['before'], f'Invalid or missing backup for {path}')
        restore.append((path, backup, entry))

    for path, backup, entry in restore:
        check(digest(contents(path)) == entry['after'], f'Changed during rollback: {path}')
        if backup is not None:
            check(digest(contents(backup)) == entry['before'], f'Changed backup for {path}')
        replace(path, backup)
    for directory in sorted(directories if active else [], key=lambda p: -len(p.parts)):
        if safe(directory).is_dir() and not any(directory.iterdir()):
            directory.rmdir()
    retire_journal()
    print('Rolled back initialization.')


def apply(changes):
    entries, directories = [], set()
    # The journal appears atomically, before the first mutation. It lives outside Gradle outputs.
    with tempfile.TemporaryDirectory(dir=Path.cwd(), prefix='.riso-stage-') as scratch:
        stage = Path(scratch) / 'transaction'
        for path, (before, after, mode) in changes.items():
            check(contents(path) == before, f'Changed during preflight: {path}')
            entries.append(dict(path=str(path), before=digest(before), after=digest(after)))
            directories.update(str(parent) for parent in path.parents if not parent.exists())
            for side, data in [('before', before), ('after', after)]:
                if data is not None:
                    dest = stage / side / path
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(data)
                    dest.chmod(stat.S_IMODE(mode))
        (stage / 'plan.json').write_text(json.dumps(dict(files=entries, directories=sorted(directories))))
        check(not safe(JOURNAL).exists(), 'Another initialization is running')
        stage.rename(JOURNAL)
    # A different run may have completed between staging and claiming the journal.
    # Never restore another run's output just because it matches our intended changes.
    try:
        for path, (before, _, _) in changes.items():
            check(contents(path) == before, f'Changed during staging: {path}')
        (JOURNAL / 'active').touch(exist_ok=False)
    except (Exception, KeyboardInterrupt):
        retire_journal()
        raise
    try:
        for path, (before, after, _) in changes.items():
            check(contents(path) == before, f'File changed before apply: {path}')
            replace(path, JOURNAL / 'after' / path if after is not None else None)
    except (Exception, KeyboardInterrupt):
        rollback()
        raise
    retire_journal()
    for path, (_, after, _) in changes.items():
        if after is None and path.suffix == '.kt':
            for parent in path.parents:
                if parent.name == 'kotlin' or not parent.is_dir() or any(parent.iterdir()):
                    break
                parent.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name')
    parser.add_argument('--package')
    if any(arg == '--sample' or arg.startswith('--sample=') for arg in sys.argv[1:]):
        parser.error('The Items starter is automatic. Retry without --sample empty.')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--rollback', action='store_true')
    args = parser.parse_args()
    if args.rollback:
        check(not (args.dry_run or args.name or args.package), 'Use --rollback by itself.')
        check(safe(JOURNAL).is_dir(), 'No interrupted operation.')
        rollback()
        return
    check(not safe(JOURNAL).exists(), 'Unfinished initialization. Run scripts/init-project.sh --rollback.')
    check(args.name and args.package, 'Provide --name and --package.')
    changes = plan(args.name, args.package)
    print(f'{args.name} (Items)')
    for suffix in ('', '.debug', '.sandbox', '.sandbox.test'):
        print(args.package + suffix)
    for path, (before, after, _) in changes.items():
        print('add' if before is None else 'remove' if after is None else 'edit', path)
    if not shutil.which('java') and not os.getenv('JAVA_HOME'):
        print('Missing JDK 21. Set JAVA_HOME.')
    if not (os.getenv('ANDROID_HOME') or os.getenv('ANDROID_SDK_ROOT') or Path('local.properties').exists()):
        print('Set ANDROID_HOME before building.')
    if not shutil.which('adb'):
        print('For devices, install Android SDK platform-tools and add adb to PATH.')
    print('Run ./scripts/verify.sh --quick and ./scripts/install-debug.sh --serial SERIAL after setup.')
    print('After your first working feature, follow the onboarding review in AGENTS.md.')
    if args.dry_run:
        print('Dry run. No files changed.')
        return
    apply(changes)
    print('Initialized', args.package)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, ET.ParseError) as error:
        sys.exit(str(error))
