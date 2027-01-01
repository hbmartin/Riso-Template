package me.haroldmartin.einkapp.diagnostics

import android.content.Intent
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import me.haroldmartin.einkapp.SinglePage
import me.haroldmartin.einkapp.settings.SettingsScreen
import me.haroldmartin.einkapp.settings.SettingsState
import me.haroldmartin.einkapp.settings.Status
import me.haroldmartin.einkapp.settings.edited
import me.haroldmartin.riso.RisoButton
import me.haroldmartin.riso.RisoPaging
import me.haroldmartin.riso.RisoRadioGroup
import me.haroldmartin.riso.RisoTheme
import me.haroldmartin.riso.risoVerticalScroll

private enum class Fixture { Empty, Long, RTL, ReadFailure, WriteFailure }

@Composable
internal fun Diagnostics(paging: RisoPaging, content: @Composable (@Composable () -> Unit) -> Unit) {
    var isOpen by rememberSaveable { mutableStateOf(false) }
    if (isOpen) {
        BackHandler { isOpen = false }
        BoxWithConstraints(Modifier.fillMaxSize()) {
            val dimensions = "${maxWidth.value.toInt()} × ${maxHeight.value.toInt()} dp"
            SinglePage(paging) { Inspector(dimensions, paging) { isOpen = false } }
        }
    } else {
        content { RisoButton(onClick = { isOpen = true }) { Text("Diagnostics") } }
    }
}

@Composable
private fun Inspector(dimensions: String, paging: RisoPaging, close: () -> Unit) {
    var fixture by rememberSaveable { mutableStateOf(Fixture.Empty) }
    var reset by remember { mutableIntStateOf(0) }
    Column(verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium)) {
        val palette = if (RisoTheme.colors.background == Color.White) "Paper" else "Ink"
        RisoButton(onClick = close) { Text("Back to settings") }
        Text("Diagnostics", style = RisoTheme.typography.title)
        val input = LocalInputModeManager.current.inputMode
        val scale = LocalDensity.current.fontScale
        Text("$dimensions · Single pane · $palette\nFont scale $scale · $input")
        RisoButton(onClick = {
            fixture = Fixture.Empty
            reset++
        }) { Text("Reset") }
        RisoRadioGroup(options = Fixture.entries, selected = fixture, onSelectionChange = { fixture = it }) { item ->
            val label = when (item) {
                Fixture.Empty -> "Empty"
                Fixture.Long -> "Long item"
                Fixture.RTL -> "Right to left"
                Fixture.ReadFailure -> "Load failure"
                Fixture.WriteFailure -> "Write failure"
            }
            Text(label)
        }
        key(fixture, reset) {
            when (fixture) {
                Fixture.ReadFailure, Fixture.WriteFailure -> FailureExample(fixture) { fixture = Fixture.Empty }
                Fixture.Empty, Fixture.Long, Fixture.RTL -> PagingExample(fixture, paging)
            }
        }
    }
}

// This preview never talks to the application's DataStore.
@Composable
private fun FailureExample(fixture: Fixture, close: () -> Unit) {
    val error = if (fixture == Fixture.ReadFailure) Status.ReadError else Status.WriteError
    var preview by remember { mutableStateOf(SettingsState(status = error)) }
    // Retry switches this isolated preview to the ready state.
    SettingsScreen(
        state = preview,
        onUpdate = { edit -> preview = SettingsState(preview.settings.edited(edit), Status.Ready) },
        onRetry = { preview = preview.copy(status = Status.Ready) },
        onBack = close,
    )
}

@Composable
private fun PagingExample(fixture: Fixture, paging: RisoPaging) {
    val scroll = rememberScrollState()
    var isFocused by remember { mutableStateOf(false) }
    Column {
        Movement(scroll, isFocused)
        FixtureText(fixture, scroll, paging) { isFocused = it }
    }
}

@Composable
private fun Movement(scroll: ScrollState, isFocused: Boolean) {
    var start by remember { mutableIntStateOf(0) }
    var last by remember { mutableStateOf("None") }
    LaunchedEffect(scroll) {
        snapshotFlow { if (scroll.isScrollInProgress) null else scroll.value }.collect { offset ->
            if (offset != null && offset != start) {
                last = if (offset > start) "Forward" else "Backward"
                start = offset
            }
        }
    }
    val target = if (isFocused) "Read-only pane" else "Outside test pane"
    Text("Focus · $target\nViewport · $start–${start + scroll.viewportSize} px\nLast page movement · $last")
}

private const val LINES = 36

@Composable
private fun FixtureText(fixture: Fixture, scroll: ScrollState, paging: RisoPaging, onFocus: (Boolean) -> Unit) {
    val isRtl = fixture == Fixture.RTL
    CompositionLocalProvider(LocalLayoutDirection provides if (isRtl) LayoutDirection.Rtl else LayoutDirection.Ltr) {
        Column(
            modifier = Modifier.fillMaxWidth().height(192.dp)
                .testTag("test-pane")
                .risoVerticalScroll(scroll, paging = paging)
                .onFocusChanged { onFocus(it.hasFocus) }
                .focusable(),
            verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.small),
        ) {
            if (fixture == Fixture.Empty) {
                Text("No items")
            } else {
                val line = if (isRtl) "نص تجريبي للقراءة" else "Long item for testing page boundaries"
                Text((1..LINES).joinToString("\n") { "$it · $line" })
            }
        }
    }
}

internal fun requestedItem(intent: Intent): Long? =
    intent.getLongExtra("open_item", 0L).takeIf { it > 0L }
