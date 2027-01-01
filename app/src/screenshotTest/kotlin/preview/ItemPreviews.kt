package preview

import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview
import com.android.tools.screenshot.PreviewTest
import me.haroldmartin.einkapp.Home
import me.haroldmartin.einkapp.foundation.Destination
import me.haroldmartin.einkapp.foundation.EditorActions
import me.haroldmartin.einkapp.foundation.EditorState
import me.haroldmartin.einkapp.foundation.Load
import me.haroldmartin.einkapp.foundation.Session
import me.haroldmartin.einkapp.items.Item
import me.haroldmartin.riso.RisoPaging
import me.haroldmartin.riso.RisoTheme

private object PreviewActions : EditorActions<Item> {
    override fun navigate(target: Destination) = Unit
    override fun edit(value: Item) = Unit
    override fun save() = Unit
    override fun discard() = Unit
    override fun cancel() = Unit
    override fun retryLoad() = Unit
}

// A constant title keeps reviewed references valid when the application is renamed.
@Composable
private fun Example(state: EditorState<Item>) {
    RisoTheme {
        Home(title = "Field Notes", state = state, actions = PreviewActions, paging = RisoPaging())
    }
}

@PreviewTest
@Preview(name = "Empty", widthDp = 400, heightDp = 700, locale = "en")
@Composable
private fun NewList() {
    Example(EditorState(load = Load.Ready))
}

@PreviewTest
@Preview(name = "Compact", widthDp = 400, heightDp = 700, locale = "en")
@Preview(name = "Wide", widthDp = 960, heightDp = 560, locale = "en")
@Preview(name = "Tall", widthDp = 560, heightDp = 960, locale = "en")
@Preview(name = "LargeRTL", widthDp = 960, heightDp = 660, locale = "ar", fontScale = 1.6f)
@Composable
private fun Edit() {
    val pencil = Item(1, "Pencil", "Soft graphite")
    val entries = listOf(pencil, Item(2, "Ruler"), Item(3, "Sketchbook"))
    Example(EditorState(records = entries, session = Session(draft = pencil), load = Load.Ready))
}
