import io
from contextlib import redirect_stderr
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import android
import device
import sign


def result():
    block = ('INSTRUMENTATION_STATUS: class=com.test.Case\n'
             'INSTRUMENTATION_STATUS: test=example\nINSTRUMENTATION_STATUS_CODE: ')
    return block + '1\n' + block + '0\nOK (1 test)\nINSTRUMENTATION_CODE: -1'


class ToolsTest(unittest.TestCase):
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
