import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import android
import device
import emulator
import jdk


class WorkflowTest(unittest.TestCase):
    def test_pick_installed_jdk_without_global_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            homes = []
            for version in (27, 21):
                home = Path(tmp, f'jdk {version}')
                homes.append(home)
                (home / 'bin').mkdir(parents=True)
                for name in ('java', 'javac'):
                    binary = home / 'bin' / name
                    binary.write_text(f'#!/bin/sh\necho \'openjdk version "{version}.0.1"\' >&2\n')
                    binary.chmod(0o755)
            with patch.dict(os.environ, JAVA_HOME=str(homes[0])), patch.object(jdk, 'candidates', return_value=homes):
                self.assertEqual(jdk.select_jdk(), homes[1])
                self.assertEqual(os.environ['JAVA_HOME'], str(homes[0]))
            with patch.object(jdk, 'candidates', return_value=homes[:1]), self.assertRaisesRegex(ValueError, 'JDK 21'):
                jdk.select_jdk()

    def test_brief_output_keeps_failure_details_and_status(self):
        script = 'print("detail"); print("Example > stuck FAILED"); print("TestTimedOutException"); exit({})'
        for status, verdict in ((17, 'Verification failed (17)'), (0, 'Verification passed.')):
            output = io.StringIO()
            with tempfile.TemporaryDirectory() as tmp, patch.object(android, 'REPORTS', Path(tmp)), \
                    redirect_stdout(output), redirect_stderr(output):
                self.assertEqual(android.summarize([sys.executable, '-c', script.format(status)]), status)
                self.assertIn('detail', Path(tmp, 'verification.log').read_text())
            # Lines the patterns skip end the output of a failed run only.
            self.assertEqual('detail' in output.getvalue(), bool(status))
            self.assertIn('Example > stuck FAILED', output.getvalue())
            self.assertIn('TestTimedOutException', output.getvalue())
            self.assertIn(verdict, output.getvalue())

    def test_brief_output_ends_with_the_scripts_own_error(self):
        script = 'import sys; [print("noise", n) for n in range(20)]; sys.exit("Unexpected permissions: demo")'
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, patch.object(android, 'REPORTS', Path(tmp)), \
                redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(android.summarize([sys.executable, '-c', script]), 1)
        self.assertIn('Unexpected permissions: demo', output.getvalue())
        self.assertNotIn('noise 5\n', output.getvalue())

    def test_parallel_workers_only_reach_host_tests(self):
        with patch.object(sys, 'argv', ['android.py', 'verify', '--quick', '--workers', '2']), \
                patch.object(android, 'check_tools'), patch.object(android, 'gradle') as build:
            android.main()
        self.assertEqual(build.call_count, 2)
        self.assertEqual(build.call_args_list[0].args, (':app:detektDebug', ':app:detektDebugUnitTest'))
        self.assertEqual(build.call_args_list[1].args, ('-PhostTestWorkers=2', ':app:testDebugUnitTest',
                                                        ':app:assembleDebug'))

    def test_named_copy_validation_precedes_device_access(self):
        for command, name in [('test', 'one'), ('install', 'bad.name'), ('install', ''), ('install', '2')]:
            with patch.object(sys, 'argv', ['device.py', command, '--serial', 'demo', '--copy', name]), \
                    patch.object(device, 'check_tools') as check, self.assertRaisesRegex(ValueError, '--copy'):
                device.main()
            check.assert_not_called()

    def test_boot_checks_the_avd_name_before_testing(self):
        process = Mock()
        process.poll.return_value = None
        with patch.object(subprocess, 'run', return_value=Mock(returncode=0, stdout='1')), \
                patch.object(emulator, 'run', return_value='another\nOK\n'), self.assertRaisesRegex(ValueError, 'Unexpected'):
            emulator.wait_for_boot(process, ('adb', '-s', 'emulator-5554'), 'expected', 'log')

    def test_stop_only_the_launched_process_even_after_failure(self):
        for failure in (None, android.CommandFailed(9, 'broken')):
            process = Mock(pid=123)
            process.poll.return_value = None
            with tempfile.TemporaryDirectory() as tmp, patch.object(emulator, 'REPORTS', Path(tmp)), \
                    patch.object(emulator, 'wait_for_boot'), patch.object(emulator, 'tool', return_value='adb'), \
                    patch.object(subprocess, 'Popen', return_value=process), patch.object(os, 'killpg') as kill, \
                    patch.object(emulator, 'run_tests', side_effect=failure) as command:
                if failure:
                    with self.assertRaises(android.CommandFailed):
                        emulator.exercise('emulator', 'tmp', 5570, 'phone', {})
                else:
                    emulator.exercise('emulator', 'tmp', 5570, 'phone', {})
                command.assert_called_once_with('emulator-5570', 'tmp')
                kill.assert_called_once_with(123, signal.SIGTERM)
                process.wait.assert_called_once_with(timeout=20)

    def test_path_launcher_reports_its_own_jdk(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp, 'installs/jdk 21')
            shim = Path(tmp, 'shims/java')
            shim.parent.mkdir()
            shim.write_text(f'#!/bin/sh\necho "    java.home = {home}" >&2\n')
            shim.chmod(0o755)
            # A version manager's shim and the macOS stub are not inside the JDK they start.
            with patch.dict(os.environ, clear=True), patch.object(jdk.shutil, 'which', return_value=str(shim)):
                self.assertEqual(next(jdk.candidates()), home)
            shim.write_text('#!/bin/sh\necho "Unable to locate a Java Runtime." >&2\nexit 1\n')
            self.assertIsNone(jdk.launcher_home(shim))
            self.assertIsNone(jdk.launcher_home(Path(tmp, 'missing')))

    def test_cut_short_tests_uninstall_before_the_emulator_stops(self):
        late = subprocess.TimeoutExpired('tests', 1800)
        for stop, error in ((KeyboardInterrupt, KeyboardInterrupt), (late, ValueError)):
            tests = Mock()
            tests.wait.side_effect = [stop, 0]
            with patch.object(subprocess, 'Popen', return_value=tests) as start, \
                    patch.object(os, 'killpg') as kill, self.assertRaises(error):
                emulator.run_tests('emulator-5570', 'tmp')
            self.assertEqual(start.call_args.args[0],
                             ['scripts/device-test.sh', '--serial', 'emulator-5570', '--emulator-avd', 'tmp'])
            # Its own session, so a terminal interrupt does not reach the tests twice and stop their cleanup.
            self.assertTrue(start.call_args.kwargs['start_new_session'])
            tests.send_signal.assert_called_once_with(signal.SIGINT)
            self.assertEqual(tests.wait.call_args_list, [call(timeout=1800), call(timeout=60)])
            kill.assert_not_called()
        # Tests that do not stop in time take their Gradle and adb children with them.
        tests = Mock(pid=321)
        tests.wait.side_effect = [KeyboardInterrupt, subprocess.TimeoutExpired('tests', 60), -9]
        with patch.object(subprocess, 'Popen', return_value=tests), patch.object(os, 'killpg') as kill, \
                self.assertRaises(KeyboardInterrupt):
            emulator.run_tests('emulator-5570', 'tmp')
        kill.assert_called_once_with(321, signal.SIGKILL)
        tests = Mock()
        tests.wait.return_value = 9
        with patch.object(subprocess, 'Popen', return_value=tests), redirect_stderr(io.StringIO()), \
                self.assertRaises(android.CommandFailed) as failure:
            emulator.run_tests('emulator-5570', 'tmp')
        self.assertEqual(failure.exception.code, 9)

    def test_only_the_deleted_emulators_record_is_removed(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(emulator, 'REPORTS', Path(tmp, 'reports')), \
                redirect_stdout(io.StringIO()):
            record = Path(tmp, 'sandbox-install.json')
            emulator.forget('emulator-5570', 'tmp')
            record_data = {'serial': 'emulator-5570', 'installed': [], 'pending': 'a.b.sandbox'}
            for text in ('', '[]', json.dumps(record_data), json.dumps(dict(record_data, emulator_avd='another')),
                         json.dumps(dict(record_data, serial='emulator-5554', emulator_avd='tmp'))):
                record.write_text(text)
                emulator.forget('emulator-5570', 'tmp')
                self.assertEqual(record.read_text(), text)
            record.write_text(json.dumps(dict(record_data, emulator_avd='tmp')))
            emulator.forget('emulator-5570', 'tmp')
            self.assertFalse(record.exists())

    def test_a_failed_launch_leaves_the_winning_tests_record(self):
        process = Mock()
        process.poll.return_value = 1
        for winner in ('another-avd', None):
            with self.subTest(winner=winner), tempfile.TemporaryDirectory() as tmp:
                record = Path(tmp, 'sandbox-install.json')

                def boot(*_):
                    device.record_install(record, 'emulator-5570', [], 'a.b.sandbox',
                                          create=True, emulator_avd=winner)
                    raise ValueError('Unexpected emulator on the selected port')

                with patch.object(emulator, 'REPORTS', Path(tmp, 'reports')), \
                        patch.object(emulator, 'wait_for_boot', side_effect=boot), \
                        patch.object(emulator, 'tool', return_value='adb'), \
                        patch.object(subprocess, 'Popen', return_value=process), \
                        patch.object(emulator, 'run_tests') as tests, self.assertRaisesRegex(ValueError, 'Unexpected'):
                    emulator.exercise('emulator', 'loser', 5570, 'phone', {})
                tests.assert_not_called()
                expected = {'serial': 'emulator-5570', 'installed': [], 'pending': 'a.b.sandbox'}
                if winner is not None:
                    expected['emulator_avd'] = winner
                self.assertEqual(json.loads(record.read_text()), expected)

    def test_recovery_waits_for_the_emulator_to_stop(self):
        for stopped in (True, False):
            process = Mock(pid=123)
            process.poll.return_value = None
            with self.subTest(stopped=stopped), tempfile.TemporaryDirectory() as tmp:
                record = Path(tmp, 'sandbox-install.json')
                device.record_install(record, 'emulator-5570', [], 'a.b.sandbox', create=True, emulator_avd='tmp')

                def wait(timeout):
                    self.assertTrue(record.exists())
                    if not stopped:
                        raise subprocess.TimeoutExpired('emulator', timeout)
                    return 0

                process.wait.side_effect = wait
                with patch.object(emulator, 'REPORTS', Path(tmp, 'reports')), patch.object(emulator, 'wait_for_boot'), \
                        patch.object(emulator, 'tool', return_value='adb'), patch.object(emulator, 'run_tests'), \
                        patch.object(subprocess, 'Popen', return_value=process), patch.object(os, 'killpg'):
                    if stopped:
                        emulator.exercise('emulator', 'tmp', 5570, 'phone', {})
                    else:
                        with self.assertRaises(subprocess.TimeoutExpired):
                            emulator.exercise('emulator', 'tmp', 5570, 'phone', {})
                self.assertEqual(record.exists(), not stopped)

    def test_an_earlier_record_stops_the_run_before_an_emulator_starts(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(emulator, 'REPORTS', Path(tmp, 'reports')), \
                patch.object(sys, 'argv', ['emulator.py']), patch.object(emulator, 'check_tools'), \
                patch.object(emulator, 'sdk') as sdk, patch.object(subprocess, 'run') as command:
            Path(tmp, 'sandbox-install.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'sandbox-install.json'):
                emulator.main()
            sdk.assert_not_called()
            command.assert_not_called()
