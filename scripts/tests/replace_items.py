"""In a disposable generated app, replace the sample with a checklist feature."""
import json
import re
from pathlib import Path
import shutil

package = json.loads(Path('.riso.json').read_text())['package']
if package != 'me.example.fieldnotes' or Path('.git').exists():
    raise SystemExit('Run via scripts/test-template.sh --build in the temporary fixture only.')

src = Path('app/src')
main = src / 'main/kotlin' / package.replace('.', '/')
tests = src / 'test/kotlin' / package.replace('.', '/')
preview = src / 'screenshotTest/kotlin/preview/ItemPreviews.kt'


def change(path, before, after):
    text = path.read_text()
    if before not in text:
        raise ValueError(f'Update the replacement fixture for {path.name}: {before}')
    path.write_text(text.replace(before, after))


def adapt(path):
    # Only touch the integration points, feature-specific tests, previews and feature package.
    text = path.read_text().replace('items', 'tasks').replace('Item', 'Task').replace('itemModel', 'taskModel')
    text = text.replace('Edit item', 'Edit task').replace('Add item', 'Add task').replace('item data', 'task data')
    text = re.sub(r'(^import me\.example\..*\n)+', lambda group: ''.join(sorted(group[0].splitlines(True))), text, flags=re.M)
    target = path.with_name(path.name.replace('Item', 'Task'))
    if target != path:
        path.rename(target)
    target.write_text(text)
    return target


feature = (main / 'items').rename(main / 'tasks')
(feature / 'ItemScreens.kt').unlink()
model = adapt(feature / 'Item.kt')
change(model, 'val name:', 'val title:')
change(model, 'name.isNotBlank()', 'title.isNotBlank()')
change(model, 'val description: String = "",', 'val steps: String = "",\n    val isDone: Boolean = false,')
adapt(feature / 'DeviceItems.kt')
adapt(main / 'Home.kt')
adapt(tests / 'testing/Fixtures.kt')
model_tests = adapt(tests / 'EditorTest.kt')
change(model_tests, 'name = "Charcoal"', 'title = "Charcoal"')
change(model_tests, '"name":"Pencil"', '"title":"Pencil"')
ui = adapt(tests / 'ItemsTest.kt')
change(ui, '?.name)', '?.title)\n        assertEquals(true, store.records.singleOrNull()?.isDone)')
change(ui, '        ui.onNodeWithText("Save").performScrollTo().performClick()',
       '        ui.onNodeWithText("Completed").performScrollTo().performClick()\n'
       '        ui.onNodeWithText("Save").performScrollTo().performClick()')
device = src / 'androidTest/kotlin' / package.replace('.', '/') / 'RestartTest.kt'
change(device, 'Add item', 'Add task')
change(adapt(preview), 'Task(1, "Pencil", "Soft graphite")',
       'Task(id = 1, title = "Pencil", steps = "Pack two pencils", isDone = true)')
shutil.rmtree(src / 'screenshotTestDebug/reference/preview/ItemPreviewsKt')

strings = src / 'main/res/values/strings.xml'
for old, new in [('items', 'tasks'), ('item', 'task'), ('task_name', 'task_title'), ('>Name<', '>Title<'),
                 ('<string name="description">Description</string>',
                  '<string name="steps">Steps</string>\n    <string name="completed">Completed</string>\n'
                  '    <string name="pending">Pending</string>')]:
    change(strings, old, new)

(feature / 'TaskScreens.kt').write_text("""package PROJECT.tasks

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import PROJECT.R
import PROJECT.foundation.Destination
import PROJECT.foundation.EditorActions
import PROJECT.foundation.EditorState
import PROJECT.foundation.ListPane
import PROJECT.foundation.limitNote
import PROJECT.foundation.textLimit
import me.haroldmartin.riso.RisoButton
import me.haroldmartin.riso.RisoListItem
import me.haroldmartin.riso.RisoPagedColumn
import me.haroldmartin.riso.RisoSwitchRow
import me.haroldmartin.riso.RisoTextField
import me.haroldmartin.riso.RisoTheme

private val titleLimit = textLimit(NAME_LIMIT)
private val stepsLimit = textLimit(DESCRIPTION_LIMIT)

@Composable
internal fun TaskRows(state: EditorState<Task>, actions: EditorActions<Task>, pane: ListPane) {
    Column(verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium)) {
        RisoButton(onClick = { actions.navigate(Destination.Add) }, enabled = !state.isSaving) {
            Text(stringResource(R.string.add_task))
        }
        if (state.records.isEmpty()) {
            Text(stringResource(R.string.empty_tasks))
            Text(stringResource(R.string.empty_hint))
        } else {
            RisoPagedColumn(
                items = state.records,
                itemKey = Task::id,
                state = pane.pager,
                keys = pane.paging.keys,
            ) { task ->
                RisoListItem(
                    title = { Text(task.title) },
                    supporting = { Text(stringResource(if (task.isDone) R.string.completed else R.string.pending)) },
                    selected = state.session.draft?.id == task.id,
                    enabled = !state.isSaving,
                    onClick = { actions.navigate(Destination.Open(task.id)) },
                )
            }
        }
    }
}

@Composable
internal fun TaskFields(task: Task, isEnabled: Boolean, onEdit: (Task) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium)) {
        Text(stringResource(R.string.edit_task), style = RisoTheme.typography.heading)
        RisoTextField(
            value = task.title,
            modifier = Modifier.testTag("name"),
            label = stringResource(R.string.task_title),
            supportingText = limitNote(task.title, NAME_LIMIT),
            enabled = isEnabled,
            inputTransformation = titleLimit,
            onValueChange = { onEdit(task.copy(title = it)) },
        )
        RisoSwitchRow(
            checked = task.isDone,
            enabled = isEnabled,
            onCheckedChange = { onEdit(task.copy(isDone = it)) },
        ) { Text(stringResource(R.string.completed)) }
        RisoTextField(
            value = task.steps,
            label = stringResource(R.string.steps),
            supportingText = limitNote(task.steps, DESCRIPTION_LIMIT),
            enabled = isEnabled,
            inputTransformation = stepsLimit,
            onValueChange = { onEdit(task.copy(steps = it)) },
        )
    }
}
""".replace('PROJECT', package))
