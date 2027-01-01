package me.haroldmartin.einkapp

import android.content.Intent
import android.graphics.Bitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isOff
import androidx.compose.ui.test.isSelected
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextReplacement
import androidx.lifecycle.ViewModelProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import me.haroldmartin.einkapp.foundation.EditorModel
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The device runner invokes each method in its own instrumentation process. */
@RunWith(AndroidJUnit4::class)
class RestartTest {
    private val nameField = hasSetTextAction() and hasTestTag("name")

    @get:Rule val ui = createAndroidComposeRule<MainActivity>()

    private fun awaitText(text: String) {
        ui.waitUntil(10_000) { ui.onAllNodes(hasText(text)).fetchSemanticsNodes().isNotEmpty() }
    }

    private fun add(name: String) {
        awaitText("Add item")
        ui.onNodeWithText("Add item").performClick()
        ui.onNode(nameField).performScrollTo().performTextReplacement(name)
        ui.onNodeWithText("Save").performScrollTo().performClick()
        awaitText(name)
        ui.waitUntil(10_000) { ui.onAllNodes(hasSetTextAction()).fetchSemanticsNodes().isEmpty() }
    }

    private fun editAcrossRecreation() {
        add("Pencil")
        add("Ruler")
        ui.activityRule.scenario.recreate()
        awaitText("Pencil")
        ui.onNodeWithText("Pencil").performClick()
        ui.onNode(nameField).performScrollTo().performTextReplacement("Charcoal")
        ui.activityRule.scenario.recreate()
        awaitText("Charcoal")
        ui.runOnIdle {
            val activity = ui.activity
            // New records get random IDs, so ask the editor for the second one's.
            val records = ViewModelProvider(activity)[EditorModel::class.java].state.value.records
            val second = checkNotNull(records.getOrNull(1)).id
            activity.startActivity(Intent(activity, MainActivity::class.java).putExtra("open_item", second))
        }
        awaitText("Discard")
        ui.activityRule.scenario.recreate()
        awaitText("Discard")
        ui.onNodeWithText("Cancel").performScrollTo().performClick()
        ui.onNodeWithText("Charcoal").assertExists()
        ui.onNodeWithText("Save").performScrollTo().performClick()
        ui.waitUntil(10_000) { ui.onAllNodes(hasSetTextAction()).fetchSemanticsNodes().isEmpty() }
        awaitText("Charcoal")
    }

    private fun openSettings() {
        check(InstrumentationRegistry.getInstrumentation().targetContext.packageName.endsWith(".sandbox"))
        awaitText("Settings")
        ui.onNodeWithText("Settings").performClick()
    }

    @Test
    fun seedPreferences() {
        check(InstrumentationRegistry.getInstrumentation().targetContext.packageName.endsWith(".sandbox"))
        editAcrossRecreation()
        openSettings()
        ui.onNodeWithText("System").assertIsSelected()
        ui.onNodeWithText("Ink").performScrollTo().performClick()
        ui.waitUntil(10_000) { ui.onAllNodes(hasText("Ink") and isSelected()).fetchSemanticsNodes().isNotEmpty() }
        ui.onNodeWithText("Hardware paging").performScrollTo().assertIsOn().performClick()
        ui.waitUntil(10_000) {
            ui.onAllNodes(hasText("Hardware paging") and isOff()).fetchSemanticsNodes().isNotEmpty()
        }
        ui.activityRule.scenario.recreate()
        ui.waitUntil(10_000) { ui.onAllNodes(hasText("Ink")).fetchSemanticsNodes().isNotEmpty() }
        ui.onNodeWithText("Ink").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsOff()
    }

    @Test
    fun verifyAfterRestart() {
        awaitText("Charcoal")
        awaitText("Ruler")
        openSettings()
        ui.onNodeWithText("Ink").assertIsSelected()
        ui.onNodeWithText("Hardware paging").assertIsOff()
        val image = ui.onRoot().captureToImage().asAndroidBitmap()
        ui.activity.openFileOutput("settings.png", 0).use { output ->
            check(image.compress(Bitmap.CompressFormat.PNG, 100, output))
        }
        ui.runOnIdle { ui.activity.onBackPressedDispatcher.onBackPressed() }
        ui.onNodeWithText("Settings").assertHasClickAction()
    }
}
