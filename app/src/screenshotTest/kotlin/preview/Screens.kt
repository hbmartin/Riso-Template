package preview

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.android.tools.screenshot.PreviewTest
import me.haroldmartin.einkapp.Home
import me.haroldmartin.einkapp.R
import me.haroldmartin.einkapp.settings.SettingsScreen
import me.haroldmartin.einkapp.settings.SettingsState
import me.haroldmartin.einkapp.settings.Status
import me.haroldmartin.riso.RisoButton
import me.haroldmartin.riso.RisoScaffold
import me.haroldmartin.riso.RisoTheme
import me.haroldmartin.riso.RisoThemeDefaults

// A constant title keeps reviewed references valid when the application is renamed.
@PreviewTest
@Preview(name = "Paper", widthDp = 400, heightDp = 700, locale = "en")
@Composable
private fun Welcome() {
    RisoTheme {
        RisoScaffold(primaryPane = {
            Home("Field Notes")
            RisoButton(onClick = {}) { Text(stringResource(R.string.settings)) }
        })
    }
}

@PreviewTest
@Preview(name = "Ink", widthDp = 400, heightDp = 840, locale = "en")
@Preview(name = "Large", widthDp = 360, heightDp = 700, locale = "ar", fontScale = 2f)
@Composable
private fun Preferences() {
    RisoTheme(colors = RisoThemeDefaults.darkColors) {
        RisoScaffold(primaryPane = {
            SettingsScreen(state = SettingsState(status = Status.Ready), onUpdate = {}, onRetry = {}, onBack = {})
        })
    }
}
