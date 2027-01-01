import errno
import io
import json
import os
import re
import subprocess
from contextlib import contextmanager, redirect_stderr
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS), str(TESTS.parent)]
import android
import device
import sign
from git_fixture import isolated_git


def result():
    block = ('INSTRUMENTATION_STATUS: class=com.test.Case\n'
             'INSTRUMENTATION_STATUS: test=example\nINSTRUMENTATION_STATUS_CODE: ')
    return block + '1\n' + block + '0\nOK (1 test)\nINSTRUMENTATION_CODE: -1'


@contextmanager
def tagged_checkout(*tracked):
    with isolated_git(), tempfile.TemporaryDirectory() as folder, patch.object(android, 'ROOT', Path(folder)):
        root = android.ROOT
        # Reproduce the hidden-module case even if the app has added module exceptions.
        (root / '.gitignore').write_text('**/build/\n**/output/\n/local.properties\n.DS_Store\n'
                                        '/.riso-stage-*/\n/.riso-init/\nreviews_triage/\n')
        for name in tracked:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        git = ['git', '-c', 'core.hooksPath=/dev/null', '-c', 'user.name=Test', '-c', 'user.email=test@example.org']
        subprocess.run([*git, 'init', '-q'], cwd=root, check=True)
        subprocess.run([*git, 'add', '-f', '.gitignore', *tracked], cwd=root, check=True)
        subprocess.run([*git, 'commit', '-q', '--no-gpg-sign', '-m', 'fixture'], cwd=root, check=True)
        subprocess.run([*git, 'tag', '--no-sign', 'v1.0'], cwd=root, check=True)
        yield root


class ReleasePolicyTest(unittest.TestCase):
    """Check policies against aapt2's dump of a release with one component of each kind."""
    xml = (TESTS / 'manifest.txt').read_text()
    used = {'android.permission.POST_NOTIFICATIONS', 'org.notes.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION'}
    dump = {'permission': 'android.permission.DUMP', 'reason': 'Only the system holds it.'}

    def setUp(self):
        self.permissions = {'android.permission.POST_NOTIFICATIONS': 'Shows reminders.',
                            '${applicationId}.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION': 'AndroidX adds it.'}
        self.exported = {name: {'open': 'Another app starts it.'}
                         for name in ('.MainActivity', '.Shortcut', '.Reminders', '.Maybe', '.Notes')}
        self.exported |= {'.Guarded': self.dump, 'androidx.profileinstaller.ProfileInstallReceiver': self.dump}

    def check(self, failure=None):
        policy = {'permissions': self.permissions, 'exported': self.exported}
        if failure is None:
            android.check_policy('org.notes', 'org.notes', self.used, self.xml, policy)
            return
        with self.assertRaisesRegex(ValueError, failure) as raised:
            android.check_policy('org.notes', 'org.notes', self.used, self.xml, policy)
        self.assertIn(android.POLICY, str(raised.exception))

    def test_listed_components_and_permissions_pass(self):
        self.check()

    def test_each_reachable_component_must_be_listed(self):
        # .Maybe exports itself through a resource, which could be true.
        for name, kind in [('.Shortcut', 'activity-alias'), ('.Reminders', 'receiver'), ('.Maybe', 'service'),
                           ('.Notes', 'provider')]:
            entry = self.exported.pop(name)
            self.check(f'reach the {kind} org.notes{name}. Set android:exported="false"')
            self.exported[name] = entry

    def test_promised_permission_must_protect_the_component(self):
        self.exported['.Reminders'] = self.dump
        self.check('receiver org.notes.Reminders needs android:permission="android.permission.DUMP"')
        self.exported['.Reminders'] = {'open': 'Another app starts it.'}
        self.exported['.Guarded'] = self.dump | {'permission': 'org.notes.OTHER'}
        self.check('receiver org.notes.Guarded needs android:permission="org.notes.OTHER"')

    def test_provider_with_one_open_side_is_not_protected(self):
        self.exported['.Notes'] = self.dump
        self.check('provider org.notes.Notes needs')

    def test_entries_need_a_reason(self):
        for entry in ({}, {'open': ' '}, {'permission': 'android.permission.DUMP'}, self.dump | {'open': 'Both'}, 'open'):
            self.exported['.Guarded'] = entry
            self.check('Describe org.notes.Guarded')
        self.exported['.Guarded'] = self.dump
        self.permissions['android.permission.POST_NOTIFICATIONS'] = ''
        self.check('Give a reason for android.permission.POST_NOTIFICATIONS')

    def test_permissions_must_be_listed(self):
        del self.permissions['android.permission.POST_NOTIFICATIONS']
        self.check('Unexpected permissions.*POST_NOTIFICATIONS')

    def test_unused_entries_must_go(self):
        self.permissions['android.permission.INTERNET'] = 'Syncs notes.'
        self.check('no longer uses.*INTERNET')
        del self.permissions['android.permission.INTERNET']
        self.exported['.Closed'] = {'open': 'Another app starts it.'}
        self.check('no longer reach.*org.notes.Closed')


