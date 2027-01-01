package me.haroldmartin.einkapp

import android.view.KeyEvent
import android.view.View
import androidx.activity.ComponentActivity
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.click
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isDialog
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.performTouchInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import me.haroldmartin.einkapp.items.Item
import me.haroldmartin.einkapp.testing.MemoryRecords
import me.haroldmartin.einkapp.testing.readySettings
import me.haroldmartin.einkapp.testing.testEditor
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import org.robolectric.util.ReflectionHelpers
import org.robolectric.util.ReflectionHelpers.ClassParameter

@RunWith(AndroidJUnit4::class)
class ItemsTest {
    private val nameField = hasSetTextAction() and hasTestTag("name")

    @get:Rule val ui = createAndroidComposeRule<ComponentActivity>()

    private fun show(store: MemoryRecords<Item>) {
        val model = ui.runOnIdle { testEditor(store) }
        ui.setContent {
            val state by model.state.collectAsState()
            App(state = readySettings, onUpdate = {}, onRetry = {}, editor = state, actions = model)
        }
    }

    @Test(timeout = 30_000)
    fun createCancelAndSave() {
        val store = MemoryRecords<Item>()
        show(store)
        ui.onNodeWithText("Add item").performClick()
        ui.onNodeWithText("Save").assertIsNotEnabled()
        ui.onNode(nameField).performScrollTo().performTextReplacement("Pencil")
        ui.runOnIdle { ui.activity.onBackPressedDispatcher.onBackPressed() }
        ui.onNodeWithText("Cancel").performScrollTo().performClick()
        ui.onNodeWithText("Pencil").assertExists()
        ui.onNodeWithText("Save").performScrollTo().performClick()
        ui.onNodeWithText("Pencil").assertIsDisplayed()
        assertEquals("Pencil", store.records.singleOrNull()?.name)
        ui.onNodeWithText("Settings").performClick()
        ui.onNodeWithText("Hardware paging").performScrollTo().assertIsDisplayed()
        ui.runOnIdle { ui.activity.onBackPressedDispatcher.onBackPressed() }
        ui.onNodeWithText("Pencil").assertExists()
    }

    @Config(qualifiers = "ar-rEG-ldrtl-w660dp-h1100dp-port", fontScale = 1.6f)
    @Test(timeout = 30_000)
    fun retryOpensRequestedRecord() {
        val store = MemoryRecords(listOf(Item(1, "Pencil"), Item(2, "Ruler")))
        show(store)
        ui.onNodeWithText("Pencil").performClick()
        ui.onNode(nameField).performScrollTo().performTextReplacement("Charcoal")
        ui.onNodeWithText("Ruler").performClick()
        store.isWriteFailing = true
        ui.onNode(hasText("Save") and hasAnyAncestor(isDialog())).performScrollTo().performClick()
        ui.onNode(hasText("Charcoal") and hasSetTextAction()).assertExists()
        store.isWriteFailing = false
        ui.onNodeWithText("Retry").performScrollTo().performClick()
        ui.onNode(hasText("Ruler") and hasSetTextAction()).assertExists()
        ui.onNodeWithText("Charcoal").assertExists()
        assertEquals(2, store.attempts)
    }

    private fun press(code: Int, isConsumed: Boolean = true) {
        // Robolectric's Compose input bypasses ViewRootImpl's unhandled key pass.
        ui.waitForIdle()
        val root = ui.activity.window.decorView
        listOf(KeyEvent.ACTION_DOWN, KeyEvent.ACTION_UP).forEach { action ->
            val event = KeyEvent(action, code)
            val target = ReflectionHelpers.callInstanceMethod<View?>(
                root,
                "dispatchUnhandledKeyEvent",
                ClassParameter.from(KeyEvent::class.java, event),
            )
            assertEquals("Key $code action $action", isConsumed, target != null)
        }
        ui.waitForIdle()
    }

    @Config(qualifiers = "w960dp-h600dp-land")
    @Test(timeout = 30_000)
    fun touchSelectsOnePane() {
        val entries = List(40) { Item(it.toLong() + 1, "Row $it", "Lines\n".repeat(18)) }
        show(MemoryRecords(entries))
        ui.onNodeWithText("Row 1").performTouchInput { click() }
        ui.onNodeWithText("Edit item").assertIsDisplayed()
        ui.onNodeWithText("Settings").performTouchInput {
            down(center)
            cancel()
        }
        press(KeyEvent.KEYCODE_VOLUME_UP, isConsumed = false)
        press(KeyEvent.KEYCODE_PAGE_DOWN)
        ui.onNodeWithText("Row 0").assertIsNotDisplayed()
        ui.onNodeWithText("Edit item").assertIsDisplayed()
        ui.onNode(nameField).performScrollTo().performTextReplacement("Edited")
        press(KeyEvent.KEYCODE_VOLUME_DOWN, isConsumed = false)
        ui.onNodeWithText("Settings").performClick()
        ui.onNodeWithText("Discard").assertExists()
        press(KeyEvent.KEYCODE_PAGE_DOWN, isConsumed = false)
        ui.onNodeWithText("Cancel").performScrollTo().performClick()
        ui.onNodeWithText("Settings").performTouchInput {
            down(center)
            cancel()
        }
        ui.onNodeWithText("Edit item").performTouchInput { click() }
        press(KeyEvent.KEYCODE_VOLUME_DOWN)
        ui.onNodeWithText("Edit item").assertIsNotDisplayed()
        ui.onNodeWithText("Save").performScrollTo().assertIsDisplayed()
        ui.onNodeWithText("Row 0").assertIsNotDisplayed()
    }
}
