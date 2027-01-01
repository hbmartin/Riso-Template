package me.haroldmartin.einkapp.items

import androidx.lifecycle.SavedStateHandle
import me.haroldmartin.einkapp.foundation.EditorModel
import me.haroldmartin.einkapp.foundation.Record
import me.haroldmartin.einkapp.foundation.RecordStore
import kotlinx.serialization.Serializable
import kotlinx.serialization.serializer

// Together these keep an unsaved draft far below the size Android can hold in saved state.
internal const val NAME_LIMIT = 200
internal const val DESCRIPTION_LIMIT = 10_000

@Serializable
internal data class Item(
    override val id: Long,
    val name: String = "",
    val description: String = "",
) : Record {
    override val isValid: Boolean get() = name.isNotBlank()
}

internal fun itemModel(store: RecordStore<Item>, saved: SavedStateHandle) =
    EditorModel(store, saved, serializer()) { id -> Item(id) }
