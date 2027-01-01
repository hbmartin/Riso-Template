package me.haroldmartin.einkapp.foundation

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlin.random.Random
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.Json

private const val SESSION = "editor.session"

// Leave room in the shared Binder buffer, even if every character in a 10,000-character field needs a JSON escape.
private const val MAX_SESSION_LENGTH = 64 * 1024

// New IDs stay below this, so every JSON reader keeps them exact.
private const val ID_LIMIT = 1L shl 53

// Random, so two windows never choose the same ID. The draft keeps it, so saving it twice stores it once.
private tailrec fun unusedId(records: List<Record>): Long {
    val id = Random.nextLong(1, ID_LIMIT)
    return if (records.none { it.id == id }) id else unusedId(records)
}

/** All transitions run on the main thread. Only the draft and navigation survive in saved state. */
internal class EditorModel<T : Record>(
    private val store: RecordStore<T>,
    private val saved: SavedStateHandle,
    private val codec: KSerializer<Session<T>>,
    private val create: (Long) -> T,
) : ViewModel(), EditorActions<T> {
    private val restored = saved.get<String>(SESSION)?.let { Json.decodeFromString(codec, it) }
    private val current = MutableStateFlow(EditorState(session = restored ?: Session<T>()))
    val state = current.asStateFlow()
    private val session get() = current.value.session

    init {
        load()
    }

    private fun publish(next: Session<T>, data: EditorState<T> = current.value) {
        val encoded = Json.encodeToString(codec, next)
        saved[SESSION] = if (encoded.length <= MAX_SESSION_LENGTH) {
            encoded
        } else {
            val draft = checkNotNull(next.draft)
            val original = data.records.find { it.id == draft.id }
            Json.encodeToString(
                codec,
                next.copy(
                    draft = null,
                    pending = null,
                    isSaveFailed = false,
                    reopenDraftId = draft.id,
                    isDraftRecoveryFailed = next.isDraftRecoveryFailed || draft != original,
                ),
            )
        }
        current.value = data.copy(session = next)
    }

    override fun retryLoad() {
        if (current.value.load == Load.Failed) load()
    }

    private fun load() {
        current.value = current.value.copy(load = Load.Loading)
        viewModelScope.launch {
            try {
                val records = store.read()
                val incoming = session.incomingId
                val draft = session.reopenDraftId?.let { id -> records.find { it.id == id } } ?: session.draft
                val next = session.copy(draft = draft, incomingId = null, reopenDraftId = null)
                publish(next, EditorState(records = records, load = Load.Ready))
                if (incoming != null) navigate(Destination.Open(incoming))
            } catch (_: IOException) {
                current.value = current.value.copy(load = Load.Failed)
            }
        }
    }

    override fun navigate(target: Destination) {
        val data = current.value
        if (session.isSettingsOpen && target == Destination.Home) {
            // Settings covers the leave prompt, so going back never waits for its answer.
            publish(session.copy(isSettingsOpen = false))
        } else if (!data.isPromptOpen && !data.isSaving) {
            route(target, data)
        }
    }

    private fun route(target: Destination, data: EditorState<T>) {
        if (data.load != Load.Ready && target == Destination.Settings) {
            publish(session.copy(isSettingsOpen = true))
        } else if (target is Destination.Open && data.load != Load.Ready) {
            publish(session.copy(incomingId = target.id))
        } else if (isAvailable(target, data)) {
            val draft = session.draft
            val original = draft?.let { record -> data.records.find { it.id == record.id } ?: create(record.id) }
            if (draft != original) {
                publish(session.copy(pending = target, isSaveFailed = false))
            } else {
                arrive(target)
            }
        }
    }

    private fun isAvailable(target: Destination, data: EditorState<T>): Boolean = when (target) {
        is Destination.Open -> target.id != session.draft?.id && data.records.any { it.id == target.id }
        Destination.Add -> data.load == Load.Ready
        Destination.Home, Destination.Settings -> true
    }

    private fun arrive(target: Destination) {
        val records = current.value.records
        val draft = when (target) {
            is Destination.Open -> records.find { it.id == target.id }
            Destination.Add -> create(unusedId(records))
            Destination.Home, Destination.Settings -> null
        }
        val next = Session(draft, target == Destination.Settings, incomingId = session.incomingId)
        publish(next)
    }

    override fun edit(value: T) {
        val data = current.value
        if (value.id == session.draft?.id && !data.isSaving && !data.isPromptOpen) {
            publish(session.copy(draft = value, isDraftRecoveryFailed = false))
        }
    }

    override fun save() {
        val value = session.draft ?: return
        if (current.value.isSaving || !value.isValid || current.value.load != Load.Ready) return
        val destination = session.pending ?: Destination.Home
        publish(session.copy(isSaveFailed = false), current.value.copy(isSaving = true))
        viewModelScope.launch {
            try {
                val records = store.save(value)
                current.value = current.value.copy(records = records, isSaving = false)
                arrive(destination)
            } catch (_: IOException) {
                publish(session.copy(isSaveFailed = true), current.value.copy(isSaving = false))
            }
        }
    }

    override fun discard() {
        if (current.value.isPromptOpen) session.pending?.let(::arrive)
    }

    override fun cancel() {
        if (current.value.isPromptOpen) publish(session.copy(pending = null))
    }
}
