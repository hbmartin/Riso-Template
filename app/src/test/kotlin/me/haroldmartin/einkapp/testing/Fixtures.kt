package me.haroldmartin.einkapp.testing

import androidx.lifecycle.SavedStateHandle
import me.haroldmartin.einkapp.foundation.RecordStore
import me.haroldmartin.einkapp.items.Item
import me.haroldmartin.einkapp.items.ItemSerializer
import me.haroldmartin.einkapp.items.itemModel
import me.haroldmartin.einkapp.items.saving
import me.haroldmartin.einkapp.settings.SettingsState
import me.haroldmartin.einkapp.settings.Status
import java.io.IOException
import kotlinx.coroutines.CompletableDeferred

internal val readySettings = SettingsState(status = Status.Ready)

/** Keeps items in memory and updates them with the device store's own rules. */
internal class MemoryRecords(initial: List<Item> = emptyList()) : RecordStore<Item> {
    var attempts = 0
        private set
    var records = initial
        private set
    var readGate: CompletableDeferred<Unit>? = null
    var writeGate: CompletableDeferred<Unit>? = null
    var isReadFailing = false
    var isWriteFailing = false

    override suspend fun read(): List<Item> {
        readGate?.await()
        if (isReadFailing) throw IOException()
        return records
    }

    override suspend fun save(value: Item): List<Item> {
        attempts++
        writeGate?.await()
        if (isWriteFailing) throw IOException()
        records = ItemSerializer.defaultValue.copy(items = records).saving(value).items
        return records
    }
}

internal fun testEditor(
    store: MemoryRecords = MemoryRecords(),
    handle: SavedStateHandle = SavedStateHandle(),
) = itemModel(store, handle)
