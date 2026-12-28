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

private fun pagingEdit(checked: Boolean, status: Status): SettingsEdit = { latest ->
    // During a save, toggle the queued value. After an error, honor the visible switch.
    val isEnabled = if (status == Status.Saving) !latest.isHardwarePagingEnabled else checked
    latest.copy(isHardwarePagingEnabled = isEnabled)
}

@Composable
internal fun SettingsScreen(
    state: SettingsState,
    onUpdate: (SettingsEdit) -> Unit,
    onRetry: () -> Unit,
    onBack: () -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium)) {
        // The model serializes writes. Disabling a focused row even briefly drops keyboard focus.
        val hasReadError = state.status == Status.ReadError || state.status == Status.RetryingRead
        val isEnabled = state.status != Status.Loading && !hasReadError
        val settings = state.settings
        RisoButton(onClick = onBack) { Text(stringResource(R.string.back)) }
        Text(stringResource(R.string.settings), style = RisoTheme.typography.title)
        if (hasReadError || state.status == Status.WriteError) {
            val error = if (hasReadError) R.string.read_error else R.string.write_error
            Text(stringResource(error))
            RisoButton(onClick = onRetry) { Text(stringResource(R.string.retry)) }
        }
        Text(stringResource(R.string.theme), style = RisoTheme.typography.label)
        RisoRadioGroup(
            options = ThemeChoice.entries,
            selected = settings.theme,
            onSelectionChange = { choice -> onUpdate { it.copy(theme = choice) } },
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
            onCheckedChange = { onUpdate(pagingEdit(it, state.status)) },
            enabled = isEnabled,
        ) { Text(stringResource(R.string.hardware_paging)) }
        Text(stringResource(R.string.paging_hint), style = RisoTheme.typography.supporting)
    }
}
