package me.haroldmartin.einkapp.diagnostics

import android.content.Intent
import androidx.compose.runtime.Composable
import me.haroldmartin.riso.RisoPaging

@Composable
internal fun Diagnostics(
    @Suppress("UNUSED_PARAMETER") paging: RisoPaging,
    content: @Composable (@Composable () -> Unit) -> Unit,
) {
    content {}
}

// Release apps opt in with their own validated request format.
@Suppress("FunctionOnlyReturningConstant")
internal fun requestedItem(@Suppress("UNUSED_PARAMETER") intent: Intent): Long? = null
