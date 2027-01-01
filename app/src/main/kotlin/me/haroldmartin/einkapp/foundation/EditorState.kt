package me.haroldmartin.einkapp.foundation

import kotlinx.serialization.Serializable

/** The app only needs identity and validation. The feature owns all fields. */
internal interface Record {
    val id: Long
    val isValid: Boolean
}

internal interface RecordStore<T : Record> {
    suspend fun read(): List<T>

    /** Stores the record under its ID, in place of one that has it. Saving it again changes nothing. */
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
    val reopenDraftId: Long? = null,
    val unsavedDraftDigest: String? = null,
    val isDraftRecoveryFailed: Boolean = false,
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
