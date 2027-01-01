package me.haroldmartin.einkapp

import android.os.Looper
import androidx.datastore.core.CorruptionException
import androidx.lifecycle.SavedStateHandle
import androidx.test.ext.junit.runners.AndroidJUnit4
import me.haroldmartin.einkapp.foundation.Destination
import me.haroldmartin.einkapp.foundation.Load
import me.haroldmartin.einkapp.items.DESCRIPTION_LIMIT
import me.haroldmartin.einkapp.items.Item
import me.haroldmartin.einkapp.items.ItemSerializer
import me.haroldmartin.einkapp.items.saving
import me.haroldmartin.einkapp.testing.MemoryRecords
import me.haroldmartin.einkapp.testing.testEditor
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.runBlocking

@RunWith(AndroidJUnit4::class)
class EditorTest {
    private val pencil = Item(1, "Pencil")
    private val ruler = Item(2, "Ruler")
    private val edited = pencil.copy(name = "Charcoal")
    private val store = MemoryRecords(listOf(pencil, ruler))
    private val handle = SavedStateHandle()

    @Test(timeout = 30_000)
    fun openOnceAfterLoading() {
        val gate = CompletableDeferred<Unit>()
        store.readGate = gate
        val first = testEditor(store, handle)
        first.navigate(Destination.Open(1))
        assertNull(first.state.value.session.draft)
        val restored = testEditor(store, SavedStateHandle(handle.keys().associateWith { handle.get<String>(it) }))
        gate.complete(Unit)
        shadowOf(Looper.getMainLooper()).idle()
        assertEquals(pencil, restored.state.value.session.draft)
        assertNull(restored.state.value.session.incomingId)
        restored.navigate(Destination.Home)
        assertNull(restored.state.value.session.draft)
    }

    @Test(timeout = 30_000)
    fun restoreCancelAndRetry() {
        val first = testEditor(store, handle)
        first.navigate(Destination.Open(1))
        first.edit(edited)
        first.navigate(Destination.Open(99))
        assertFalse(first.state.value.isPromptOpen)
        first.navigate(Destination.Open(2))
        val model = testEditor(store, handle)
        assertTrue(model.state.value.isPromptOpen)
        model.cancel()
        assertEquals(edited, model.state.value.session.draft)
        assertNull(model.state.value.session.pending)
        model.navigate(Destination.Open(2))
        store.isWriteFailing = true
        model.save()
        assertTrue(model.state.value.session.isSaveFailed)
        assertEquals(edited, model.state.value.session.draft)
        assertEquals(pencil, store.records.firstOrNull())
        store.isWriteFailing = false
        val gate = CompletableDeferred<Unit>()
        store.writeGate = gate
        model.save()
        model.save()
        model.navigate(Destination.Settings)
        assertTrue(model.state.value.isSaving)
        gate.complete(Unit)
        shadowOf(Looper.getMainLooper()).idle()
        assertEquals(ruler, model.state.value.session.draft)
        assertNull(model.state.value.session.pending)
        assertEquals(edited, store.records.singleOrNull { it.id == 1L })
        assertEquals(2, store.attempts)
    }

    @Test(timeout = 30_000)
    fun backAndDiscard() {
        val model = testEditor(store)
        model.navigate(Destination.Add)
        model.save()
        model.navigate(Destination.Home)
        assertFalse(model.state.value.isPromptOpen)
        model.navigate(Destination.Open(1))
        model.edit(edited)
        model.navigate(Destination.Home)
        assertTrue(model.state.value.isPromptOpen)
        model.discard()
        assertNull(model.state.value.session.draft)
        assertEquals(listOf(pencil, ruler), store.records)
    }

