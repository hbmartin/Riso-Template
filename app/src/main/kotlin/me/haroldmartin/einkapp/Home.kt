package me.haroldmartin.einkapp

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import me.haroldmartin.riso.RisoTheme

/** Replace the body with your feature. The shell owns Settings, paging and window insets. */
@Composable
internal fun Home(title: String) {
    Column(verticalArrangement = Arrangement.spacedBy(RisoTheme.spacing.medium)) {
        Text(title, style = RisoTheme.typography.title)
        Text(stringResource(R.string.welcome))
    }
}
