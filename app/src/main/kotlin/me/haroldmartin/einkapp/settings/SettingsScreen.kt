package me.haroldmartin.einkapp.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import me.haroldmartin.einkapp.R
import me.haroldmartin.riso.RisoButton
import me.haroldmartin.riso.RisoRadioGroup
import me.haroldmartin.riso.RisoSwitchRow
import me.haroldmartin.riso.RisoTheme

@Composable
internal fun SettingsScreen(
    state: SettingsState,
    onUpdate: (Settings) -> Unit,
    onRetry: () -> Unit,
    onBack: () -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium)) {
        val isEnabled = state.status == Status.Ready || state.status == Status.WriteError
        val settings = state.settings
        RisoButton(onClick = onBack) { Text(stringResource(R.string.back)) }
        Text(stringResource(R.string.settings), style = RisoTheme.typography.title)
        if (state.status == Status.ReadError || state.status == Status.WriteError) {
            val error = if (state.status == Status.ReadError) R.string.read_error else R.string.write_error
            Text(stringResource(error))
            RisoButton(onClick = onRetry) { Text(stringResource(R.string.retry)) }
        }
        Text(stringResource(R.string.theme), style = RisoTheme.typography.label)
        RisoRadioGroup(
            options = ThemeChoice.entries,
            selected = settings.theme,
            onSelectionChange = { onUpdate(settings.copy(theme = it)) },
            enabled = isEnabled,
        ) { choice ->
            val label = when (choice) {
                ThemeChoice.System -> R.string.system
                ThemeChoice.Paper -> R.string.paper
                ThemeChoice.Ink -> R.string.ink
            }
            Text(stringResource(label))
        }
        RisoSwitchRow(
            checked = settings.isHardwarePagingEnabled,
            onCheckedChange = { onUpdate(settings.copy(isHardwarePagingEnabled = it)) },
            enabled = isEnabled,
        ) { Text(stringResource(R.string.hardware_paging)) }
        Text(stringResource(R.string.paging_hint), style = RisoTheme.typography.supporting)
    }
}
