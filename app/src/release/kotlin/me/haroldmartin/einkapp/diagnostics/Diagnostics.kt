package me.haroldmartin.einkapp.diagnostics

import androidx.compose.runtime.Composable
import me.haroldmartin.riso.RisoPaging

@Composable
internal fun Diagnostics(
    @Suppress("UNUSED_PARAMETER") paging: RisoPaging,
    content: @Composable (@Composable () -> Unit) -> Unit,
) {
    content {}
}
