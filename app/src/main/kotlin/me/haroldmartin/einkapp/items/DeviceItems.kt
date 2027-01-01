package me.haroldmartin.einkapp.items

import android.content.Context
import androidx.datastore.core.CorruptionException
import androidx.datastore.core.Serializer
import androidx.datastore.dataStore
import me.haroldmartin.einkapp.foundation.NEW_RECORD
import me.haroldmartin.einkapp.foundation.RecordStore
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import kotlinx.coroutines.flow.first
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json

private const val VERSION = 1

@Serializable
internal data class ItemFile(val version: Int, val items: List<Item>) {
    /** The only files the reader accepts. A write that would store anything else fails instead. */
    val isSupported: Boolean
        get() = version == VERSION && items.map { it.id }.toSet().size == items.size &&
            items.all { it.id > NEW_RECORD && it.id < Long.MAX_VALUE && it.isValid }
}

/** A new item gets the next ID here, inside the write. An existing one keeps its place. */
@Throws(IOException::class)
internal fun ItemFile.saving(value: Item): ItemFile {
    val updated = when {
        value.id == NEW_RECORD -> items + value.copy(id = (items.maxOfOrNull { it.id } ?: NEW_RECORD) + 1L)
        items.any { it.id == value.id } -> items.map { if (it.id == value.id) value else it }
        else -> items + value
    }
    val file = copy(items = updated)
    if (!file.isSupported) throw IOException("Unsupported item data")
    return file
}

internal object ItemSerializer : Serializer<ItemFile> {
    override val defaultValue = ItemFile(VERSION, emptyList())

    override suspend fun readFrom(input: InputStream): ItemFile {
        val file = try {
            Json.decodeFromString<ItemFile>(input.readBytes().decodeToString(throwOnInvalidSequence = true))
        } catch (error: SerializationException) {
            throw CorruptionException("Invalid item data", error)
        }
        if (!file.isSupported) throw CorruptionException("Unsupported item data")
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

    override suspend fun save(value: Item): List<Item> = context.collection.updateData { it.saving(value) }.items
}
