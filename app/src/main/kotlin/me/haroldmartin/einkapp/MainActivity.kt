package me.haroldmartin.einkapp

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.core.graphics.drawable.toDrawable
import androidx.core.view.WindowCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import me.haroldmartin.einkapp.settings.DeviceSettings
import me.haroldmartin.einkapp.settings.SettingsModel

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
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
            App(state = state, onUpdate = model::update, onRetry = model::retry)
        }
    }
}
