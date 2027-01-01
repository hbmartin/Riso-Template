package me.haroldmartin.einkapp

import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.input.InputMode
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.platform.LocalInputModeManager
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsFocused
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performKeyInput
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.pressKey
import androidx.test.ext.junit.runners.AndroidJUnit4
import me.haroldmartin.einkapp.settings.Settings
import me.haroldmartin.einkapp.settings.SettingsModel
import me.haroldmartin.einkapp.settings.ThemeChoice
import me.haroldmartin.einkapp.testing.MemorySettings
import me.haroldmartin.einkapp.testing.testEditor
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import kotlinx.coroutines.CompletableDeferred

@RunWith(AndroidJUnit4::class)
class AppTest {
    @get:Rule val ui = createComposeRule()

    private val store = MemorySettings()

    private fun openSettings(keyboard: Boolean = false) {
        ui.setContent {
            val input = LocalInputModeManager.current
            SideEffect(keyboard) {
                if (keyboard) input.requestInputMode(InputMode.Keyboard)
            }
            val model = remember { SettingsModel(store) }
            val state by model.state.collectAsState()
            val feature = remember { testEditor() }
            val editor by feature.state.collectAsState()
            App(
                state = state,
                onUpdate = model::update,
                onRetry = model::retry,
                editor = editor,
                actions = feature,
            )
        }
        ui.onNodeWithText("Settings").performClick()
    }

    @Test(timeout = 30_000)
    fun defaultsAndCommittedPreferences() {
        openSettings()
        ui.onNodeWithText("System").assertIsSelected()
        val paging = ui.onNodeWithText("Hardware paging").performScrollTo()
        paging.assertIsOn().performClick().assertIsOff()
        ui.onNodeWithText("Ink").performScrollTo().performClick().assertIsSelected()
        ui.onNodeWithText("Back").performScrollTo().performClick()
        ui.onNodeWithText("Settings").assertHasClickAction()
        assertEquals(Settings(ThemeChoice.Ink, false), store.saved)
    }

    @Test(timeout = 30_000)
    fun keyboardFocusSurvivesSlowWrite() {
        val gate = CompletableDeferred<Unit>()
        store.writeGate = gate
        openSettings(keyboard = true)
        val ink = ui.onNodeWithText("Ink").performScrollTo()
        ink.performSemanticsAction(SemanticsActions.RequestFocus)
        ink.assertIsFocused().performKeyInput { pressKey(Key.Enter) }
        ink.assertIsFocused().assertIsEnabled()
        ui.onNodeWithText("Hardware paging").assertIsEnabled()
        ui.onNodeWithText("System").assertIsSelected()
        gate.complete(Unit)
        ink.assertIsSelected().assertIsFocused()
    }

    @Test(timeout = 30_000)
    fun pagingDuringThemeSavePersistsBothEditsInOrder() {
        val gate = CompletableDeferred<Unit>()
        store.writeGate = gate
        openSettings()
        ui.onNodeWithText("Ink").performScrollTo().performClick()
        ui.onNodeWithText("Hardware paging").performScrollTo().performClick()
        ui.waitForIdle()
        assertEquals(listOf(Settings(ThemeChoice.Ink, true)), store.writes)
        gate.complete(Unit)
        ui.onNodeWithText("Ink").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsOff()
        assertEquals(Settings(ThemeChoice.Ink, false), store.saved)
        assertEquals(2, store.writes.size)
    }

    @Test(timeout = 30_000)
    fun repeatedOffRequestsDuringSlowSaveStayOff() {
        val gate = CompletableDeferred<Unit>()
        store.writeGate = gate
        openSettings()
        val paging = ui.onNodeWithText("Hardware paging")
        paging.performScrollTo().assertIsOn().performClick()
        paging.assertIsOn().performClick()
        gate.complete(Unit)
        paging.assertIsOff()
        assertEquals(listOf(Settings(isHardwarePagingEnabled = false)), store.writes)
        paging.performScrollTo().performClick().assertIsOn()
    }

    @Test(timeout = 30_000)
    fun repeatedOffRequestDuringWriteRetryStaysOff() {
        store.failWrite = 1
        openSettings()
        val paging = ui.onNodeWithText("Hardware paging")
        paging.performScrollTo().performClick()
        val gate = CompletableDeferred<Unit>()
        store.writeGate = gate
        ui.onNodeWithText("Retry").performScrollTo().performClick()
        paging.performScrollTo().assertIsOn().performClick()
        gate.complete(Unit)
        paging.assertIsOff()
        assertEquals(false, store.saved.isHardwarePagingEnabled)
        assertEquals(2, store.writes.size)
    }

    @Test(timeout = 30_000)
    fun writeRetryKeepsItsTargetUntilTheSaveFinishes() {
        store.failWrite = 1
        openSettings()
        ui.onNodeWithText("Ink").performScrollTo().performClick()
        val gate = CompletableDeferred<Unit>()
        store.writeGate = gate
        val retry = ui.onNodeWithText("Retry").performScrollTo()
        val bounds = retry.fetchSemanticsNode().boundsInRoot
        retry.performClick()
        assertEquals(bounds, retry.fetchSemanticsNode().boundsInRoot)
        retry.performClick()
        ui.waitForIdle()
        assertEquals(2, store.writes.size)
        gate.complete(Unit)
        retry.assertDoesNotExist()
        ui.onNodeWithText("Ink").assertIsSelected()
        assertEquals(ThemeChoice.Ink, store.saved.theme)
        assertEquals(2, store.writes.size)
    }