    @Test(timeout = 30_000)
    fun failedLoadKeepsSettings() {
        store.isReadFailing = true
        val model = testEditor(store)
        model.navigate(Destination.Add)
        assertNull(model.state.value.session.draft)
        model.navigate(Destination.Settings)
        assertTrue(model.state.value.session.isSettingsOpen)
        model.navigate(Destination.Home)
        model.navigate(Destination.Open(2))
        assertEquals(Load.Failed, model.state.value.load)
        store.isReadFailing = false
        model.retryLoad()
        assertEquals(ruler, model.state.value.session.draft)
        assertEquals(0, store.attempts)
    }

    @Test(timeout = 30_000)
    fun settingsClosesOverRestoredPrompt() {
        val first = testEditor(store, handle)
        first.navigate(Destination.Open(1))
        first.edit(edited)
        first.navigate(Destination.Open(2))
        assertTrue(first.state.value.isPromptOpen)
        val gate = CompletableDeferred<Unit>()
        store.readGate = gate
        val restored = testEditor(store, handle)
        restored.navigate(Destination.Settings)
        assertTrue(restored.state.value.session.isSettingsOpen)
        gate.complete(Unit)
        shadowOf(Looper.getMainLooper()).idle()
        assertTrue(restored.state.value.isPromptOpen)
        restored.navigate(Destination.Home)
        assertFalse(restored.state.value.session.isSettingsOpen)
        assertTrue(restored.state.value.isPromptOpen)
        assertEquals(edited, restored.state.value.session.draft)
    }

    @Test(timeout = 30_000)
    fun twoEditorsKeepBothNewRecords() {
        val editors = listOf(testEditor(store) to "Eraser", testEditor(store) to "Compass")
        val drafts = editors.map { (editor, label) ->
            editor.navigate(Destination.Add)
            val blank = checkNotNull(editor.state.value.session.draft)
            Item(blank.id, label).also(editor::edit)
        }
        // Both lists were read before either save, so neither editor knows the other's new record.
        editors.forEach { (editor, _) -> editor.save() }
        assertEquals(listOf(pencil, ruler) + drafts, store.records)
        assertEquals(4, store.records.map { it.id }.toSet().size)
    }

    @Test(timeout = 30_000)
    fun repeatedSaveStoresOneRecord() {
        val first = testEditor(store, handle)
        first.navigate(Destination.Add)
        val blank = checkNotNull(first.state.value.session.draft)
        val draft = Item(blank.id, "Eraser")
        first.edit(draft)
        // Android took this snapshot before the save finished and restores it after the process died.
        val snapshot = SavedStateHandle(handle.keys().associateWith { handle.get<String>(it) })
        first.save()
        assertEquals(listOf(pencil, ruler, draft), store.records)
        val restored = testEditor(store, snapshot)
        assertEquals(draft, restored.state.value.session.draft)
        restored.save()
        assertEquals(listOf(pencil, ruler, draft), store.records)
    }

    @Test(timeout = 30_000)
    fun oversizedDraftReopensTheSavedRecord() {
        val legacyText = "x".repeat(70_000)
        val legacy = Item(pencil.id, "Pencil", legacyText)
        val legacyStore = MemoryRecords(listOf(legacy))
        val first = testEditor(legacyStore, handle)
        first.navigate(Destination.Open(legacy.id))
        val snapshot = SavedStateHandle(handle.keys().associateWith { handle.get<String>(it) })
        val unchanged = testEditor(legacyStore, snapshot)
        assertEquals(legacy, unchanged.state.value.session.draft)
        assertFalse(unchanged.state.value.session.isDraftRecoveryFailed)

        val draft = Item(legacy.id, "Charcoal", legacyText.dropLast(20))
        first.edit(draft)
        first.navigate(Destination.Home)
        assertTrue(first.state.value.isPromptOpen)
        assertEquals(draft, first.state.value.session.draft)
        val restored = testEditor(legacyStore, handle)
        assertEquals(legacy, restored.state.value.session.draft)
        assertTrue(restored.state.value.session.isDraftRecoveryFailed)
        assertFalse(restored.state.value.isPromptOpen)
        assertEquals(listOf(legacy), legacyStore.records)
        assertEquals(0, legacyStore.attempts)
    }