class ToolsTest(unittest.TestCase):
    def test_lint_ignores_dependency_freshness_only(self):
        lint = ET.parse(android.ROOT / 'app/lint.xml')
        ignored = [issue.get('id') for issue in lint.findall("issue[@severity='ignore']")]
        self.assertCountEqual(ignored, ['GradleDependency', 'AndroidGradlePluginVersion'])
        self.assertIn('lint.warningsAsErrors = true', (android.ROOT / 'app/build.gradle.kts').read_text())

    def test_backup_and_transfer_exclude_every_storage_domain(self):
        main = android.ROOT / 'app/src/main'
        app = ET.parse(main / 'AndroidManifest.xml').find('application')
        android_ns = '{http://schemas.android.com/apk/res/android}'
        self.assertEqual(app.get(android_ns + 'allowBackup'), 'false')
        self.assertEqual(app.get(android_ns + 'fullBackupContent'), 'false')
        self.assertEqual(app.get(android_ns + 'dataExtractionRules'), '@xml/backup_rules')
        rules = ET.parse(main / 'res/xml/backup_rules.xml')
        domains = {'root', 'file', 'database', 'sharedpref', 'external',
                   'device_root', 'device_file', 'device_database', 'device_sharedpref'}
        for section in ('cloud-backup', 'device-transfer'):
            with self.subTest(section=section):
                excluded = rules.findall(f"{section}/exclude[@path='.']")
                self.assertEqual({item.get('domain') for item in excluded}, domains)

    def test_hidden_untracked_source_blocks_release_record_and_signing(self):
        with tagged_checkout() as root:
            android.run('git', 'config', 'status.showUntrackedFiles', 'no')
            self.assertEqual(sign.validate_tag('v1.0', '1.0'), android.clean_commit())
            source = root / 'app/src/main/kotlin/Extra.kt'
            source.parent.mkdir(parents=True)
            source.write_text('class Extra')
            self.assertEqual(android.run('git', 'status', '--porcelain'), '')
            self.assertIsNone(android.clean_commit())
            with self.assertRaisesRegex(ValueError, 'clean tagged checkout'):
                sign.validate_tag('v1.0', '1.0')

            # Simulate the build keeping its APK after the stray source is removed.
            reports = root / 'build/reports'
            reports.mkdir(parents=True)
            stamp = reports / 'checked-apk.txt'
            stamp.write_text('stale digest')
            run = android.run
            with (
                patch.object(android, 'REPORTS', reports),
                patch.object(android, 'gradle'),
                patch.object(android, 'run', side_effect=lambda *cmd, **kw: run(*cmd) if cmd[0] == 'git' else ''),
                patch.object(android, 'apk_in', return_value=source),
                patch.object(android, 'inspect_release'),
            ):
                android.release()
            source.unlink()
            self.assertFalse(stamp.exists())

    def test_ignored_gradle_inputs_block_signing_but_build_artifacts_do_not(self):
        with tagged_checkout('features/build.gradle.kts') as root:
            for name in ('app/build/outputs/apk/release/app.apk', 'features/reader/build/generated/Generated.kt',
                         'build/reports/checked-apk.txt', 'local.properties', 'app/src/main/.DS_Store'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            commit = sign.validate_tag('v1.0', '1.0')
            for name in ('features/output/build.gradle.kts', 'features/build/build.gradle',
                         'features/output/src/main/kotlin/Notes.kt', 'features/build/src/main/res/values/strings.xml'):
                with self.subTest(name=name):
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
                    try:
                        self.assertEqual(android.run('git', 'status', '--porcelain', '--untracked-files=normal'), '')
                        with redirect_stderr(io.StringIO()) as log:
                            self.assertIsNone(android.clean_commit())
                            with self.assertRaisesRegex(ValueError, 'clean tagged checkout'):
                                sign.validate_tag('v1.0', '1.0')
                        self.assertIn(name, log.getvalue())
                    finally:
                        path.unlink()
            self.assertEqual(android.clean_commit(), commit)

    def test_generated_plugin_and_source_outputs_leave_tag_clean(self):
        with tagged_checkout('buildSrc/build.gradle.kts', 'build-logic/build.gradle', 'app/build.gradle.kts') as root:
            commit = sign.validate_tag('v1.0', '1.0')
            for name in ('buildSrc/build/kotlin-dsl/plugins-blocks/extracted/app-convention.gradle.kts',
                         'build-logic/build/kotlin-dsl/plugins-blocks/extracted/library.gradle.kts',
                         'app/build/generated/api/src/main/kotlin/Client.kt'):
                output = root / name
                output.parent.mkdir(parents=True, exist_ok=True)
                output.touch()
            self.assertEqual(sign.validate_tag('v1.0', '1.0'), commit)

            # An identically shaped source path without a tracked project is still suspect.
            hidden = root / 'features/build/generated/api/src/main/kotlin/Client.kt'
            hidden.parent.mkdir(parents=True)
            hidden.touch()
            with redirect_stderr(io.StringIO()) as log:
                self.assertIsNone(android.clean_commit())
            self.assertIn(str(hidden.relative_to(root)), log.getvalue())

    def test_nested_repositories_are_checked_for_actual_build_inputs(self):
        with tagged_checkout() as root:
            commit = sign.validate_tag('v1.0', '1.0')
            clone = root / 'reviews_triage/café notes'
            android.run('git', 'init', '-q', clone)
            (clone / 'notes.txt').touch()
            (root / '.git/info/exclude').write_text('/.claude/worktrees/\n')
            linked = root / '.claude/worktrees/notes'
            android.run('git', 'worktree', 'add', '-q', '--detach', linked, 'HEAD')
            self.assertEqual(sign.validate_tag('v1.0', '1.0'), commit)

            for hidden in (clone / 'module/build.gradle.kts', linked / 'src/main/kotlin/Hidden.kt'):
                with self.subTest(hidden=hidden):
                    hidden.parent.mkdir(parents=True)
                    hidden.touch()
                    with redirect_stderr(io.StringIO()) as log:
                        with self.assertRaisesRegex(ValueError, 'clean tagged checkout'):
                            sign.validate_tag('v1.0', '1.0')
                    self.assertIn(str(hidden.relative_to(root)), log.getvalue())
                    hidden.unlink()
            self.assertEqual(android.clean_commit(), commit)

    def test_committed_modules_inside_build_directories_are_not_generated_output(self):
        # Teams can force-add a module below build/. Git then hides any file added to it later.
        with tagged_checkout('build.gradle.kts', 'features/build.gradle.kts', 'features/build/impl/build.gradle.kts',
                             'build/shared/src/main/kotlin/Shared.kt') as root:
            commit = sign.validate_tag('v1.0', '1.0')
            for name in ('features/build/impl/build/generated/api/src/main/kotlin/Client.kt',
                         'build/generated/api/src/main/kotlin/Client.kt',
                         'build/kotlin-dsl/plugins-blocks/extracted/convention.gradle.kts'):
                output = root / name
                output.parent.mkdir(parents=True)
                output.touch()
            self.assertEqual(sign.validate_tag('v1.0', '1.0'), commit)

            for name in ('features/build/impl/src/main/kotlin/Hidden.kt', 'build/shared/src/main/kotlin/Hidden.kt',
                         'build/kotlin-dsl/build.gradle.kts'):
                with self.subTest(name=name):
                    hidden = root / name
                    hidden.parent.mkdir(parents=True, exist_ok=True)
                    hidden.touch()
                    try:
                        self.assertEqual(android.run('git', 'status', '--porcelain', '--untracked-files=normal'), '')
                        with redirect_stderr(io.StringIO()) as log:
                            with self.assertRaisesRegex(ValueError, 'clean tagged checkout'):
                                sign.validate_tag('v1.0', '1.0')
                        self.assertIn(name, log.getvalue())
                    finally:
                        hidden.unlink()
            self.assertEqual(android.clean_commit(), commit)

    def test_nested_links_outside_the_checkout_block_signing(self):
        with tagged_checkout() as root, tempfile.TemporaryDirectory() as outside:
            commit = sign.validate_tag('v1.0', '1.0')
            clone = root / 'reviews_triage/notes'
            android.run('git', 'init', '-q', clone)
            (clone / '2026').mkdir()
            (clone / 'latest').symlink_to('2026')
            (clone / 'loop').symlink_to('.')
            (clone / 'missing').symlink_to('nowhere')
            self.assertEqual(sign.validate_tag('v1.0', '1.0'), commit)
            (clone / 'module').symlink_to(outside)
            with redirect_stderr(io.StringIO()) as log:
                self.assertIsNone(android.clean_commit())
            self.assertIn('reviews_triage/notes/module', log.getvalue())

    def test_unusual_file_names_are_checked_and_escaped(self):
        with tagged_checkout('app/build.gradle.kts') as root:
            commit = sign.validate_tag('v1.0', '1.0')
            # Text mode would turn the carriage return into a newline and lose the directory.
            clone = root / 'reviews_triage/notes\r'
            android.run('git', 'init', '-q', clone)
            self.assertEqual(sign.validate_tag('v1.0', '1.0'), commit)
            hidden = clone / 'src/Hidden\n\x1b[2K.kt'
            hidden.parent.mkdir()
            hidden.touch()
            with redirect_stderr(io.StringIO()) as log:
                self.assertIsNone(android.clean_commit())
            self.assertIn(r"'reviews_triage/notes\r/src/Hidden\n\x1b[2K.kt'", log.getvalue())
            self.assertNotIn('\x1b', log.getvalue())
            hidden.unlink()

            for name, accepted in ((b'app/build/generated/api/src/caf\xe9.kt', True),
                                   (b'features/output/src/caf\xe9.kt', False)):
                with self.subTest(name=name):
                    path = root / os.fsdecode(name)
                    path.parent.mkdir(parents=True)
                    try:
                        path.touch()
                    except OSError:
                        self.skipTest('This filesystem only accepts UTF-8 names')
                    with redirect_stderr(io.StringIO()) as log:
                        self.assertEqual(android.clean_commit(), commit if accepted else None)
                    self.assertEqual('features/output/src/caf' in log.getvalue(), not accepted)

    def test_retired_initializer_copies_are_not_release_inputs(self):
        with tagged_checkout() as root:
            commit = sign.validate_tag('v1.0', '1.0')
            retired = root / '.riso-stage-fixture/retired'
            for name in ('before/app/src/main/kotlin/Home.kt', 'after/app/build.gradle.kts'):
                path = retired / name
                path.parent.mkdir(parents=True)
                path.touch()
            self.assertEqual(sign.validate_tag('v1.0', '1.0'), commit)
            self.assertTrue((retired / 'before/app/src/main/kotlin/Home.kt').exists())
            retired.rename(root / '.riso-init')
            with redirect_stderr(io.StringIO()) as log:
                self.assertIsNone(android.clean_commit())
            self.assertIn('.riso-init/', log.getvalue())

    def test_sdk_packages_match_the_build(self):
        config = (android.ROOT / 'app/build.gradle.kts').read_text()
        api = re.search(r'\brelease\((\d+)\)', config)[1]
        minor = re.search(r'\bminorApiLevel = (\d+)', config)
        self.assertEqual(android.package('platforms'), f'platforms;android-{api}' + (f'.{minor[1]}' if minor else ''))

    def test_gradle_coordinates_with_inline_comments(self):
        config = '''namespace = "org.notes" // Keep this comment
applicationId =
    "org.notes"// App identity
versionCode =
    42 // New release
versionName = "1.1" // Release tag
'''
        with patch.object(Path, 'read_text', return_value=config):
            self.assertEqual(android.coordinates(), ('org.notes', 'org.notes', '1.1', '42'))
        with patch.object(Path, 'read_text', return_value=config + 'applicationId = "test.changed"'):
            with self.assertRaisesRegex(ValueError, 'applicationId'):
                android.coordinates()

    def test_quick_check_reports_style_before_running_tests(self):
        def quick(*failures):
            calls = []

            def build(*tasks):
                calls.append(tasks)
                if tasks in failures:
                    raise android.CommandFailed(1, '')

            with patch.object(sys, 'argv', ['android.py', 'verify', '--quick']), \
                    patch.object(android, 'check_tools'), patch.object(android, 'gradle', build):
                if failures:
                    with self.assertRaises(SystemExit):
                        android.main()
                else:
                    android.main()
            return calls

        style = (':app:detektDebug', ':app:detektDebugUnitTest')
        self.assertEqual(quick(), [style, (':app:testDebugUnitTest', ':app:assembleDebug')])
        self.assertEqual(quick(style), [style])

    def test_atomic_recovery_updates_preserve_the_previous_record(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'sandbox-install.json'
            device.record_install(path, 'demo', ['a.b.sandbox'], create=True)
            previous = path.read_bytes()
            with self.assertRaises(FileExistsError):
                device.record_install(path, 'other', [], create=True)
            with patch.object(device.os, 'replace', side_effect=OSError('interrupted')), self.assertRaises(OSError):
                device.record_install(path, 'demo', [], 'a.b.sandbox.test')
            self.assertEqual(path.read_bytes(), previous)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_interrupted_install_keeps_pending(self):
        self.check_failed_install(KeyboardInterrupt(), pending=True)
        self.check_failed_install(KeyboardInterrupt(), pending=True, emulator_avd='risoavd-fixture')

    def test_recovery_without_hard_links_still_requires_exclusive_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'sandbox-install.json'
            for code in (errno.EPERM, errno.ENOTSUP, errno.ENOSYS):
                with self.subTest(code=code), patch.object(device.os, 'link', side_effect=OSError(code, 'unsupported')):
                    device.record_install(path, 'demo', [], create=True)
                    with self.assertRaises(FileExistsError):
                        device.record_install(path, 'other', [], create=True)
                    self.assertEqual(json.loads(path.read_text()), {'serial': 'demo', 'installed': [], 'pending': None})
                    path.unlink()
                    with patch.object(device.os, 'replace', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                        device.record_install(path, 'demo', [], create=True)
                    self.assertFalse(path.exists())
            with patch.object(device.os, 'link', side_effect=OSError(errno.EIO, 'disk failure')):
                with self.assertRaisesRegex(OSError, 'disk failure'):
                    device.record_install(path, 'demo', [], create=True)
                self.assertFalse(path.exists())

    def test_lost_device_keeps_pending(self):
        self.check_failed_install(android.CommandFailed(1, 'adb: device offline'), pending=True)
        self.check_failed_install(android.CommandFailed(1, 'java.io.IOException: broken pipe'), pending=True)

    def test_denied_install_session_permits_retry(self):
        for refusal in ('java.lang.SecurityException: User restriction prevents installing',
                        'java.io.IOException: Requested internal only, but not enough space'):
            with self.subTest(refusal=refusal):
                self.check_failed_install(android.CommandFailed(1, refusal), pending=False)

    def test_rejected_install_permits_retry(self):
        output = 'adb: failed to install app.apk: Failure [INSTALL_FAILED_USER_RESTRICTED: denied]'
        error = subprocess.CalledProcessError(7, ['adb', 'install'], output='Streaming', stderr=output)
        with patch.object(subprocess, 'run', side_effect=error), redirect_stderr(io.StringIO()):
            with self.assertRaises(android.CommandFailed) as caught:
                android.run('adb', 'install')
        self.assertEqual(caught.exception.code, 7)
        self.assertIn('Streaming', caught.exception.output)
        self.assertIn(output, caught.exception.output)
        self.check_failed_install(caught.exception, pending=False)

    def check_failed_install(self, error, pending, emulator_avd=None):
        packages = ['a.b.sandbox', 'a.b.sandbox.test']
        owner = {'emulator_avd': emulator_avd} if emulator_avd is not None else {}
        for index, package in enumerate(packages):
            with self.subTest(package=package), tempfile.TemporaryDirectory() as folder:
                recovery = Path(folder) / 'sandbox-install.json'
                calls = []

                def install(artifact):
                    pending = packages[len(calls)]
                    self.assertEqual(json.loads(recovery.read_text()),
                                     {'serial': 'demo', 'installed': calls, 'pending': pending, **owner})
                    if pending == package:
                        raise error
                    calls.append(pending)

                with (
                    patch.object(device, 'REPORTS', Path(folder) / 'reports'),
                    patch.object(device, 'tool', return_value='fake-adb'),
                    patch.object(device, 'coordinates', return_value=('a.b', 'a.b', '1.0', '1')),
                    patch.object(device, 'apk_in', return_value='fixture.apk'),
                    patch.object(device, 'inspect', return_value=("launchable-activity: name='a.b.MainActivity'", '')),
                    patch.object(device, 'validate_test', return_value=device.RUNNER),
                    patch.object(device.Device, 'absent'),
                    patch.object(device.Device, 'install', side_effect=install),
                    patch.object(device.Device, 'adb', return_value='Success') as adb,
                ):
                    with self.assertRaises(type(error)):
                        device.Device('demo').test({}, emulator_avd=emulator_avd)
                    if index == 0:
                        adb.assert_not_called()
                    else:
                        adb.assert_called_once_with('uninstall', packages[0])
                if pending:
                    self.assertEqual(json.loads(recovery.read_text()),
                                     {'serial': 'demo', 'installed': [], 'pending': package, **owner})
                else:
                    self.assertFalse(recovery.exists())

    def test_signer_must_match(self):
        fingerprint = 'af' * 32
        report = 'Number of signers: 1\nV3.0 Signer: certificate SHA-256 digest: ' + fingerprint
        sign.verify_signer(report, fingerprint)
        for changed in ('', report.replace('1', '2'), report.replace('af', 'bf'),
                        report.replace('certificate', 'public key')):
            with self.assertRaises(ValueError):
                sign.verify_signer(changed, fingerprint)

    def test_inventory_is_exact(self):
        output = result()
        device.parse_result(output, 'com.test.Case', 'example')
        for invalid in ('', output[:-4], output.replace('example', 'other'), output + '\n' + output,
                        output.replace('1 test', '0 tests'), output.replace('OK', 'FAILURES!!!'),
                        output.replace('CODE: 0', 'CODE: -3'), output.replace('CODE: 0', 'CODE: -2'),
                        'Process crashed\n' + output):
            with self.assertRaises(ValueError):
                device.parse_result(invalid, 'com.test.Case', 'example')

    def test_wrong_target_or_runner(self):
        xml = f'E: instrumentation (line=1)\nandroid:name="{device.RUNNER}"\nandroid:targetPackage="a.b.sandbox"'
        self.assertEqual(device.validate_test(xml, 'a.b.sandbox'), device.RUNNER)
        for changed in (xml.replace('sandbox', 'debug'), xml.replace(device.RUNNER, 'bad.Runner'), xml + xml):
            with self.assertRaises(ValueError):
                device.validate_test(changed, 'a.b.sandbox')

    def test_wrong_apk(self):
        with patch.object(android, 'tool', return_value='aapt2'), patch.object(
                android, 'run', return_value="package: name='a.b.debug'"), self.assertRaises(ValueError):
            android.inspect('other.apk', 'a.b.sandbox')

    def test_enabling_frozen_test_packages_is_opt_in(self):
        with patch.object(device, 'tool', return_value='adb'):
            target = device.Device('demo')
        name = 'a.b.sandbox'
        with patch.object(target, 'adb', return_value='') as adb:
            with self.assertRaises(ValueError):
                target.prepare_packages([name], False)
            adb.assert_called_once_with('shell', 'pm', 'list', 'packages', '-e', name)
        with patch.object(target, 'adb', side_effect=['package:' + name, '', 'package:' + name]) as adb:
            target.prepare_packages([name], True)
            adb.assert_any_call('shell', 'pm', 'enable', name)

    def test_adb_startup_notices_do_not_change_device_state(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = Path(folder) / 'adb'
            fake.write_text("""#!/bin/sh
echo '* daemon started successfully' >&2
shift 2
case "$*" in
  get-state) echo device ;;
  "shell getprop sys.boot_completed") echo 1 ;;
  "shell getprop ro.build.version.sdk") echo 37 ;;
  "shell getprop "*) echo demo ;;
  "shell df -k /data") echo '/dev/mock 500000 100000 400000' ;;
  "shell pm path android") echo package:android ;;
  *) exit 4 ;;
esac
""")
            fake.chmod(0o700)
            with patch.object(device, 'tool', return_value=str(fake)), redirect_stderr(io.StringIO()) as log:
                self.assertEqual(device.Device('demo').preflight()['product.model'], 'demo')
            self.assertIn('daemon started', log.getvalue())

    def test_adb_checks_before_mutation(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = Path(folder) / 'fake adb'
            fake.write_text("""#!/bin/sh
[ "$1" = -s ] && [ "$2" = demo ] || exit 2
shift 2
case "$*" in
  get-state) echo offline ;;
  "shell pm list packages -u") echo package:android; echo package:a.b.sandbox ;;
  *) exit 4 ;;
esac
""")
            fake.chmod(0o700)
            with patch.object(device, 'tool', return_value=str(fake)):
                target = device.Device('demo')
                with self.assertRaises(ValueError):
                    target.preflight()
                with self.assertRaises(ValueError):
                    target.absent('a.b.sandbox')
                with self.assertRaises(ValueError):
                    device.Device('')
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    device.Device('wrong').preflight()
                self.assertEqual(error.exception.code, 2)
