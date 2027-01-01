"""Install a developer build or exercise an isolated, explicitly selected test target."""
import argparse
import errno
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from android import CommandFailed, REPORTS, apk_in, check_tools, coordinates, gradle, inspect, require, run, tool

RUNNER = 'androidx.test.runner.AndroidJUnitRunner'
CASES = ('seedPreferences', 'verifyAfterRestart')


def record_install(path, serial, installed, pending=None, *, create=False, emulator_avd=None):
    """Publish a complete snapshot without clobbering an earlier run's recovery record."""
    record = {'serial': serial, 'installed': installed, 'pending': pending}
    if emulator_avd is not None:
        record['emulator_avd'] = emulator_avd
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        snapshot = Path(folder) / path.name
        with snapshot.open('w') as handle:
            json.dump(record, handle)
            handle.flush()
            os.fsync(handle.fileno())
        if create:
            try:
                os.link(snapshot, path)
                return
            except OSError as error:
                if error.errno not in {errno.EPERM, errno.ENOTSUP, errno.EOPNOTSUPP, errno.ENOSYS}:
                    raise
            # Some shared filesystems have no hard links. Reserve the name exclusively
            # before replacing it with the snapshot. No install can start until then.
            path.touch(exist_ok=False)
            try:
                os.replace(snapshot, path)
            except (OSError, KeyboardInterrupt):
                path.unlink(missing_ok=True)
                raise
            return
        os.replace(snapshot, path)


def install_rejected(output):
    # Android can refuse session creation before returning an INSTALL_* result.
    # A transport error or an empty package query cannot prove an install failed.
    return bool(re.search(
        r'Failure \[INSTALL_(?:PARSE_)?FAILED_[A-Z0-9_]+(?:\]|:)'
        r'|\bSecurityException: User restriction prevents installing\b'
        r'|\bIOException: Requested internal only, but not enough space\b',
        output,
    ))


def parse_result(output, test_class, method):
    fields = {}
    events = []
    for line in output.splitlines():
        if line.startswith('INSTRUMENTATION_STATUS: '):
            name, _, value = line[24:].partition('=')
            fields[name] = value
        elif line.startswith('INSTRUMENTATION_STATUS_CODE: '):
            events.append((fields.get('class'), fields.get('test'), line.split(': ')[1]))
            fields = {}
    expected = [(test_class, method, code) for code in ('1', '0')]
    require(events == expected and output.rstrip().endswith('INSTRUMENTATION_CODE: -1')
            and re.search(r'^OK \(1 test\)\s*$', output, re.M)
            and not re.search('INSTRUMENTATION_FAILED|FAILURES!!!|Process crashed|INSTRUMENTATION_ABORTED', output),
            f'Invalid or incomplete test result for {method}:\n{output[-2000:]}')


def validate_test(xml, package):
    sections = [part for part in xml.split('E: ') if part.startswith('instrumentation ')]
    require(len(sections) == 1, 'Expected a single instrumentation')
    target = re.findall(r'android:targetPackage[^=]*="([^"]+)"', sections[0])
    runner = re.findall(r'android:name[^=]*="([^"]+)"', sections[0])
    require(package.endswith('.sandbox') and target == [package] and runner == [RUNNER],
            'Wrong instrumentation target or runner')
    return runner[0]


