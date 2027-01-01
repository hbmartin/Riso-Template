package me.haroldmartin.einkapp.foundation

import androidx.compose.foundation.text.input.InputTransformation
import androidx.compose.foundation.text.input.TextFieldBuffer
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.LocalSaveableStateRegistry
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.SemanticsPropertyReceiver
import androidx.compose.ui.semantics.maxTextLength
import me.haroldmartin.einkapp.R
import me.haroldmartin.riso.RisoTextField

private class TextLimit(private val max: Int, private val onReject: () -> Unit) : InputTransformation {
    override fun SemanticsPropertyReceiver.applySemantics() {
        maxTextLength = max
    }

    override fun TextFieldBuffer.transformInput() {
        if (length > max && length > originalText.length) {
            revertAllChanges()
            onReject()
        }
    }
}

/** Rejects edits that grow past [max]. Text that is already longer can still be shortened. */
@Composable
@Suppress("LongParameterList")
internal fun DraftTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    max: Int,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    lineLimits: TextFieldLineLimits = TextFieldLineLimits.Default,
) {
    var isRejected by remember(max) { mutableStateOf(false) }
    val limit = remember(max) { TextLimit(max) { isRejected = true } }
    val supportingText = when {
        isRejected -> stringResource(R.string.limit_rejected, max)
        value.length >= max -> stringResource(R.string.limit_reached, max)
        else -> null
    }
    // The model already saves the draft text. Keep the field's undo history in memory during editing.
    CompositionLocalProvider(LocalSaveableStateRegistry provides null) {
        RisoTextField(
            value = value,
            onValueChange = { changed ->
                isRejected = false
                onValueChange(changed)
            },
            label = label,
            modifier = modifier,
            enabled = enabled,
            isError = isRejected,
            supportingText = supportingText,
            lineLimits = lineLimits,
            inputTransformation = limit,
        )
    }
}
