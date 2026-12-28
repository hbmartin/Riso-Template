package me.haroldmartin.einkapp.settings

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.first

internal enum class ThemeChoice { System, Paper, Ink }

internal data class Settings(
    val theme: ThemeChoice = ThemeChoice.System,
    val isHardwarePagingEnabled: Boolean = true,
)

internal interface SettingsStore {
    suspend fun read(): Settings
    suspend fun save(settings: Settings)
}

private val Context.preferences by preferencesDataStore("settings")
private val themeKey = stringPreferencesKey("theme")
private val pagingKey = booleanPreferencesKey("hardware_paging")

internal class DeviceSettings(private val context: Context) : SettingsStore {
    override suspend fun read(): Settings {
        val values = context.preferences.data.first()
        return Settings(
            theme = ThemeChoice.entries.find { it.name == values[themeKey] } ?: ThemeChoice.System,
            isHardwarePagingEnabled = values[pagingKey] ?: true,
        )
    }

    override suspend fun save(settings: Settings) {
        context.preferences.edit { values ->
            values[themeKey] = settings.theme.name
            values[pagingKey] = settings.isHardwarePagingEnabled
        }
    }
}
