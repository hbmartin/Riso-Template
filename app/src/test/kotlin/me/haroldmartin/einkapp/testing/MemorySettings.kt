package me.haroldmartin.einkapp.testing

import me.haroldmartin.einkapp.settings.Settings
import me.haroldmartin.einkapp.settings.SettingsStore
import java.io.IOException
import kotlinx.coroutines.CompletableDeferred

internal class MemorySettings : SettingsStore {
    var saved = Settings()
    var isFailing = false
    var readGate: CompletableDeferred<Unit>? = null
    var writeGate: CompletableDeferred<Unit>? = null
    var readCount = 0
    private val attempts = mutableListOf<Settings>()
    val writes: List<Settings> get() = attempts
    var failWrite: Int? = null

    override suspend fun read(): Settings {
        readCount++
        readGate?.await()
        return if (isFailing) throw IOException() else saved
    }

    override suspend fun save(settings: Settings) {
        attempts.add(settings)
        writeGate?.await()
        if (isFailing || failWrite == writes.size) throw IOException()
        saved = settings
    }
}
