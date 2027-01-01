package me.haroldmartin.einkapp

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.core.graphics.drawable.toDrawable
import androidx.core.view.WindowCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import me.haroldmartin.einkapp.diagnostics.requestedItem
import me.haroldmartin.einkapp.foundation.Destination
import me.haroldmartin.einkapp.foundation.EditorModel
import me.haroldmartin.einkapp.settings.DeviceSettings
import me.haroldmartin.einkapp.settings.SettingsModel

class MainActivity : ComponentActivity() {
    private val feature by viewModels<EditorModel<Feature>> {
        viewModelFactory {
            initializer { createFeature(applicationContext, createSavedStateHandle()) }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        // Not kept with setIntent(). Nothing reads it later, and device tests follow the Activity by its launch intent.
        openRequestedItem(intent)
    }

    private fun openRequestedItem(intent: Intent) {
        requestedItem(intent)?.let { feature.navigate(Destination.Open(it)) }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState == null) openRequestedItem(intent)
        enableEdgeToEdge()
        setContent {
            val model = viewModel { SettingsModel(DeviceSettings(applicationContext)) }
            val state by model.state.collectAsStateWithLifecycle()
            val colors = state.settings.theme.palette()
            SideEffect {
                window.setBackgroundDrawable(colors.background.toArgb().toDrawable())
                val bars = WindowCompat.getInsetsController(window, window.decorView)
                bars.isAppearanceLightStatusBars = colors.background == Color.White
                bars.isAppearanceLightNavigationBars = colors.background == Color.White
            }
            val editor by feature.state.collectAsStateWithLifecycle()
            App(
                state = state,
                onUpdate = model::update,
                onRetry = model::retry,
                editor = editor,
                actions = feature,
            )
        }
    }
}
