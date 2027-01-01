package me.haroldmartin.einkapp

import android.content.Context
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.SavedStateHandle
import me.haroldmartin.einkapp.foundation.Destination
import me.haroldmartin.einkapp.foundation.EditorActions
import me.haroldmartin.einkapp.foundation.EditorScaffold
import me.haroldmartin.einkapp.foundation.EditorState
import me.haroldmartin.einkapp.foundation.ListPane
import me.haroldmartin.einkapp.foundation.Load
import me.haroldmartin.einkapp.items.DeviceItems
import me.haroldmartin.einkapp.items.Item
import me.haroldmartin.einkapp.items.ItemFields
import me.haroldmartin.einkapp.items.ItemRows
import me.haroldmartin.einkapp.items.itemModel
import me.haroldmartin.riso.RisoButton
import me.haroldmartin.riso.RisoEmptyState
import me.haroldmartin.riso.RisoPaging
import me.haroldmartin.riso.RisoTheme
import me.haroldmartin.riso.RisoTopBar

internal typealias Feature = Item

internal fun createFeature(context: Context, saved: SavedStateHandle) = itemModel(DeviceItems(context), saved)

@Composable
internal fun Home(
    title: String,
    state: EditorState<Feature>,
    actions: EditorActions<Feature>,
    paging: RisoPaging,
) {
    EditorScaffold(
        state = state,
        actions = actions,
        paging = paging,
        list = { pane -> Collection(title = title, state = state, actions = actions, pane = pane) },
        editor = { draft -> ItemFields(draft, !state.isSaving, actions::edit) },
    )
}

@Composable
private fun Collection(
    title: String,
    state: EditorState<Feature>,
    actions: EditorActions<Feature>,
    pane: ListPane,
) {
    Column(verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium)) {
        RisoTopBar(title = title) {
            RisoButton(onClick = { actions.navigate(Destination.Settings) }) { Text(stringResource(R.string.settings)) }
        }
        when (state.load) {
            Load.Loading -> Text(stringResource(R.string.loading))
            Load.Failed -> RisoEmptyState(message = stringResource(R.string.items_failed)) {
                RisoButton(onClick = actions::retryLoad) { Text(stringResource(R.string.retry)) }
            }
            Load.Ready -> ItemRows(state, actions, pane)
        }
    }
}
