import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import init_project as init

PACKAGE = 'me.example.fieldnotes'
NAME = "L'été & Ink"
ARGS = ['scripts/init-project.sh', '--name', NAME, '--package', PACKAGE]
HOME = Path('app/src/main/kotlin') / init.SOURCE / 'Home.kt'


def snapshot():
    return {str(p): (p.stat().st_mode, init.digest(p.read_bytes())) for p in Path('.').rglob('*')
            if p.is_file() and not p.is_symlink()}


def copy_project(dest):
    ignore = shutil.ignore_patterns('.git', '.idea', '.gradle', '.kotlin', 'build', 'local.properties',
                                    '__pycache__', '*.keystore', '*.jks', '*.p12', '*.pfx', '.riso-init', 'opencode.jsonc')
    shutil.copytree(ROOT, dest, symlinks=True, ignore=ignore)


class InitializerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        dest = Path(tmp.name) / 'new project'
        copy_project(dest)
        os.chdir(dest)

    def cli(self, args=ARGS, success=True):
        result = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
        self.assertEqual(result.returncode == 0, success, result.stdout)
        return result.stdout

    def test_inventory_tracks_template_sources(self):
        inventory = json.loads(init.INVENTORY.read_text())
        for key, expected in inventory['files'].items():
            self.assertEqual(init.digest(Path(key).read_bytes()), expected, key)

    def test_preview_apply_repeat_and_reject_retarget(self):
        HOME.write_text(HOME.read_text().replace('Text(title,', 'Text("My screen",'))
        unrelated = Path('app/src/main/kotlin/Other.kt')
        unrelated.write_text('package independent.feature\n')
        Path('local.properties').write_text('sdk.dir=/custom')
        Path('notes').write_text('untouched')
        before = snapshot()
        self.cli(ARGS + ['--dry-run', '--sample', 'empty'])
        self.assertEqual(snapshot(), before)
        self.cli()
        moved = Path(str(HOME).replace(init.SOURCE, PACKAGE.replace('.', '/')))
        self.assertIn('My screen', moved.read_text())
        self.assertIn('package ' + PACKAGE, moved.read_text())
        self.assertFalse(HOME.exists())
        self.assertEqual(json.loads(init.RECORD.read_text())['name'], NAME)
        self.assertIn('Ink', ET.parse(init.STRINGS).find("string[@name='app_name']").text)
        self.assertEqual(Path('notes').read_text(), 'untouched')
        self.assertEqual(unrelated.read_text(), 'package independent.feature\n')
        self.assertEqual(Path('local.properties').read_text(), 'sdk.dir=/custom')
        self.assertTrue(all(not p.exists() for p in init.REMOVE))
        self.assertTrue(Path('.github/workflows/checks.yml').exists())
        after = snapshot()
        self.assertIn('Already initialized', self.cli())
        self.cli(ARGS[:-1] + ['org.another.app'], success=False)
        self.assertEqual(snapshot(), after)

    def test_invalid_input(self):
        for name, package in [('', PACKAGE), (' ', PACKAGE), (NAME, 'org.class.app'), (NAME, 'Org.test'),
                              (NAME, '../escape'), (NAME, 'org..app'), (NAME, init.BASE)]:
            with self.assertRaises(ValueError):
                init.plan(name, package)

    def test_no_partial_edits_on_conflict(self):
        for path in (HOME, init.SETTINGS, init.GRADLE, next(iter(init.REMOVE)), init.STRINGS):
            original = path.read_bytes()
            path.write_text('manually edited')
            before = snapshot()
            self.cli(ARGS + ['--dry-run'], success=False)
            self.cli(success=False)
            self.assertEqual(snapshot(), before)
            path.write_bytes(original)
        HOME.unlink()
        self.cli(success=False)

    def test_ambiguous_identity(self):
        for path, extra in [(init.SETTINGS, 'rootProject.name = "another"'),
                            (init.GRADLE, 'applicationId = "other.app"'),
                            (HOME, 'package edited.code')]:
            original = path.read_text()
            path.write_text(original + '\n' + extra)
            before = snapshot()
            self.cli(ARGS + ['--dry-run'], success=False)
            self.cli(success=False)
            self.assertEqual(snapshot(), before)
            path.write_text(original)

    def test_collision_and_escaping_link(self):
        dest = Path(str(HOME).replace(init.SOURCE, PACKAGE.replace('.', '/')))
        dest.parent.mkdir(parents=True)
        dest.write_text('collision')
        self.cli(success=False)
        dest.unlink()
        dest.symlink_to(Path.cwd().parent / 'outside')
        self.cli(success=False)
        self.assertFalse((Path.cwd().parent / 'outside').exists())

    def test_failures_and_interruption(self):
        for fail_at, exception in [(init.GRADLE, OSError), (HOME, OSError), (HOME, SystemExit)]:
            before = snapshot()
            original = init.replace

            def fail_once(path, staged):
                original(path, staged)
                if path == fail_at and not getattr(fail_once, 'fired', False):
                    fail_once.fired = True
                    raise exception('injected')

            with patch.object(init, 'replace', fail_once), self.assertRaises(exception):
                init.apply(init.plan(NAME, PACKAGE))
            if exception is SystemExit:
                self.cli(success=False)
                self.cli(['scripts/init-project.sh', '--rollback'])
            self.assertEqual(snapshot(), before)

    def test_concurrent_edit_survives(self):
        changes = init.plan(NAME, PACKAGE)
        HOME.write_text('new work')
        with self.assertRaises(ValueError):
            init.apply(changes)
        self.assertEqual(HOME.read_text(), 'new work')
        self.assertFalse(init.JOURNAL.exists())


if __name__ == '__main__':
    unittest.main()
