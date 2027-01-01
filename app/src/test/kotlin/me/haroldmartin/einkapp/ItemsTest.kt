package me.haroldmartin.einkapp

import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import androidx.activity.ComponentActivity
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.test.assertCountEquals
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
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performKeyInput
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.pressKey
import androidx.compose.ui.test.withKeyDown
import androidx.core.graphics.Insets
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.test.ext.junit.runners.AndroidJUnit4
import me.haroldmartin.einkapp.items.Item
import me.haroldmartin.einkapp.items.NAME_LIMIT
import me.haroldmartin.einkapp.testing.MemoryRecords
import me.haroldmartin.einkapp.testing.readySettings
import me.haroldmartin.einkapp.testing.testEditor
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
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

    private fun show(store: MemoryRecords) {
        val model = ui.runOnIdle { testEditor(store) }
        ui.setContent {
            val state by model.state.collectAsState()
            App(state = readySettings, onUpdate = {}, onRetry = {}, editor = state, actions = model)
        }
    }

    @Test(timeout = 30_000)
    fun createCancelAndSave() {
        val store = MemoryRecords()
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

    @Test(timeout = 30_000)
    fun longTextStopsAtTheLimit() {
        show(MemoryRecords())
        ui.onNodeWithText("Add item").performClick()
        val note = hasText("Character limit reached: $NAME_LIMIT.", substring = true)
        ui.onNode(nameField).performScrollTo().performTextReplacement("n".repeat(NAME_LIMIT + 1))
        ui.onNode(nameField and hasText("n", substring = true)).assertDoesNotExist()
        ui.onAllNodes(note).assertCountEquals(0)
        ui.onNode(nameField).performTextReplacement("n".repeat(NAME_LIMIT))
        ui.onNode(nameField and hasText("n".repeat(NAME_LIMIT))).assertExists()
        ui.onAllNodes(note).onFirst().assertExists()
    }

    @Test(timeout = 30_000)
    fun keyboardLeavesTheEditorVisible() {
        show(MemoryRecords())
        ui.onNodeWithText("Add item").performClick()
        val content = ui.activity.findViewById<ViewGroup>(android.R.id.content).getChildAt(0)
        val keyboard = content.height * 3 / 5
        ui.runOnIdle {
            val insets = WindowInsetsCompat.Builder()
                .setInsets(WindowInsetsCompat.Type.ime(), Insets.of(0, 0, 0, keyboard))
                .setVisible(WindowInsetsCompat.Type.ime(), true)
                .build()
            ViewCompat.dispatchApplyWindowInsets(content, insets)
        }
        ui.waitForIdle()
        val save = ui.onNodeWithText("Save").performScrollTo().fetchSemanticsNode().boundsInRoot
        assertTrue(
            "Save ends at ${save.bottom} under a keyboard from ${content.height - keyboard}",
            save.bottom <= content.height - keyboard,
        )
        ui.onNode(nameField).performScrollTo().assertIsDisplayed()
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
    fun nextNewRecordStartsClean() {
        val store = MemoryRecords()
        show(store)
        ui.onNodeWithText("Add item").performClick()
        ui.onNode(nameField).performScrollTo().performTextReplacement("Eraser")
        ui.onNodeWithText("Add item").performClick()
        ui.onNode(hasText("Save") and hasAnyAncestor(isDialog())).performScrollTo().performClick()
        assertEquals(1, store.records.size)
        ui.onNode(nameField and hasText("Eraser")).assertDoesNotExist()
        // Both drafts had the ID of a new record. Undo must not bring back the text of the first.
        ui.onNode(nameField).performClick().performKeyInput { withKeyDown(Key.CtrlLeft) { pressKey(Key.Z) } }
        ui.onNode(nameField and hasText("Eraser")).assertDoesNotExist()
    }

    @Config(qualifiers = "w400dp-h700dp-port")
    @Test(timeout = 30_000)
    fun compactEditorTurnsPages() {
        val entries = List(40) { Item(it.toLong() + 1, "Row $it", "Lines\n".repeat(60)) }
        show(MemoryRecords(entries))
        ui.onNodeWithText("Row 1").performTouchInput { click() }
        ui.onNodeWithText("Edit item").assertIsDisplayed()
        // The list left the screen with its page keys. They turn the editor's pages now.
        ui.onNodeWithText("Row 0").assertDoesNotExist()
        press(KeyEvent.KEYCODE_PAGE_DOWN)
        ui.onNodeWithText("Edit item").assertIsNotDisplayed()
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
