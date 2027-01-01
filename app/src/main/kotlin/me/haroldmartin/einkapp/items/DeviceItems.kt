package me.haroldmartin.einkapp.items

import android.content.Context
import androidx.datastore.core.CorruptionException
import androidx.datastore.core.Serializer
import androidx.datastore.dataStore
import me.haroldmartin.einkapp.foundation.RecordStore
import java.io.InputStream
import java.io.OutputStream
import kotlinx.coroutines.flow.first
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json

@Serializable
internal data class ItemFile(val version: Int, val items: List<Item>)

internal object ItemSerializer : Serializer<ItemFile> {
    override val defaultValue = ItemFile(1, emptyList())

    override suspend fun readFrom(input: InputStream): ItemFile {
        val file = try {
            Json.decodeFromString<ItemFile>(input.readBytes().decodeToString(throwOnInvalidSequence = true))
        } catch (error: SerializationException) {
            throw CorruptionException("Invalid item data", error)
        }
        val ids = file.items.map { it.id }.toSet()
        val hasInvalidItem = file.items.any { it.id <= 0L || it.id == Long.MAX_VALUE || !it.isValid }
        if (file.version != defaultValue.version || ids.size != file.items.size || hasInvalidItem) {
            throw CorruptionException("Unsupported item data")
        }
        return file
    }

    override suspend fun writeTo(t: ItemFile, output: OutputStream) {
        output.write(Json.encodeToString(t).encodeToByteArray())
    }
}

// Do not install a replacement handler. An unreadable file is never an empty collection.
private val Context.collection by dataStore(fileName = "items.json", serializer = ItemSerializer)

internal class DeviceItems(private val context: Context) : RecordStore<Item> {
    override suspend fun read() = context.collection.data.first().items

    override suspend fun save(value: Item): List<Item> = context.collection.updateData { file ->
        val updated = if (file.items.any { it.id == value.id }) {
            file.items.map { if (it.id == value.id) value else it }
        } else {
            file.items + value
        }
        file.copy(items = updated)
    }.items
}
