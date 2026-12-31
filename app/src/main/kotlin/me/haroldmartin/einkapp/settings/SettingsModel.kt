package me.haroldmartin.einkapp.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

internal enum class Status { Loading, Ready, Saving, ReadError, RetryingRead, WriteError, RetryingWrite }

internal sealed interface SettingsEdit {
    data class Theme(val choice: ThemeChoice) : SettingsEdit

    data class HardwarePaging(val isEnabled: Boolean) : SettingsEdit
}

internal fun Settings.edited(edit: SettingsEdit) = when (edit) {
    is SettingsEdit.Theme -> copy(theme = edit.choice)
    is SettingsEdit.HardwarePaging -> copy(isHardwarePagingEnabled = edit.isEnabled)
}

internal data class SettingsState(
    val settings: Settings = Settings(),
    val status: Status = Status.Loading,
)

internal class SettingsModel(private val store: SettingsStore) : ViewModel() {
    private val current = MutableStateFlow(SettingsState())
    val state = current.asStateFlow()
    private val requested = MutableStateFlow(Settings())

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

    fun update(edit: SettingsEdit) {
        val state = current.value
        when (state.status) {
            Status.Ready -> save(state.settings.edited(edit))
            Status.WriteError -> save(requested.value.edited(edit))
            Status.Saving, Status.RetryingWrite -> requested.value = requested.value.edited(edit)
            Status.Loading, Status.ReadError, Status.RetryingRead -> Unit
        }
    }

    private fun save(next: Settings) {
        requested.value = next
        val status = if (current.value.status == Status.WriteError) Status.RetryingWrite else Status.Saving
        current.value = current.value.copy(status = status)
        viewModelScope.launch {
            try {
                // One writer drains the latest combination of edits after each suspended save.
                while (requested.value != current.value.settings) {
                    val target = requested.value
                    store.save(target)
                    current.value = SettingsState(target, status)
                }
                current.value = current.value.copy(status = Status.Ready)
            } catch (_: IOException) {
                current.value = current.value.copy(status = Status.WriteError)
            }
        }
    }

    fun retry() {
        when (current.value.status) {
            Status.ReadError -> load(Status.RetryingRead)
            Status.WriteError -> save(requested.value)
            Status.Ready, Status.Saving, Status.Loading, Status.RetryingRead, Status.RetryingWrite -> Unit
        }
    }
}