class Device:
    def __init__(self, serial):
        require(re.fullmatch(r'[A-Za-z0-9._:\[\]-]+', serial) and not serial.startswith('-'), 'Invalid serial')
        self.serial = serial
        self.prefix = (tool('adb'), '-s', serial)

    def adb(self, *args):
        return run(*self.prefix, *args, timeout=180).strip()

    def preflight(self):
        require(self.adb('get-state') == 'device', 'Choose an authorized, online device')
        info = {key: self.adb('shell', 'getprop', 'ro.' + key)
                for key in ('product.model', 'build.version.release', 'build.version.sdk', 'build.id')}
        require(int(info['build.version.sdk']) >= 29, 'API 29 or newer required')
        require(self.adb('shell', 'getprop', 'sys.boot_completed') == '1', 'Device is still booting')
        free = self.adb('shell', 'df', '-k', '/data').splitlines()[-1].split()
        require(int(free[3]) > 150 * 1024, 'Free 150 MiB in /data before installing')
        require('package:' in self.adb('shell', 'pm', 'path', 'android'), 'Package manager unavailable')
        print('Selected', self.serial, info, flush=True)
        return info

    def absent(self, *packages):
        listing = self.adb('shell', 'pm', 'list', 'packages', '-u')
        require('package:android' in listing.splitlines(), 'Unable to verify installed packages')
        for package in packages:
            require(f'package:{package}' not in listing.splitlines(), f'Refusing existing package: {package}')

    def install(self, apk, replace=False):
        result = self.adb('install', '-r' if replace else '-R', '-t', apk)
        if 'Success' not in result.splitlines():
            print(f'Installation failed: {result}', file=sys.stderr)
            raise CommandFailed(1, result)

    def prepare_packages(self, installed, enable):
        for name in installed:
            if enable and f'package:{name}' in self.adb('shell', 'pm', 'list', 'packages', '-d', name).splitlines():
                self.adb('shell', 'pm', 'enable', name)
            require(f'package:{name}' in self.adb('shell', 'pm', 'list', 'packages', '-e', name).splitlines(),
                    f'{name} is disabled. See docs/DEVICE-TESTING.md for devices that freeze new installs.')

    def test(self, info, enable=False, *, emulator_avd=None):
        base, namespace, _, _ = coordinates()
        package = base + '.sandbox'
        test_id = package + '.test'
        apk, tests = apk_in('debug'), apk_in('androidTest/debug')
        badging, _ = inspect(apk, package)
        require(f"launchable-activity: name='{namespace}.MainActivity'" in badging, 'Unexpected sandbox launcher')
        runner = validate_test(inspect(tests, test_id)[1], package)
        self.absent(package, test_id)
        test_class = namespace + '.RestartTest'
        reports = REPORTS / 'device'
        reports.mkdir(parents=True, exist_ok=True)
        recovery = REPORTS.parent / 'sandbox-install.json'
        installed = []
        pending = None
        record_install(recovery, self.serial, installed, create=True, emulator_avd=emulator_avd)
        try:
            for stale in ('settings.png', *(case + '.txt' for case in CASES)):
                (reports / stale).unlink(missing_ok=True)
            (reports / 'device.json').write_text(json.dumps(info, indent=2))
            for name, artifact in ((package, apk), (test_id, tests)):
                pending = name
                record_install(recovery, self.serial, installed, pending, emulator_avd=emulator_avd)
                try:
                    self.install(artifact)
                except CommandFailed as error:
                    if install_rejected(error.output):
                        pending = None
                    raise
                installed.append(name)
                pending = None
                record_install(recovery, self.serial, installed, emulator_avd=emulator_avd)
            if enable:
                # Some e-readers disable new packages asynchronously after adb install returns.
                time.sleep(3)
            for method in CASES:
                if method == 'verifyAfterRestart':
                    self.adb('shell', 'am', 'force-stop', package)
                self.prepare_packages(installed, enable)
                output = self.adb('shell', 'am', 'instrument', '-w', '-r', '-e', 'class',
                                  test_class + '#' + method, test_id + '/' + runner)
                (reports / (method + '.txt')).write_text(output.replace(self.serial, '[device]'))
                parse_result(output, test_class, method)
                print('Passed', method, flush=True)
            # Read only the Compose root drawn by the test, never the whole device display.
            image = subprocess.check_output([*self.prefix, 'exec-out', 'run-as', package, 'cat',
                                             'files/settings.png'], timeout=30)
            require(image.startswith(b'\x89PNG\r\n\x1a\n'), 'Missing test screenshot')
            (reports / 'settings.png').write_bytes(image)
        finally:
            while installed:
                name = installed[-1]
                require('Success' in self.adb('uninstall', name).splitlines(), f'Cleanup failed for {name}')
                installed.pop()
                record_install(recovery, self.serial, installed, pending, emulator_avd=emulator_avd)
            # A lost adb response leaves ownership uncertain. Keep the evidence for manual recovery.
            if pending is None:
                recovery.unlink()

    def launch(self, copy=None):
        base, namespace, _, _ = coordinates()
        package = base + '.debug' + ('.copy.' + copy if copy else '')
        apk = apk_in('debug')
        badging, _ = inspect(apk, package)
        require(f"launchable-activity: name='{namespace}.MainActivity'" in badging, 'Unexpected launcher')
        self.install(apk, replace=True)
        result = self.adb('shell', 'am', 'start', '-W', '-n', package + '/' + namespace + '.MainActivity')
        require('Status: ok' in result, result)
        print('Launched', package)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['install', 'test'])
    parser.add_argument('--serial', required=True)
    parser.add_argument('--enable-sandbox', action='store_true',
                        help='Enable only newly installed test packages on devices that freeze new apps')
    parser.add_argument('--copy', help='Named side-by-side debug install, e.g. paper')
    parser.add_argument('--emulator-avd', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.copy is not None:
        require(args.command == 'install' and re.fullmatch('[a-z][a-z0-9]{0,15}', args.copy),
                'Use --copy only for installs with 1–16 lowercase letters or digits, starting with a letter.')
    require(not args.enable_sandbox or args.command == 'test', '--enable-sandbox is for device tests only')
    check_tools()
    device = Device(args.serial)
    info = device.preflight()
    if args.command == 'install':
        options = [f'-PdebugCopy={args.copy}'] if args.copy else []
        gradle(*options, ':app:assembleDebug')
        device.launch(args.copy)
    else:
        gradle('-PisolatedDeviceTest', ':app:assembleDebug', ':app:assembleDebugAndroidTest')
        device.test(info, args.enable_sandbox, emulator_avd=args.emulator_avd)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (ValueError, IndexError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
    finally:
        manifest = REPORTS.parent / 'sandbox-install.json'
        if manifest.exists():
            print(f'Check remaining sandbox packages in {manifest}', file=sys.stderr)
