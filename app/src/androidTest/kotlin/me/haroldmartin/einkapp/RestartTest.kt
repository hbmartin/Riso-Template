package me.haroldmartin.einkapp

import android.graphics.Bitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isOff
import androidx.compose.ui.test.isSelected
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The device runner invokes each method in its own instrumentation process. */
@RunWith(AndroidJUnit4::class)
class RestartTest {
    @get:Rule val ui = createAndroidComposeRule<MainActivity>()

    private fun openSettings() {
        check(InstrumentationRegistry.getInstrumentation().targetContext.packageName.endsWith(".sandbox"))
        ui.waitUntil(10_000) { ui.onAllNodes(hasText("Settings")).fetchSemanticsNodes().isNotEmpty() }
        ui.onNodeWithText("Settings").performScrollTo().performClick()
    }

    @Test
    fun seedPreferences() {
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
