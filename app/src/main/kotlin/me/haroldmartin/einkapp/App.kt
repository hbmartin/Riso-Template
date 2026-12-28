package me.haroldmartin.einkapp

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import me.haroldmartin.einkapp.diagnostics.Diagnostics
import me.haroldmartin.einkapp.settings.SettingsEdit
import me.haroldmartin.einkapp.settings.SettingsScreen
import me.haroldmartin.einkapp.settings.SettingsState
import me.haroldmartin.einkapp.settings.Status
import me.haroldmartin.einkapp.settings.ThemeChoice
import me.haroldmartin.riso.RisoButton
import me.haroldmartin.riso.RisoPaging
import me.haroldmartin.riso.RisoScaffold
import me.haroldmartin.riso.RisoTheme
import me.haroldmartin.riso.RisoThemeDefaults

@Composable
@ReadOnlyComposable
internal fun ThemeChoice.palette() = when (this) {
    ThemeChoice.System -> RisoThemeDefaults.systemThemeColors()
    ThemeChoice.Paper -> RisoThemeDefaults.colors
    ThemeChoice.Ink -> RisoThemeDefaults.darkColors
}

@Composable
internal fun App(state: SettingsState, onUpdate: (SettingsEdit) -> Unit, onRetry: () -> Unit) {
    var isSettingsOpen by rememberSaveable { mutableStateOf(false) }
    BackHandler(enabled = isSettingsOpen) { isSettingsOpen = false }
    RisoTheme(colors = state.settings.theme.palette()) {
        val paging = RisoPaging(keys = state.settings.isHardwarePagingEnabled)
        if (state.status == Status.Loading) {
            Box(Modifier.fillMaxSize().background(RisoTheme.colors.background))
        } else if (isSettingsOpen) {
            Diagnostics(paging = paging) { tools ->
                RisoScaffold(
                    paging = paging,
                    primaryPane = {
                        SettingsScreen(state, onUpdate, onRetry) { isSettingsOpen = false }
                        tools()
                    },
                )
            }
        } else {
            RisoScaffold(
                paging = paging,
                primaryPane = {
                    Home(title = stringResource(R.string.app_name))
                    RisoButton(onClick = { isSettingsOpen = true }) { Text(stringResource(R.string.settings)) }
                },
            )
        }
    }
}
