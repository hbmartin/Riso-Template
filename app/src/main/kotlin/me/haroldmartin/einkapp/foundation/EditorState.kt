package me.haroldmartin.einkapp.foundation

import kotlinx.serialization.Serializable

/** The ID of a record that storage has not saved yet. Saved records have positive IDs. */
internal const val NEW_RECORD = 0L

/** The app only needs identity and validation. The feature owns all fields. */
internal interface Record {
    val id: Long
    val isValid: Boolean
}

internal interface RecordStore<T : Record> {
    suspend fun read(): List<T>

    /** Gives a [NEW_RECORD] the next ID inside the write, so two editors never pick the same one. */
    suspend fun save(value: T): List<T>
}

@Serializable
internal sealed interface Destination {
    @Serializable data object Home : Destination

    @Serializable data object Settings : Destination

    @Serializable data object Add : Destination

    @Serializable data class Open(val id: Long) : Destination
}

@Serializable
internal data class Session<T>(
    val draft: T? = null,
    val isSettingsOpen: Boolean = false,
    val pending: Destination? = null,
    val incomingId: Long? = null,
    val isSaveFailed: Boolean = false,
)

internal enum class Load { Loading, Failed, Ready }

internal data class EditorState<T : Record>(
    val records: List<T> = emptyList(),
    val session: Session<T> = Session(),
    val load: Load = Load.Loading,
    val isSaving: Boolean = false,
) {
    val isPromptOpen: Boolean
        get() = session.pending != null && !isSaving && !session.isSaveFailed && load == Load.Ready
}

internal interface EditorActions<T> {
    fun navigate(target: Destination)
    fun edit(value: T)
    fun save()
    fun discard()
    fun cancel()
    fun retryLoad()
}
