package me.haroldmartin.einkapp.testing

import androidx.lifecycle.SavedStateHandle
import me.haroldmartin.einkapp.foundation.Record
import me.haroldmartin.einkapp.foundation.RecordStore
import me.haroldmartin.einkapp.items.Item
import me.haroldmartin.einkapp.items.itemModel
import me.haroldmartin.einkapp.settings.SettingsState
import me.haroldmartin.einkapp.settings.Status
import java.io.IOException
import kotlinx.coroutines.CompletableDeferred

internal val readySettings = SettingsState(status = Status.Ready)

internal class MemoryRecords<T : Record>(initial: List<T> = emptyList()) : RecordStore<T> {
    var attempts = 0
        private set
    var records = initial
        private set
    var readGate: CompletableDeferred<Unit>? = null
    var writeGate: CompletableDeferred<Unit>? = null
    var isReadFailing = false
    var isWriteFailing = false

    override suspend fun read(): List<T> {
        readGate?.await()
        if (isReadFailing) throw IOException()
        return records
    }

    override suspend fun save(value: T): List<T> {
        attempts++
        writeGate?.await()
        if (isWriteFailing) throw IOException()
        records = records.filterNot { it.id == value.id } + value
        return records
    }
}

internal fun testEditor(
    store: MemoryRecords<Item> = MemoryRecords(),
    handle: SavedStateHandle = SavedStateHandle(),
) = itemModel(store, handle)
