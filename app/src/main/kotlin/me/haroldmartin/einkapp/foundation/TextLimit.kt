package me.haroldmartin.einkapp.foundation

import androidx.compose.foundation.text.input.InputTransformation
import androidx.compose.foundation.text.input.TextFieldBuffer
import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.SemanticsPropertyReceiver
import androidx.compose.ui.semantics.maxTextLength
import me.haroldmartin.einkapp.R

private class TextLimit(private val max: Int) : InputTransformation {
    override fun SemanticsPropertyReceiver.applySemantics() {
        maxTextLength = max
    }

    override fun TextFieldBuffer.transformInput() {
        if (length > max && length > originalText.length) revertAllChanges()
    }
}

/**
 * Refuses an edit that leaves more than [max] characters, so the draft stays small enough for saved state. Text that
 * is already longer can still be shortened.
 */
internal fun textLimit(max: Int): InputTransformation = TextLimit(max)

/** Says that [text] has reached [max]. Below the limit there is no note, so typing does not redraw one. */
@Composable
@ReadOnlyComposable
internal fun limitNote(text: String, max: Int): String? =
    if (text.length >= max) stringResource(R.string.limit_reached, max) else null
