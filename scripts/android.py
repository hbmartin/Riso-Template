"""Host checks shared by the template and initialized applications."""
import argparse
import collections
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

from jdk import select_jdk

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'build/reports'
APKS = ROOT / 'app/build/outputs/apk'
POLICY = 'config/release-policy.json'
# CI and scripts/setup-machine.sh install the same packages.
PACKAGES = (ROOT / 'config/android-sdk-packages.txt').read_text().split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


class CommandFailed(SystemExit):
    """Preserve the process exit code and captured diagnostics for callers that need them."""
    def __init__(self, code, output):
        super().__init__(code)
        self.output = output or ''


def run(*cmd, timeout=120, capture=True, merge_stderr=False, text=True):
    stderr = subprocess.STDOUT if merge_stderr else subprocess.PIPE
    try:
        result = subprocess.run(cmd, cwd=ROOT, text=text, timeout=timeout, check=True,
                                stdout=subprocess.PIPE if capture else None,
                                stderr=stderr if capture else None)
        if result.stderr:
            print(os.fsdecode(result.stderr), end='', file=sys.stderr)
        return result.stdout
    except subprocess.CalledProcessError as exc:
        output = '\n'.join(os.fsdecode(stream) for stream in (exc.stdout, exc.stderr) if stream)
        print(output, file=sys.stderr)
        print(f'Failed ({exc.returncode}): {cmd[0]} {cmd[1]}', file=sys.stderr)
        raise CommandFailed(exc.returncode, output) from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f'Timed out after {timeout}s: {cmd[0]} {cmd[1]}') from exc


def sdk():
    home = os.getenv('ANDROID_HOME') or os.getenv('ANDROID_SDK_ROOT')
    local = ROOT / 'local.properties'
    if not home and local.is_file():
        match = re.search(r'^sdk.dir=(.+)$', local.read_text(), re.M)
        if match:
            home = match[1].replace('\\ ', ' ')
    require(home, 'Set ANDROID_HOME to your Android SDK or configure sdk.dir in local.properties.')
    return Path(home)


def package(kind):
    matches = [name for name in PACKAGES if name.split(';')[0] == kind]
    require(len(matches) == 1, f'List one {kind} package in config/android-sdk-packages.txt')
    return matches[0]


def installed(kind, name):
    path = sdk() / package(kind).replace(';', '/') / name
    require(path.is_file(), f'Missing {path}. Install {package(kind)} in SDK Manager.')
    return str(path)


def tool(name):
    return installed('platform-tools' if name == 'adb' else 'build-tools', name)


def check_tools():
    home = select_jdk()
    os.environ['JAVA_HOME'] = str(home)
    os.environ['PATH'] = str(home / 'bin') + os.pathsep + os.environ.get('PATH', '')
    installed('platforms', 'android.jar')
    tool('aapt2')


def gradle(*tasks):
    print('Gradle', *tasks, flush=True)
    run('./gradlew', '--console=plain', *tasks, timeout=1800, capture=False)


def coordinates():
    config = (ROOT / 'app/build.gradle.kts').read_text()
    def field(name):
        match = re.findall(r'^[ \t]*' + name + r'\s*=\s*"?([\w.-]+)"?[ \t]*(?://[^\r\n]*)?$', config, re.M)
        require(len(match) == 1, f'Cannot resolve {name} in app/build.gradle.kts')
        return match[0]
    return field('applicationId'), field('namespace'), field('versionName'), field('versionCode')


def apk_in(folder):
    apks = list((APKS / folder).glob('*.apk'))
    require(len(apks) == 1, f'Expected one APK in {folder}, found {apks}. Run ./gradlew clean and retry.')
    return apks[0]


def inspect(apk, expected):
    badging = run(tool('aapt2'), 'dump', 'badging', apk)
    require(f"package: name='{expected}'" in badging, f'Wrong APK identity, expected {expected}')
    xml = run(tool('aapt2'), 'dump', 'xmltree', apk, '--file', 'AndroidManifest.xml')
    return badging, xml


def exported_components(xml):
    """Map each component other apps can reach to its kind and the permissions that protect it."""
    def value(element, name):
        match = re.search(r'^\s*A: \S*/res/android:' + name + r'\(\w+\)=(?:"([^"]*)"|(\S+))', element, re.M)
        return match and (match[1] or match[2])
    found = {}
    for element in re.split(r'^\s*E: ', xml, flags=re.M):
        kind = element.split(maxsplit=1)[0]
        # A resource reference can turn out true, so only a literal false counts as closed.
        if (kind in {'activity', 'activity-alias', 'service', 'receiver', 'provider'}
                and value(element, 'exported') not in {None, 'false'}):
            whole = value(element, 'permission')
            sides = ('readPermission', 'writePermission') if kind == 'provider' else ()
            found[value(element, 'name')] = kind, {value(element, side) or whole for side in sides} or {whole}
    return found


