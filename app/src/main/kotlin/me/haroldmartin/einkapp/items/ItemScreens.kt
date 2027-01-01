package me.haroldmartin.einkapp.items

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import me.haroldmartin.einkapp.R
import me.haroldmartin.einkapp.foundation.Destination
import me.haroldmartin.einkapp.foundation.EditorActions
import me.haroldmartin.einkapp.foundation.EditorState
import me.haroldmartin.einkapp.foundation.ListPane
import me.haroldmartin.einkapp.foundation.limitNote
import me.haroldmartin.einkapp.foundation.textLimit
import me.haroldmartin.riso.RisoButton
import me.haroldmartin.riso.RisoButtonEmphasis
import me.haroldmartin.riso.RisoEmptyState
import me.haroldmartin.riso.RisoListItem
import me.haroldmartin.riso.RisoPagedColumn
import me.haroldmartin.riso.RisoTextField
import me.haroldmartin.riso.RisoTheme

private val nameLimit = textLimit(NAME_LIMIT)
private val descriptionLimit = textLimit(DESCRIPTION_LIMIT)

@Composable
internal fun ItemRows(state: EditorState<Item>, actions: EditorActions<Item>, pane: ListPane) {
    RisoButton(
        onClick = { actions.navigate(Destination.Add) },
        emphasis = RisoButtonEmphasis.Strong,
        enabled = !state.isSaving,
    ) { Text(stringResource(R.string.add_item)) }
    if (state.records.isEmpty()) {
        RisoEmptyState(message = stringResource(R.string.empty_items), supporting = stringResource(R.string.empty_hint))
    } else {
        RisoPagedColumn(
            items = state.records,
            itemKey = Item::id,
            state = pane.pager,
            keys = pane.paging.keys,
        ) { item ->
            RisoListItem(
                title = { Text(item.name, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                selected = state.session.draft?.id == item.id,
                enabled = !state.isSaving,
                onClick = { actions.navigate(Destination.Open(item.id)) },
                supporting = if (item.description.isBlank()) {
                    null
                } else {
                    { Text(item.description, maxLines = 2, overflow = TextOverflow.Ellipsis) }
                },
            )
        }
    }
}

@Composable
internal fun ItemFields(item: Item, isEnabled: Boolean, onEdit: (Item) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium)) {
        Text(stringResource(R.string.edit_item), style = RisoTheme.typography.heading)
        RisoTextField(
            value = item.name,
            onValueChange = { onEdit(item.copy(name = it)) },
            modifier = Modifier.testTag("name"),
            enabled = isEnabled,
            label = stringResource(R.string.item_name),
            supportingText = limitNote(item.name, NAME_LIMIT),
            lineLimits = TextFieldLineLimits.SingleLine,
            inputTransformation = nameLimit,
        )
        RisoTextField(
            value = item.description,
            onValueChange = { onEdit(item.copy(description = it)) },
            modifier = Modifier.testTag("description"),
            enabled = isEnabled,
            label = stringResource(R.string.description),
            supportingText = limitNote(item.description, DESCRIPTION_LIMIT),
            lineLimits = TextFieldLineLimits.MultiLine(minHeightInLines = 3),
            inputTransformation = descriptionLimit,
        )
    }
}
