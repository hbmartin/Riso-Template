package me.haroldmartin.einkapp

import androidx.compose.runtime.getValue
import androidx.compose.runtime.collectAsState
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performKeyInput
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.pressKey
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.test.ext.junit.runners.AndroidJUnit4
import java.io.IOException
import me.haroldmartin.einkapp.settings.Settings
import me.haroldmartin.einkapp.settings.SettingsModel
import me.haroldmartin.einkapp.settings.SettingsStore
import me.haroldmartin.einkapp.settings.ThemeChoice
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AppTest {
    @get:Rule val ui = createComposeRule()

    private class Memory : SettingsStore {
        var saved = Settings()
        var fail = false
        override suspend fun read(): Settings = if (fail) throw IOException() else saved
        override suspend fun save(settings: Settings) {
            if (fail) throw IOException()
            saved = settings
        }
    }

    private val store = Memory()

    private fun openSettings() {
        ui.setContent {
            val model = androidx.compose.runtime.remember { SettingsModel(store) }
            val state by model.state.collectAsState()
            App(state, model::update, model::retry)
        }
        ui.onNodeWithText("Settings").performClick()
    }

    @Test
    fun defaultsAndCommittedPreferences() {
        openSettings()
        ui.onNodeWithText("System").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsOn().performClick().assertIsOff()
        ui.onNodeWithText("Ink").performClick().assertIsSelected()
        ui.onNodeWithText("Back").performClick()
        ui.onNodeWithText("Settings").assertHasClickAction()
        assertEquals(Settings(ThemeChoice.Ink, false), store.saved)
    }

    @Test
    fun failedReadDoesNotOverwritePreferences() {
        store.saved = Settings(ThemeChoice.Paper, false)
        store.fail = true
        openSettings()
        ui.onNodeWithText("Could not load settings. Using defaults.").assertExists()
        store.fail = false
        ui.onNodeWithText("Retry").performClick()
        ui.onNodeWithText("Paper").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsOff()
    }

    @Test
    fun failedWriteRetainsSelectionAndCanRetry() {
        openSettings()
        store.fail = true
        ui.onNodeWithText("Ink").performClick()
        ui.onNodeWithText("System").assertIsSelected()
        assertEquals(Settings(), store.saved)
        store.fail = false
        ui.onNodeWithText("Retry").performClick()
        ui.onNodeWithText("Ink").assertIsSelected()
        assertEquals(ThemeChoice.Ink, store.saved.theme)
    }

    private fun focusLongItem() {
        ui.onNodeWithText("Diagnostics").performScrollTo().performClick()
        ui.onNodeWithText("Long item").performScrollTo().performClick()
        ui.onNodeWithTag("test-pane").performScrollTo().performSemanticsAction(SemanticsActions.RequestFocus)
        ui.onNodeWithText("Focus · Read-only pane", substring = true).assertExists()
    }

    @Test
    fun focusedPanePagesInBothDirections() {
        openSettings()
        focusLongItem()
        ui.onNodeWithTag("test-pane").performKeyInput { pressKey(Key.VolumeDown) }
        ui.onNodeWithText("Last page movement · Forward", substring = true).assertExists()
        ui.onNodeWithTag("test-pane").performKeyInput { pressKey(Key.VolumeUp) }
        ui.onNodeWithText("Last page movement · Backward", substring = true).assertExists()
    }

    @Test
    fun disabledHardwarePagingLeavesTheViewportStill() {
        openSettings()
        ui.onNodeWithText("Hardware paging").performScrollTo().performClick().assertIsOff()
        focusLongItem()
        ui.onNodeWithTag("test-pane").performKeyInput { pressKey(Key.VolumeDown) }
        ui.onNodeWithText("Last page movement · None", substring = true).assertExists()
    }

    @Test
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