def check_policy(app, namespace, permissions, xml, policy):
    require(isinstance(policy, dict) and set(policy) == {'permissions', 'exported'}
            and all(isinstance(part, dict) for part in policy.values()), f'{POLICY} needs "permissions" and "exported"')
    allowed = {name.replace('${applicationId}', app): why for name, why in policy['permissions'].items()}
    for name, why in allowed.items():
        require(isinstance(why, str) and why.strip(), f'Give a reason for {name} in {POLICY}')
    unexpected = permissions - set(allowed)
    require(not unexpected, f'Unexpected permissions: {sorted(unexpected)}. '
            f'Remove them, or add each one to {POLICY} with the reason the app needs it.')
    unused = set(allowed) - permissions
    require(not unused, f'The release no longer uses {sorted(unused)}. Remove it from {POLICY}.')

    exported = exported_components(xml)
    entries = {namespace + name if name.startswith('.') else name: entry for name, entry in policy['exported'].items()}
    for name, (kind, protection) in exported.items():
        require(name in entries, f'Other apps can reach the {kind} {name}. Set android:exported="false" unless one has to. '
                'Broadcasts from Android itself still arrive. '
                f'Otherwise add it to {POLICY} with its permission or the reason it is open.')
        entry = entries[name]
        require(isinstance(entry, dict) and set(entry) in ({'permission', 'reason'}, {'open'})
                and all(isinstance(text, str) and text.strip() for text in entry.values()),
                f'Describe {name} in {POLICY} with "permission" and "reason", or with "open"')
        permission = entry.get('permission')
        require(not permission or protection == {permission},
                f'The {kind} {name} needs android:permission="{permission}", as {POLICY} says')
    unused = set(entries) - set(exported)
    require(not unused, f'Other apps can no longer reach {sorted(unused)}. Remove it from {POLICY}.')


def inspect_release(apk, graph):
    app, namespace, version, code = coordinates()
    badging, xml = inspect(apk, app)
    require(f"versionCode='{code}'" in badging and f"versionName='{version}'" in badging, 'Version mismatch')
    require(f"launchable-activity: name='{namespace}.MainActivity'" in badging, 'Wrong launcher')
    require('application-debuggable' not in badging and 'android:debuggable' not in xml, 'Debuggable APK')
    require(re.search(r'android:allowBackup[^=]*=(?:\(type 0x12\))?(?:0x0|false)\b', xml), 'Backup policy changed')
    permissions = set(re.findall(r"uses-permission[^:]*: name='([^']+)'", badging))
    check_policy(app, namespace, permissions, xml, json.loads((ROOT / POLICY).read_text()))
    require('FAILED' not in graph and 'releaseRuntimeClasspath' in graph, 'Unresolved release dependencies')
    for denied in ('com.google.android.gms:', 'com.google.firebase:', 'com.google.mlkit:', 'ui-test-manifest',
                   'androidx.compose.ui:ui-tooling:', 'org.robolectric:'):
        require(denied not in graph, 'Unexpected dependency: ' + denied)
    mapping = ROOT / 'app/build/outputs/mapping/release/mapping.txt'
    require(mapping.is_file() and mapping.stat().st_size, 'Missing R8 mapping')
    require('diagnostics.Inspector' not in mapping.read_text(), 'Diagnostic classes found')
    with zipfile.ZipFile(apk) as archive:
        for path in archive.namelist():
            require(not path.endswith(('.dll', '.dylib', '.jnilib')) and not path.startswith('native/'),
                    f'Unexpected desktop library: {path}')
            if path.endswith('.dex'):
                data = archive.read(path)
                for marker in (b'Back to settings', b'Simulated settings', b'Long item for testing', b'PagingExample', b'open_item'):
                    require(marker not in data, 'Debug fixture in release APK')
    print(f'Checked {apk.name}: {app} {version} ({code}), launcher, backup, exports, permissions, R8, runtime graph.')


def git_files(*args):
    # Names can hold any byte except NUL. Text mode would reject some and change carriage returns.
    names = run('git', 'ls-files', '-z', *args, text=False).split(b'\0')
    return [os.fsdecode(name) for name in names if name]


def nested_inputs(directory):
    # Git reports a nested repository as a single directory, even if it contains
    # only notes. Inspect its files without running Git there or following links.
    for entry in (ROOT / directory).iterdir():
        if entry.name in {'.git', '.DS_Store'}:
            continue
        path = directory / entry.name
        if not entry.is_symlink() and entry.is_dir():
            yield from nested_inputs(path)
        elif 'src' in path.parts or entry.name.endswith(('.gradle', '.gradle.kts')):
            yield path
        elif entry.is_dir() and not entry.resolve().is_relative_to(ROOT.resolve()):
            # Gradle follows links, but no check covers a directory outside this checkout.
            yield path


