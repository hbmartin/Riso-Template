"""Boot a temporary AVD. Never reuse a running emulator or a developer's AVD."""
import argparse
import json
import os
import platform
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from android import REPORTS, ROOT, CommandFailed, check_tools, require, run, sdk, tool


def free_port(serials):
    for port in range(5554, 5682, 2):
        if f'emulator-{port}' in serials:
            continue
        with socket.socket() as console, socket.socket() as bridge:
            try:
                console.bind(('127.0.0.1', port))
                bridge.bind(('127.0.0.1', port + 1))
            except OSError:
                continue
            return port
    raise ValueError('No available emulator port pair.')


def wait_for_boot(process, adb, name, log):
    deadline = time.monotonic() + 300
    while process.poll() is None and time.monotonic() < deadline:
        try:
            boot = subprocess.run([*adb, 'shell', 'getprop', 'sys.boot_completed'],
                                  text=True, capture_output=True, timeout=8)
            if boot.returncode == 0 and boot.stdout.strip() == '1':
                owner = run(*adb, 'emu', 'avd', 'name', timeout=10).splitlines()
                require(process.poll() is None and owner and owner[0] == name,
                        'Unexpected emulator on the selected port. No tests started.')
                return
        except subprocess.TimeoutExpired:
            pass
        time.sleep(2)
    raise ValueError(f'Emulator exited or did not boot within five minutes. See {log}')


def recovery():
    return REPORTS.parent / 'sandbox-install.json'


def run_tests(serial, name, limit=1800):
    """Run the device tests. If they are cut short, let them uninstall before the emulator stops."""
    # A session of their own, so an interrupt from the terminal reaches them once, from here.
    tests = subprocess.Popen(['scripts/device-test.sh', '--serial', serial, '--emulator-avd', name],
                             cwd=ROOT, start_new_session=True)
    try:
        status = tests.wait(timeout=limit)
    except (KeyboardInterrupt, subprocess.TimeoutExpired) as stop:
        tests.send_signal(signal.SIGINT)
        try:
            tests.wait(timeout=60)
        except (KeyboardInterrupt, subprocess.TimeoutExpired):
            # Its Gradle and adb children are in the same group and must not outlive the emulator.
            os.killpg(tests.pid, signal.SIGKILL)
            tests.wait()
        if isinstance(stop, subprocess.TimeoutExpired):
            raise ValueError(f'Timed out after {limit}s: scripts/device-test.sh') from stop
        raise
    if status:
        print(f'Failed ({status}): scripts/device-test.sh --serial', file=sys.stderr)
        raise CommandFailed(status, '')


def forget(serial, name):
    """Drop the record of a cut-short test on this emulator. Its packages go with the temporary AVD."""
    path = recovery()
    try:
        record = json.loads(path.read_text())
    except (OSError, ValueError):
        return
    if isinstance(record, dict) and record.get('serial') == serial and record.get('emulator_avd') == name:
        path.unlink(missing_ok=True)
        print('Removed', path, 'for the deleted emulator', serial, flush=True)


def exercise(emulator, name, port, screen, env):
    serial = f'emulator-{port}'
    adb = (tool('adb'), '-s', serial)
    REPORTS.mkdir(parents=True, exist_ok=True)
    log = REPORTS / 'emulator.log'
    print('Starting', serial, 'log', log, flush=True)
    with log.open('w') as output:
        process = subprocess.Popen([emulator, '-avd', name, '-port', str(port), '-no-window',
                                    '-gpu', 'swiftshader', '-no-snapshot', '-no-audio', '-no-boot-anim'],
                                   env=env, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            wait_for_boot(process, adb, name, log)
            if screen != 'phone':
                size = '2000x1450' if screen == 'wide' else '1120x2000'
                run(*adb, 'shell', 'wm', 'size', size)
                run(*adb, 'shell', 'wm', 'density', '280')
                run(*adb, 'shell', 'settings', 'put', 'system', 'font_scale', '2')
            run_tests(serial, name)
        finally:
            # Only stop the process group we started, even if another AVD won a port race.
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=10)
            forget(serial, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--screen', choices=('phone', 'wide', 'tall'), default='phone')
    parser.add_argument('--api', choices=('29', '37.0'), default='37.0')
    args = parser.parse_args()
    check_tools()
    # The device tests refuse to start over this record. Say so before booting anything.
    require(not recovery().exists(), f'{recovery()} belongs to a running or interrupted device test. '
            'Wait for it to finish or follow the recovery steps in docs/DEVICE-TESTING.md.')
    root = sdk().resolve()
    abi = {('Darwin', 'arm64'): 'arm64-v8a', ('Linux', 'x86_64'): 'x86_64'}.get(
        (platform.system(), platform.machine()))
    require(abi, 'Use Apple Silicon or x86-64 Linux with virtualization enabled.')
    image = f'system-images;android-{args.api};default;{abi}'
    emulator = root / 'emulator/emulator'
    manager = root / 'cmdline-tools/latest/bin/avdmanager'
    if not manager.is_file():
        manager = shutil.which('avdmanager')
    require(manager and emulator.is_file() and (root / image.replace(';', '/')).is_dir(),
            f'Install Android command-line tools, emulator and "{image}" in {root}.')
    serials = {line.split()[0] for line in run(tool('adb'), 'devices').splitlines() if line}
    with tempfile.TemporaryDirectory(prefix='risoavd') as folder:
        name = Path(folder).name
        env = dict(os.environ, ANDROID_AVD_HOME=folder, ANDROID_HOME=str(root), ANDROID_SDK_ROOT=str(root))
        # Standalone command-line tools otherwise look for images under their own install path.
        parents = Path(manager).resolve().parents
        if len(parents) < 4 or parents[3] != root:
            env['AVDMANAGER_OPTS'] = shlex.quote(f'-Dcom.android.sdkmanager.toolsdir={root}/cmdline-tools/latest')
        subprocess.run([manager, 'create', 'avd', '-n', name, '-k', image, '--device', 'pixel_6'],
                       env=env, input=b'no\n', check=True, timeout=90)
        exercise(emulator, name, free_port(serials), args.screen, env)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
