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
sys.path[:0] = [str(ROOT / 'scripts/tests'), str(ROOT / 'scripts')]
import init_project as init
from git_fixture import isolated_git

PACKAGE = 'me.example.fieldnotes'
NAME = "L'été & Ink"
ARGS = ['scripts/init-project.sh', '--name', NAME, '--package', PACKAGE]
ROLLBACK = ['scripts/init-project.sh', '--rollback']
HOME = Path('app/src/main/kotlin') / init.SOURCE / 'Home.kt'
TEMPLATE_WORKFLOW = Path('.github/workflows/template.yml')


def snapshot():
    return {str(p): (p.stat().st_mode, init.digest(p.read_bytes())) for p in Path('.').rglob('*')
            if p.is_file() and not p.is_symlink()}


def copy_project(dest):
    ignore = shutil.ignore_patterns('.git', '.idea', '.gradle', '.kotlin', 'build', 'local.properties',
                                    '__pycache__', '*.keystore', '*.jks', '*.p12', '*.pfx', '.riso-init',
                                    '.riso-stage-*', 'opencode.jsonc', 'reviews_triage', 'triage_decisions.db*')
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

    def test_retired_option_never_writes(self):
        before = snapshot()
        for args in (['--sample', 'empty'], ['--sample=empty', '--dry-run']):
            self.assertIn('Retry without --sample empty', self.cli(ARGS + args, success=False))
            self.assertEqual(snapshot(), before)

    def test_inventory_tracks_template_sources(self):
        inventory = json.loads(init.INVENTORY.read_text())
        for key, expected in inventory['files'].items():
            self.assertEqual(init.digest(Path(key).read_bytes()), expected, key)

    def test_apps_record_the_newest_version_without_the_changelog(self):
        newest = next(line for line in init.CHANGELOG.read_text().splitlines() if line.startswith('## '))
        self.cli()
        self.assertEqual('## ' + json.loads(init.RECORD.read_text())['template'], newest)
        self.assertFalse(init.CHANGELOG.exists())

    def test_edited_changelog_is_kept(self):
        notes = init.CHANGELOG.read_text() + '\n## My first release\n'
        init.CHANGELOG.write_text(notes)
        before = snapshot()
        self.assertIn('Edited CHANGELOG.md would be removed', self.cli(ARGS + ['--dry-run'], success=False))
        self.cli(success=False)
        self.assertEqual(snapshot(), before)
        renamed = init.CHANGELOG.rename('NOTES.md')
        self.cli()
        self.assertEqual(renamed.read_text(), notes)

    def test_preview_apply_and_remove_the_initializer(self):
        HOME.write_text(HOME.read_text().replace('RisoTopBar(title = title)', 'RisoTopBar(title = "My screen")'))
        agent_notes = '\n## App instructions\n\nKeep my project notes.\n'
        agents = init.AGENTS.read_text().replace('# Riso Template', '# My app', 1) + agent_notes
        init.AGENTS.write_text(agents)
        TEMPLATE_WORKFLOW.write_text(TEMPLATE_WORKFLOW.read_text() + '\n# Local workflow edit\n')
        init.SCRIPT.write_text(init.SCRIPT.read_text() + '\n# Local initializer edit\n')
        unrelated = Path('app/src/main/kotlin/Other.kt')
        unrelated.write_text('package independent.feature\n')
        Path('local.properties').write_text('sdk.dir=/custom')
        Path('notes').write_text('untouched')
        before = snapshot()
        preview = self.cli(ARGS + ['--dry-run'])
        self.assertIn('(Items)', preview)
        self.assertIn(f'remove {TEMPLATE_WORKFLOW}', preview.splitlines())
        self.assertIn(f'remove {init.SCRIPT}', preview.splitlines())
        self.assertIn(f'remove {init.LAUNCHER}', preview.splitlines())
        self.assertIn(f'edit {init.AGENTS}', preview.splitlines())
        self.assertEqual(snapshot(), before)
        self.assertIn('(Items)', self.cli())
        self.assertEqual(json.loads(init.RECORD.read_text())['profile'], 'items')
        expected_agents = '# My app\n\n' + agents.split('<!-- end template setup -->\n\n', 1)[1]
        self.assertEqual(init.AGENTS.read_text(), expected_agents)
        moved = Path(str(HOME).replace(init.SOURCE, PACKAGE.replace('.', '/')))
        self.assertIn('My screen', moved.read_text())
        self.assertIn('package ' + PACKAGE, moved.read_text())
        self.assertFalse(HOME.exists())
        self.assertEqual(json.loads(init.RECORD.read_text())['name'], NAME)
        self.assertIn('Ink', ET.parse(init.STRINGS).find("string[@name='app_name']").text)
        self.assertEqual(Path('notes').read_text(), 'untouched')
        self.assertEqual(unrelated.read_text(), 'package independent.feature\n')
        self.assertEqual(Path('local.properties').read_text(), 'sdk.dir=/custom')
        self.assertFalse(TEMPLATE_WORKFLOW.exists())
        self.assertTrue(all(not p.exists() for p in init.REMOVE))
        self.assertTrue(Path('.github/workflows/checks.yml').exists())
        self.assertFalse(init.SCRIPT.exists() or init.LAUNCHER.exists() or init.INVENTORY.exists())
        for path in (*Path('scripts').rglob('*'), *Path('.github').rglob('*')):
            if path.is_file():
                self.assertNotRegex(path.read_text(), 'init[-_]project|test-template', path)

    def test_agent_instructions_take_the_app_name(self):
        shipped = init.AGENTS.read_bytes()
        body = shipped.split(b'<!-- end template setup -->\n\n', 1)[1]
        title = "# L'été &amp; Ink\n\n".encode()
        for newline in (b'\n', b'\r\n'):
            init.AGENTS.write_bytes(shipped.replace(b'\n', newline))
            rendered = init.plan(NAME, PACKAGE)[init.AGENTS][1]
            self.assertEqual(rendered, (title + body).replace(b'\n', newline))
        self.assertTrue(init.plan(NAME, PACKAGE)[init.README][1].startswith(title))

    def test_edits_inside_agent_setup_are_not_discarded(self):
        original = init.AGENTS.read_text()
        end = '<!-- end template setup -->'
        init.AGENTS.write_text(original.replace(end, '- Ask before changing payments.\n\n' + end))
        before = snapshot()
        for args in (ARGS + ['--dry-run'], ARGS):
            self.assertIn('Edited AGENTS.md template setup', self.cli(args, success=False))
        self.assertEqual(snapshot(), before)
        init.AGENTS.write_text(original.replace(end, end + '\n- Ask before changing payments.'))
        self.cli()
        self.assertIn('- Ask before changing payments.', init.AGENTS.read_text())
        self.assertNotIn('Set up a new app', init.AGENTS.read_text())

    def test_invalid_input(self):
        for name, package in [('', PACKAGE), (' ', PACKAGE), (NAME, 'org.class.app'), (NAME, 'Org.test'),
                              (NAME, '../escape'), (NAME, 'org..app'), (NAME, init.BASE),
                              (NAME, 'com.my_company.notes'), (NAME, 'org2.notes')]:
            with self.assertRaises(ValueError):
                init.plan(name, package)

    @isolated_git()
    def test_git_fixtures_ignore_inherited_hook_paths(self):
        with tempfile.TemporaryDirectory() as outside:
            env = dict(os.environ, GIT_DIR=outside + '/.git', GIT_WORK_TREE=outside,
                       GIT_INDEX_FILE=outside + '/hook-index', GIT_OBJECT_DIRECTORY=outside + '/objects')
            result = subprocess.run(
                [sys.executable, '-B', '-m', 'unittest',
                 'test_init.InitializerTest.test_build_and_output_packages_are_tracked',
                 'test_init.InitializerTest.test_explicit_module_exception_keeps_its_build_outputs_ignored',
                 'test_tools.ToolsTest.test_ignored_gradle_inputs_block_signing_but_build_artifacts_do_not',
                 'test_tools.ToolsTest.test_generated_plugin_and_source_outputs_leave_tag_clean',
                 'test_tools.ToolsTest.test_nested_repositories_are_checked_for_actual_build_inputs',
                 'test_tools.ToolsTest.test_committed_modules_inside_build_directories_are_not_generated_output',
                 'test_tools.ToolsTest.test_nested_links_outside_the_checkout_block_signing',
                 'test_tools.ToolsTest.test_unusual_file_names_are_checked_and_escaped',
                 'test_tools.ToolsTest.test_retired_initializer_copies_are_not_release_inputs',
                 'test_tools.ToolsTest.test_hidden_untracked_source_blocks_release_record_and_signing'],
                cwd='scripts/tests', env=env, text=True, capture_output=True, timeout=60,
            )
            self.assertEqual(list(Path(outside).iterdir()), [])
            self.assertEqual(result.returncode, 0, result.stderr)

    @isolated_git()
    def test_explicit_module_exception_keeps_its_build_outputs_ignored(self):
        subprocess.run(['git', 'init', '-q'], check=True)
        with Path('.gitignore').open('a') as rules:
            rules.write('\n!/features/output/\n')
        module = Path('features/output')
        source = module / 'src/main/kotlin/feature/Home.kt'
        source.parent.mkdir(parents=True)
        source.touch()
        (module / 'build.gradle.kts').touch()
        for name in ('build', 'output'):
            (module / name).mkdir()
            (module / name / 'artifact').touch()
        subprocess.run(['git', 'add', 'features'], check=True)
        staged = subprocess.check_output(['git', 'ls-files', 'features'], text=True).splitlines()
        self.assertCountEqual(staged, [str(source), str(module / 'build.gradle.kts')])

    @isolated_git()
    def test_build_and_output_packages_are_tracked(self):
        git = ['git', '-c', 'core.excludesFile=/dev/null']
        subprocess.run([*git, 'init', '-q'], check=True)
        self.cli(ARGS[:-1] + ['build.buf2.output'])
        for module in ('.', 'app', 'feature', 'buildSrc', 'build-logic', 'features/reader'):
            for name in ('build', 'output'):
                folder = Path(module, name)
                folder.mkdir(parents=True)
                (folder / 'artifact').touch()
        subprocess.run([*git, 'add', '-A'], check=True)
        staged = subprocess.check_output([*git, 'ls-files'], text=True).splitlines()
        sources = {str(path) for path in Path('app/src').rglob('*.kt')}
        self.assertIn('app/src/main/kotlin/build/buf2/output/Home.kt', sources)
        self.assertEqual({name for name in staged if name.endswith('.kt')}, sources)
        self.assertFalse(any(name.endswith('/artifact') for name in staged))

    def test_shared_prefix_allows_new_identity_and_still_rejects_stale_references(self):
        package = init.BASE + 'notes'
        args = ARGS[:-1] + [package]
        original = HOME.read_text()
        for stale in (init.BASE + '.Home', init.SOURCE + '/Home.kt'):
            HOME.write_text(original + '\n// ' + stale)
            self.assertIn('Unrecognized reference', self.cli(args + ['--dry-run'], success=False))
        HOME.write_text(original)
        self.cli(args + ['--dry-run'])
        self.cli(args)
        moved = Path(str(HOME).replace(init.SOURCE, package.replace('.', '/')))
        self.assertIn('package ' + package, moved.read_text())

    def test_writable_checkout_in_read_only_parent(self):
        parent = Path.cwd().parent
        mode = parent.stat().st_mode
        try:
            parent.chmod(0o555)
            self.cli()
        finally:
            parent.chmod(mode)
        self.assertFalse(list(Path.cwd().glob('.riso-stage-*')))

    def test_no_partial_edits_on_conflict(self):
        for path in (HOME, init.SETTINGS, init.GRADLE, init.STRINGS):
            original = path.read_bytes()
            path.write_text('manually edited')
            before = snapshot()
            self.cli(ARGS + ['--dry-run'], success=False)
            self.cli(success=False)
            self.assertEqual(snapshot(), before)
            path.write_bytes(original)
        HOME.unlink()
        self.cli(success=False)

    def test_unknown_inventory_path_is_rejected(self):
        path = Path('.github/workflows/extra.yml')
        path.write_text('name: Extra workflow\n')
        inventory = json.loads(init.INVENTORY.read_text())
        inventory['files'][str(path)] = init.digest(path.read_bytes())
        init.INVENTORY.write_text(json.dumps(inventory))
        before = snapshot()
        self.assertIn(f'Unknown managed path: {path}', self.cli(success=False))
        self.assertEqual(snapshot(), before)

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
        for fail_at, exception in [(init.GRADLE, OSError), (HOME, OSError), (HOME, SystemExit), (init.INVENTORY, SystemExit)]:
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
                self.assertIn('Unfinished initialization', self.cli(success=False))
                self.cli(ROLLBACK)
            self.assertEqual(snapshot(), before)

    def interrupt_before_retirement(self):
        with patch.object(init, 'retire_journal', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            init.apply(init.plan(NAME, PACKAGE))

    def test_rollback_after_every_change_does_not_run_the_backup(self):
        TEMPLATE_WORKFLOW.write_text(TEMPLATE_WORKFLOW.read_text() + '\n# Local workflow edit\n')
        init.SCRIPT.write_text(init.SCRIPT.read_text() + '\n# Local initializer edit\n')
        before = snapshot()
        self.interrupt_before_retirement()
        self.assertIn('Unfinished initialization', self.cli(success=False))
        (init.JOURNAL / 'before' / init.SCRIPT).write_text('')
        self.cli(ROLLBACK)
        self.assertEqual(snapshot(), before)

    def test_rollback_preflights_all_backups_and_new_edits(self):
        original = snapshot()
        self.interrupt_before_retirement()
        for path, message in [(init.JOURNAL / 'before' / HOME, 'backup'),
                              (next(Path('app/src/main').rglob('Home.kt')), 'New edits')]:
            data = path.read_bytes()
            mode = path.stat().st_mode
            if message == 'backup':
                path.unlink()
            else:
                path.write_bytes(data + b'// new work')
            before = snapshot()
            self.assertIn(message, self.cli(ROLLBACK, success=False))
            self.assertEqual(snapshot(), before)
            path.write_bytes(data)
            # A recreated backup otherwise inherits the test runner's umask.
            path.chmod(mode)
        self.cli(ROLLBACK)
        self.assertEqual(snapshot(), original)

    def test_missing_active_marker_cannot_discard_changes(self):
        self.interrupt_before_retirement()
        (init.JOURNAL / 'active').unlink()
        before = snapshot()
        self.assertIn('Missing active marker', self.cli(ROLLBACK, success=False))
        self.assertEqual(snapshot(), before)

    def test_interruption_before_activation_preserves_subsequent_edits(self):
        with patch.object(Path, 'touch', side_effect=SystemExit), self.assertRaises(SystemExit):
            init.apply(init.plan(NAME, PACKAGE))
        self.assertTrue(init.JOURNAL.is_dir())
        self.assertFalse((init.JOURNAL / 'active').exists())
        HOME.write_text(HOME.read_text() + '\n// Edited after interruption\n')
        before = snapshot()
        self.cli(ROLLBACK)
        self.assertEqual(snapshot(), {k: v for k, v in before.items() if not k.startswith('.riso-init/')})
        self.cli()
        self.assertIn('Edited after interruption', next(Path('app/src/main').rglob('Home.kt')).read_text())

    def test_missing_active_marker_after_replacement_and_edit_keeps_backup(self):
        replace = init.replace

        def interrupt(path, staged):
            replace(path, staged)
            if path == init.AGENTS:
                raise SystemExit

        with patch.object(init, 'replace', interrupt), self.assertRaises(SystemExit):
            init.apply(init.plan(NAME, PACKAGE))
        (init.JOURNAL / 'active').unlink()
        init.AGENTS.write_text(init.AGENTS.read_text() + '\nMy notes\n')
        before = snapshot()
        self.assertIn('Missing active marker', self.cli(ROLLBACK, success=False))
        self.assertEqual(snapshot(), before)

    def test_rollback_can_resume_after_consuming_a_backup(self):
        before = snapshot()
        self.interrupt_before_retirement()
        replace = init.replace

        def interrupt(path, staged):
            replace(path, staged)
            raise KeyboardInterrupt

        with patch.object(init, 'replace', interrupt), self.assertRaises(KeyboardInterrupt):
            init.rollback()
        self.assertFalse((init.JOURNAL / 'before' / init.INVENTORY).exists())
        self.cli(ROLLBACK)
        self.assertEqual(snapshot(), before)

    def test_interrupted_deletion_only_affects_retired_files(self):
        # tempfile may import rmtree by value. Intercept the public cleanup boundary.
        cleanup = tempfile.TemporaryDirectory.cleanup

        def interrupt(directory):
            retired = Path(directory.name) / 'retired'
            if retired.exists():
                self.assertFalse(init.JOURNAL.exists())
                (retired / 'active').unlink()
                # The interrupted cleanup never finishes. Finish it after the test instead of at garbage collection.
                self.addCleanup(cleanup, directory)
                raise KeyboardInterrupt
            cleanup(directory)

        with patch.object(tempfile.TemporaryDirectory, 'cleanup', interrupt), self.assertRaises(KeyboardInterrupt):
            init.apply(init.plan(NAME, PACKAGE))
        self.assertFalse(init.JOURNAL.exists())
        # Setup is complete here. The scripts that outlived it must not change anything.
        after = snapshot()
        self.assertIn('Already initialized', self.cli(success=False))
        self.assertIn('No interrupted operation', self.cli(ROLLBACK, success=False))
        self.assertEqual(snapshot(), after)
        self.assertTrue(init.RECORD.exists())

    def test_stale_plan_cannot_undo_another_successful_run(self):
        changes = init.plan(NAME, PACKAGE)
        rename = Path.rename
        completed = {}

        def publish_after_other_run(path, target):
            if target == init.JOURNAL:
                self.cli()
                completed.update(snapshot())
            return rename(path, target)

        with patch.object(Path, 'rename', publish_after_other_run), self.assertRaisesRegex(ValueError, 'during staging'):
            init.apply(changes)
        self.assertEqual(snapshot(), {k: v for k, v in completed.items() if not k.startswith('.riso-stage-')})
        self.assertFalse(init.JOURNAL.exists())

    def test_concurrent_edit_survives(self):
        changes = init.plan(NAME, PACKAGE)
        HOME.write_text('new work')
        with self.assertRaises(ValueError):
            init.apply(changes)
        self.assertEqual(HOME.read_text(), 'new work')
        self.assertFalse(init.JOURNAL.exists())


if __name__ == '__main__':
    unittest.main()