def generated_output(path, tracked):
    for project in path.parents:
        if project / 'build.gradle' in tracked or project / 'build.gradle.kts' in tracked:
            folder, *parts = path.relative_to(project).parts
            # Keep checking direct build/src and build/build.gradle* inputs:
            # the directory itself could be a module named "build".
            if folder != 'build' or not parts or parts[0] == 'src':
                return False
            # Committed files make build/<name> a module instead of a generator's output.
            if project / 'build' / parts[0] in tracked:
                return False
            return parts[:2] == ['kotlin-dsl', 'plugins-blocks'] or 'src' in parts[1:-1]
    return False


def ignored_project_input():
    ignored = git_files('--others', '--ignored', '--exclude-standard', '--',
                        ':(glob)**/src/**', ':(glob)**/*.gradle', ':(glob)**/*.gradle.kts',
                        ':(exclude,glob)**/.DS_Store', ':(exclude,glob).riso-stage-*/**')
    if not ignored:
        return None
    files = [Path(name) for name in git_files('--cached')]
    tracked = {*files, *(folder for path in files for folder in path.parents)}
    for name in ignored:
        path = Path(name)
        candidates = nested_inputs(path) if name.endswith('/') else (path,)
        for candidate in candidates:
            if not generated_output(candidate, tracked):
                return candidate
    return None


def clean_commit():
    if not (ROOT / '.git').exists() or run('git', 'status', '--porcelain', '--untracked-files=normal').strip():
        return None
    ignored = ignored_project_input()
    if ignored:
        # A name can contain terminal control codes. Print them escaped.
        print(f'Ignored project input prevents signing: {str(ignored)!r}', file=sys.stderr)
        return None
    return run('git', 'rev-parse', 'HEAD').strip()


def release():
    stamp = REPORTS / 'checked-apk.txt'
    stamp.unlink(missing_ok=True)
    commit = clean_commit()
    gradle(':app:assembleRelease')
    graph = run('./gradlew', '--console=plain', ':app:dependencies', '--configuration',
                'releaseRuntimeClasspath', timeout=600)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / 'release-dependencies.txt').write_text(graph)
    apk = apk_in('release')
    inspect_release(apk, graph)
    if commit and commit == clean_commit():
        checksum = hashlib.sha256(apk.read_bytes()).hexdigest()
        stamp.write_text(f'{commit} {checksum}\n')
    else:
        print('Signing requires a clean Git checkout. No signing record written.')


def summarize(command):
    REPORTS.mkdir(parents=True, exist_ok=True)
    log = REPORTS / 'verification.log'
    print('Full verification log', log, flush=True)
    # Unbuffered, so these scripts' own messages keep their place among the output of the tools they start.
    with log.open('w', encoding='utf-8') as output, subprocess.Popen(
            command, cwd=ROOT, env=dict(os.environ, PYTHONUNBUFFERED='1'), stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, errors='replace') as process:
        # A failure the patterns below do not know, such as one of these scripts' own messages, ends the output.
        hidden = collections.deque(maxlen=15)
        for line in process.stdout:
            output.write(line)
            output.flush()
            if line.startswith(('Gradle ', 'Checked ', 'FAILURE:', 'e:', 'BUILD FAILED')) or re.search(
                    r'FAILED|[Tt]imed out|TestTimedOutException|^ERROR:|^FAIL:|: Error:', line):
                print(line, end='', flush=True)
            elif line.strip():
                hidden.append(line)
        status = process.wait()
    if status:
        print(*hidden, sep='', end='', flush=True)
        print(f'Verification failed ({status}). See {log}', file=sys.stderr)
    else:
        print('Verification passed.')
    return status


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['release', 'verify'])
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--summary', action='store_true', help='Save full output and print progress and failures')
    parser.add_argument('--workers', type=int, choices=range(1, 5), help='Maximum parallel host test processes')
    args = parser.parse_args()
    if args.summary:
        command = [sys.executable, '-B', __file__, args.command]
        if args.quick:
            command.append('--quick')
        if args.workers:
            command.extend(('--workers', str(args.workers)))
        raise SystemExit(summarize(command))
    check_tools()
    if args.command == 'release':
        release()
        return
    # A separate build reports style problems before any test runs. Tasks in one build can overlap.
    gradle(':app:detektDebug', ':app:detektDebugUnitTest')
    workers = [f'-PhostTestWorkers={args.workers}'] if args.workers else []
    gradle(*workers, ':app:testDebugUnitTest', ':app:assembleDebug')
    if args.quick:
        return
    run(sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'scripts/tests', '-v',
        timeout=300, capture=False)
    gradle(':app:lintDebug', ':app:detektMain', ':app:detektDebugAndroidTest', ':app:detektDebugScreenshotTest',
           ':app:validateDebugScreenshotTest', ':app:assembleDebugAndroidTest')
    release()


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        sys.exit(str(error))