    @Test(timeout = 30_000)
    fun oversizedDraftIsLostOnlyUntilItIsSaved() {
        val legacy = Item(pencil.id, "Pencil", "x".repeat(70_000))
        val draft = legacy.copy(name = "Charcoal")
        val legacyStore = MemoryRecords(listOf(legacy))
        val first = testEditor(legacyStore, handle)
        first.navigate(Destination.Open(legacy.id))
        first.edit(draft)
        val gate = CompletableDeferred<Unit>()
        legacyStore.writeGate = gate
        first.save()
        // Android took this snapshot while the save was running and restores it after the process died.
        val snapshot = handle.keys().associateWith { handle.get<String>(it) }
        val interrupted = testEditor(legacyStore, SavedStateHandle(snapshot))
        assertEquals(legacy, interrupted.state.value.session.draft)
        assertTrue(interrupted.state.value.session.isDraftRecoveryFailed)

        gate.complete(Unit)
        shadowOf(Looper.getMainLooper()).idle()
        assertEquals(listOf(draft), legacyStore.records)
        val restored = testEditor(legacyStore, SavedStateHandle(snapshot))
        assertEquals(draft, restored.state.value.session.draft)
        assertFalse(restored.state.value.session.isDraftRecoveryFailed)
    }

    @Test(timeout = 30_000)
    fun requestedRecordOpensUnderTheRecoveryNotice() {
        val legacy = Item(pencil.id, "Pencil", "x".repeat(70_000))
        val legacyStore = MemoryRecords(listOf(legacy, ruler))
        val first = testEditor(legacyStore, handle)
        first.navigate(Destination.Open(legacy.id))
        first.edit(legacy.copy(name = "Charcoal"))
        val gate = CompletableDeferred<Unit>()
        legacyStore.readGate = gate
        val restored = testEditor(legacyStore, handle)
        // The request arrives while the restored editor is still loading.
        restored.navigate(Destination.Open(ruler.id))
        gate.complete(Unit)
        shadowOf(Looper.getMainLooper()).idle()
        assertEquals(ruler, restored.state.value.session.draft)
        assertTrue(restored.state.value.session.isDraftRecoveryFailed)
        restored.navigate(Destination.Home)
        assertFalse(restored.state.value.session.isDraftRecoveryFailed)
    }

    @Test(timeout = 30_000)
    fun draftWithinTheLimitRestoresEvenWithJsonEscapes() {
        val first = testEditor(store, handle)
        first.navigate(Destination.Open(pencil.id))
        val draft = Item(pencil.id, "Charcoal", "\u0001".repeat(DESCRIPTION_LIMIT))
        first.edit(draft)
        first.navigate(Destination.Open(ruler.id))
        val restored = testEditor(store, handle)
        assertEquals(draft, restored.state.value.session.draft)
        assertTrue(restored.state.value.isPromptOpen)
        assertFalse(restored.state.value.session.isDraftRecoveryFailed)
    }

    @Test(timeout = 30_000)
    fun unreadableIdRefusesTheSave() {
        val file = ItemSerializer.defaultValue.copy(items = listOf(pencil))
        listOf(0L, -1L, Long.MAX_VALUE).forEach { id ->
            assertThrows(IOException::class.java) { file.saving(Item(id, "Unreadable")) }
        }
        assertEquals(listOf(edited), file.saving(edited).items)
    }

    @Test(timeout = 30_000)
    fun unreadableFilesStayUnreadable() {
        val duplicate = """{"id":1,"name":"Pencil"}"""
        val samples = listOf(
            "broken",
            """{"version":2,"items":[]}""",
            """{"version":1,"items":[$duplicate,$duplicate]}""",
            """{"version":1,"items":[{"id":0}]}""",
        )
        samples.forEach { text ->
            assertThrows(CorruptionException::class.java) {
                runBlocking { ItemSerializer.readFrom(text.byteInputStream()) }
            }
        }
    }
}
