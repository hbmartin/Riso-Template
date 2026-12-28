package me.haroldmartin.einkapp.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

internal enum class Status { Loading, Ready, Saving, ReadError, RetryingRead, WriteError }

internal data class SettingsState(
    val settings: Settings = Settings(),
    val status: Status = Status.Loading,
)

internal class SettingsModel(private val store: SettingsStore) : ViewModel() {
    private val current = MutableStateFlow(SettingsState())
    val state = current.asStateFlow()
    private val pending = MutableStateFlow<Settings?>(null)

    init {
        load(Status.Loading)
    }

    private fun load(status: Status) {
        current.value = current.value.copy(status = status)
        viewModelScope.launch {
            current.value = try {
                SettingsState(store.read(), Status.Ready)
            } catch (_: IOException) {
                SettingsState(status = Status.ReadError)
            }
        }
    }

    fun update(next: Settings) {
        val previous = current.value
        if (previous.status != Status.Ready && previous.status != Status.WriteError) return
        current.value = previous.copy(status = Status.Saving)
        viewModelScope.launch {
            try {
                store.save(next)
                pending.value = null
                current.value = SettingsState(next, Status.Ready)
            } catch (_: IOException) {
                pending.value = next
                current.value = previous.copy(status = Status.WriteError)
            }
        }
    }

    fun retry() {
        when (current.value.status) {
            Status.ReadError -> load(Status.RetryingRead)
            Status.WriteError -> pending.value?.let(::update)
            Status.Ready, Status.Saving, Status.Loading, Status.RetryingRead -> Unit
        }
    }
}
