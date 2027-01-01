package me.haroldmartin.einkapp

import android.os.Looper
import androidx.datastore.core.CorruptionException
import androidx.lifecycle.SavedStateHandle
import androidx.test.ext.junit.runners.AndroidJUnit4
import me.haroldmartin.einkapp.foundation.Destination
import me.haroldmartin.einkapp.foundation.Load
import me.haroldmartin.einkapp.foundation.NEW_RECORD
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
        editors.forEach { (editor, label) ->
            editor.navigate(Destination.Add)
            val draft = editor.state.value.session.draft
            assertEquals(NEW_RECORD, draft?.id)
            editor.edit(Item(NEW_RECORD, label))
            editor.save()
        }
        assertEquals(listOf(pencil, ruler, Item(3, "Eraser"), Item(4, "Compass")), store.records)
    }

    @Test(timeout = 30_000)
    fun fullIdRangeRefusesTheSave() {
        val last = Item(Long.MAX_VALUE - 1, "Last")
        val full = MemoryRecords(listOf(last))
        val model = testEditor(full)
        model.navigate(Destination.Add)
        model.edit(Item(NEW_RECORD, "One more"))
        model.save()
        assertTrue(model.state.value.session.isSaveFailed)
        assertEquals(listOf(last), full.records)
        val renamed = Item(last.id, "Renamed")
        val file = ItemSerializer.defaultValue.copy(items = listOf(last))
        assertEquals(listOf(renamed), file.saving(renamed).items)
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
