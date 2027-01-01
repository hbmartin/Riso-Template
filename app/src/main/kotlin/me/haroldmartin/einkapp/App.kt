package me.haroldmartin.einkapp

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import me.haroldmartin.einkapp.diagnostics.Diagnostics
import me.haroldmartin.einkapp.foundation.Destination
import me.haroldmartin.einkapp.foundation.EditorActions
import me.haroldmartin.einkapp.foundation.EditorState
import me.haroldmartin.einkapp.settings.SettingsEdit
import me.haroldmartin.einkapp.settings.SettingsScreen
import me.haroldmartin.einkapp.settings.SettingsState
import me.haroldmartin.einkapp.settings.Status
import me.haroldmartin.einkapp.settings.ThemeChoice
import me.haroldmartin.riso.RisoPageKeys
import me.haroldmartin.riso.RisoPaging
import me.haroldmartin.riso.RisoScaffold
import me.haroldmartin.riso.RisoTheme
import me.haroldmartin.riso.RisoThemeDefaults
import me.haroldmartin.riso.rememberRisoScaffoldPagingState

@Composable
@ReadOnlyComposable
internal fun ThemeChoice.palette() = when (this) {
    ThemeChoice.System -> RisoThemeDefaults.systemThemeColors()
    ThemeChoice.Paper -> RisoThemeDefaults.colors
    ThemeChoice.Ink -> RisoThemeDefaults.darkColors
}

@Composable
internal fun App(
    state: SettingsState,
    onUpdate: (SettingsEdit) -> Unit,
    onRetry: () -> Unit,
    editor: EditorState<Feature>,
    actions: EditorActions<Feature>,
) {
    val isSettingsOpen = editor.session.isSettingsOpen
    BackHandler(enabled = isSettingsOpen) { actions.navigate(Destination.Home) }
    RisoTheme(colors = state.settings.theme.palette()) {
        val paging = RisoPaging(keys = state.settings.isHardwarePagingEnabled)
        if (state.status == Status.Loading) {
            Box(Modifier.fillMaxSize().background(RisoTheme.colors.background))
        } else if (isSettingsOpen) {
            Diagnostics(paging = paging) { tools ->
                SinglePage(paging) {
                    SettingsScreen(state, onUpdate, onRetry) { actions.navigate(Destination.Home) }
                    tools()
                }
            }
        } else {
            Home(title = stringResource(R.string.app_name), state = editor, actions = actions, paging = paging)
        }
    }
}

@Composable
internal fun SinglePage(paging: RisoPaging, content: @Composable () -> Unit) {
    val pages = rememberRisoScaffoldPagingState()
    RisoPageKeys(pager = pages.primary, enabled = paging.keys)
    RisoScaffold(paging = paging, pagingState = pages, primaryPane = content)
}