    @Test(timeout = 30_000)
    fun queuedEditsCoalesceAndRetryFromLastSuccessfulWrite() {
        val gate = CompletableDeferred<Unit>()
        store.writeGate = gate
        store.failWrite = 2
        openSettings()
        ui.onNodeWithText("Paper").performScrollTo().performClick()
        ui.onNodeWithText("Hardware paging").performScrollTo().performClick()
        ui.onNodeWithText("Ink").performScrollTo().performClick()
        gate.complete(Unit)
        ui.onNodeWithText("Paper").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsOn()
        assertEquals(Settings(ThemeChoice.Paper, true), store.saved)
        val desired = Settings(ThemeChoice.Ink, false)
        assertEquals(listOf(store.saved, desired), store.writes)
        ui.onNodeWithText("Retry").performScrollTo().performClick()
        ui.onNodeWithText("Ink").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsOff()
        assertEquals(desired, store.saved)
    }

    @Test(timeout = 30_000)
    fun editingAfterFailedSavePreservesOtherQueuedChanges() {
        val gate = CompletableDeferred<Unit>()
        store.writeGate = gate
        store.failWrite = 1
        openSettings()
        ui.onNodeWithText("Paper").performScrollTo().performClick()
        ui.onNodeWithText("Hardware paging").performScrollTo().performClick()
        gate.complete(Unit)
        ui.onNodeWithText("Retry").assertExists()
        ui.onNodeWithText("Ink").performScrollTo().performClick()
        ui.onNodeWithText("Ink").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsOff()
        assertEquals(Settings(ThemeChoice.Ink, false), store.saved)
    }

    @Test(timeout = 30_000)
    fun togglingAgainAfterFailureUsesTheVisibleSwitch() {
        store.failWrite = 1
        openSettings()
        val paging = ui.onNodeWithText("Hardware paging")
        paging.performScrollTo().performClick().assertIsOn()
        ui.onNodeWithText("Retry").assertExists()
        paging.performScrollTo().performClick().assertIsOff()
        assertEquals(false, store.saved.isHardwarePagingEnabled)
    }

    @Test(timeout = 30_000)
    fun slowReadRetryKeepsSettingsVisibleAndProtectsStoredValues() {
        store.isFailing = true
        store.saved = Settings(ThemeChoice.Paper, false)
        openSettings(keyboard = true)
        store.isFailing = false
        val gate = CompletableDeferred<Unit>()
        store.readGate = gate
        val retry = ui.onNodeWithText("Retry").performScrollTo()
        retry.performSemanticsAction(SemanticsActions.RequestFocus)
        retry.performKeyInput { pressKey(Key.Enter) }
        retry.assertIsFocused().performKeyInput { pressKey(Key.Enter) }
        ui.onNodeWithText("Hardware paging").assertIsNotEnabled()
        assertEquals(2, store.readCount)
        gate.complete(Unit)
        ui.onNodeWithText("Paper").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsEnabled().assertIsOff()
    }

    @Test(timeout = 30_000)
    fun failedReadDoesNotOverwritePreferences() {
        store.saved = Settings(ThemeChoice.Paper, false)
        store.isFailing = true
        openSettings()
        ui.onNodeWithText("Could not load settings. Using defaults.").assertExists()
        store.isFailing = false
        ui.onNodeWithText("Retry").performScrollTo().performClick()
        ui.onNodeWithText("Paper").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsOff()
    }

    @Test(timeout = 30_000)
    fun failedWriteRetainsSelectionAndCanRetry() {
        openSettings()
        store.isFailing = true
        ui.onNodeWithText("Ink").performScrollTo().performClick()
        ui.onNodeWithText("System").assertIsSelected()
        assertEquals(Settings(), store.saved)
        store.isFailing = false
        ui.onNodeWithText("Retry").performScrollTo().performClick()
        ui.onNodeWithText("Ink").assertIsSelected()
        assertEquals(ThemeChoice.Ink, store.saved.theme)
    }

    private fun focusLongItem() {
        ui.onNodeWithText("Diagnostics").performScrollTo().performClick()
        ui.onNodeWithText("Long item").performScrollTo().performClick()
        ui.onNodeWithTag("test-pane").performScrollTo().performSemanticsAction(SemanticsActions.RequestFocus)
        ui.onNodeWithText("Focus · Read-only pane", substring = true).assertExists()
    }

    @Test(timeout = 30_000)
    fun focusedPanePagesInBothDirections() {
        openSettings()
        focusLongItem()
        ui.onNodeWithTag("test-pane").performKeyInput { pressKey(Key.VolumeDown) }
        ui.onNodeWithText("Last page movement · Forward", substring = true).assertExists()
        ui.onNodeWithTag("test-pane").performKeyInput { pressKey(Key.VolumeUp) }
        ui.onNodeWithText("Last page movement · Backward", substring = true).assertExists()
    }

    @Test(timeout = 30_000)
    fun disabledHardwarePagingLeavesTheViewportStill() {
        openSettings()
        ui.onNodeWithText("Hardware paging").performScrollTo().performClick().assertIsOff()
        focusLongItem()
        ui.onNodeWithTag("test-pane").performKeyInput { pressKey(Key.VolumeDown) }
        ui.onNodeWithText("Last page movement · None", substring = true).assertExists()
    }

    @Test(timeout = 30_000)
    fun debugFixturesAreIsolated() {
        openSettings()
        ui.onNodeWithText("Diagnostics").performScrollTo().performClick()
        ui.onNodeWithText("Write failure").performScrollTo().performClick()
        ui.onNodeWithText("Retry").performScrollTo().performClick()
        ui.onNodeWithText("Ink").performScrollTo().performClick()
        ui.onNodeWithText("Reset").performScrollTo().performClick()
        ui.onNodeWithText("No items").assertExists()
        assertEquals(Settings(), store.saved)
    }
}
