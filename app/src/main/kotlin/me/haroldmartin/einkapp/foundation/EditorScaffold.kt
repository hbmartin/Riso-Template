package me.haroldmartin.einkapp.foundation

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.focusGroup
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.PointerEventType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource
import me.haroldmartin.einkapp.R
import me.haroldmartin.riso.RisoBanner
import me.haroldmartin.riso.RisoButton
import me.haroldmartin.riso.RisoButtonEmphasis
import me.haroldmartin.riso.RisoDialog
import me.haroldmartin.riso.RisoPageKeys
import me.haroldmartin.riso.RisoPagedScroll
import me.haroldmartin.riso.RisoPaging
import me.haroldmartin.riso.RisoPane
import me.haroldmartin.riso.RisoScaffold
import me.haroldmartin.riso.RisoTheme
import me.haroldmartin.riso.rememberRisoPageState
import me.haroldmartin.riso.rememberRisoPagedListState
import me.haroldmartin.riso.risoVerticalScroll

private fun Modifier.activatePane(activate: () -> Unit) = onFocusChanged {
    if (it.hasFocus) activate()
}.focusGroup().pointerInput(activate) {
    awaitPointerEventScope {
        while (true) {
            if (awaitPointerEvent(PointerEventPass.Initial).type == PointerEventType.Press) activate()
        }
    }
}

/** Route both focused and unhandled hardware keys to just one visible pane. */
@Composable
internal fun <T : Record> EditorScaffold(
    state: EditorState<T>,
    actions: EditorActions<T>,
    paging: RisoPaging,
    list: @Composable (ListPane) -> Unit,
    editor: @Composable (T) -> Unit,
) {
    val draft = state.session.draft.takeIf { state.load == Load.Ready }
    val focus = LocalFocusManager.current
    val listPages = rememberRisoPagedListState()
    val editPages = rememberRisoPageState()
    var isListActive by rememberSaveable { mutableStateOf(true) }
    var isTyping by remember(draft?.id) { mutableStateOf(false) }
    val isListTarget = draft == null || (isListActive && listPages.position != null)
    val areKeysEnabled = paging.keys && !state.isPromptOpen && !isTyping
    RisoPageKeys(pager = if (isListTarget) listPages else editPages, enabled = areKeysEnabled)
    BackHandler(enabled = draft != null) { actions.navigate(Destination.Home) }
    RisoScaffold(
        // The app draws edge to edge, so nothing else keeps the editor above the soft keyboard.
        modifier = Modifier.imePadding(),
        activePane = if (draft == null) RisoPane.Primary else RisoPane.Secondary,
        scrollPanes = false,
        topBar = draftRecoveryBar(state),
        primaryPane = {
            Column(
                Modifier.fillMaxSize().activatePane {
                    if (isTyping) focus.clearFocus()
                    isListActive = true
                },
            ) {
                list(ListPane(listPages, paging.copy(keys = areKeysEnabled && isListTarget)))
            }
        },
        secondaryPane = draft?.let { value ->
            {
                key(value.id) {
                    RisoPagedScroll(
                        state = editPages,
                        verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.large),
                        paging = paging.copy(keys = areKeysEnabled && !isListTarget),
                        modifier = Modifier.fillMaxSize().activatePane { isListActive = false },
                    ) {
                        Column(Modifier.onFocusChanged { isTyping = it.hasFocus }.focusGroup()) {
                            editor(value)
                        }
                        EditorControls(state, actions)
                    }
                }
            }
        },
    )
    if (state.isPromptOpen) LeavePrompt(actions, draft?.isValid == true)
}

private fun draftRecoveryBar(state: EditorState<*>): (@Composable () -> Unit)? =
    if (state.load == Load.Ready && state.session.isDraftRecoveryFailed) {
        { RisoBanner(message = stringResource(R.string.draft_recovery_failed)) }
    } else {
        null
    }

@Composable
private fun <T : Record> EditorControls(state: EditorState<T>, actions: EditorActions<T>) {
    val hasFailed = state.session.isSaveFailed
    val saveLabel = when {
        state.isSaving -> R.string.saving
        hasFailed -> R.string.retry
        else -> R.string.save
    }
    Column(verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium)) {
        if (hasFailed) Text(stringResource(R.string.save_failed))
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium),
            verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.small),
        ) {
            RisoButton(onClick = { actions.navigate(Destination.Home) }, enabled = !state.isSaving) {
                Text(stringResource(R.string.back))
            }
            RisoButton(
                onClick = actions::save,
                enabled = !state.isSaving && state.session.draft?.isValid == true,
                emphasis = RisoButtonEmphasis.Strong,
            ) { Text(stringResource(saveLabel)) }
        }
    }
}

@Composable
private fun LeavePrompt(actions: EditorActions<*>, isValid: Boolean) {
    RisoDialog(onDismissRequest = actions::cancel) {
        Column(
            modifier = Modifier.risoVerticalScroll(rememberScrollState(), paging = RisoPaging(keys = false))
                .padding(RisoTheme.spacing.large),
            verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium),
        ) {
            Text(stringResource(R.string.unsaved), style = RisoTheme.typography.heading)
            RisoButton(onClick = actions::cancel) { Text(stringResource(R.string.cancel)) }
            RisoButton(onClick = actions::save, enabled = isValid) { Text(stringResource(R.string.save)) }
            RisoButton(onClick = actions::discard) { Text(stringResource(R.string.discard)) }
        }
    }
}
