import io
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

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
        script = 'print("detail"); print("Example > stuck FAILED"); print("TestTimedOutException"); exit(17)'
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, patch.object(android, 'REPORTS', Path(tmp)), \
                redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(android.summarize([sys.executable, '-c', script]), 17)
            self.assertIn('detail', Path(tmp, 'verification.log').read_text())
            self.assertNotIn('detail', output.getvalue())
            self.assertIn('Example > stuck FAILED', output.getvalue())
            self.assertIn('TestTimedOutException', output.getvalue())
            self.assertIn('Verification failed (17)', output.getvalue())

    def test_parallel_workers_only_reach_host_tests(self):
        with patch.object(sys, 'argv', ['android.py', 'verify', '--quick', '--workers', '2']), \
                patch.object(android, 'check_tools'), patch.object(android, 'gradle') as build:
            android.main()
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
                    patch.object(emulator, 'run', side_effect=failure) as command:
                if failure:
                    with self.assertRaises(android.CommandFailed):
                        emulator.exercise('emulator', 'tmp', 5570, 'phone', {})
                else:
                    emulator.exercise('emulator', 'tmp', 5570, 'phone', {})
                self.assertEqual(command.call_args.args, ('scripts/device-test.sh', '--serial', 'emulator-5570'))
                kill.assert_called_once_with(123, signal.SIGTERM)
                process.wait.assert_called_once_with(timeout=20)
