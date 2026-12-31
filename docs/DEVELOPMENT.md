# Developing your app

Open the repository root in Android Studio. Choose JDK 21 for Gradle in the IDE and point `JAVA_HOME` and your shell `PATH` to the same JDK. Use the checked-in Gradle wrapper. No sibling checkout or local Maven publication is needed.

## Prepare a machine

Install the Android SDK command-line tools through SDK Manager. Set `ANDROID_HOME` to the SDK directory and put `platform-tools` and `cmdline-tools/latest/bin` on `PATH`. Accept the SDK licenses for this installation. Install the packages listed in `config/android-sdk-packages.txt` through SDK Manager or run

```sh
xargs sdkmanager < config/android-sdk-packages.txt
./gradlew --version
./scripts/verify.sh --quick
```

On an x86-64 Linux machine without an SDK, such as a cloud container, install JDK 21 and run the setup script instead. It downloads the command-line tools and the listed packages to `ANDROID_HOME` or the older `ANDROID_SDK_ROOT`, or to `~/Android/Sdk` if neither is set, and sets `sdk.dir` in `local.properties` when needed. Review the [SDK licenses](https://developer.android.com/studio/terms) before accepting them.

```sh
./scripts/setup-machine.sh --accept-licenses
```

Maven Central limits busy networks with HTTP 429, and shared cloud machines often hit that. Gradle waits and tries up to five times. If builds still fail, point Gradle and Robolectric at a mirror for this shell. Mirrors can lack versions published in the last few days, so Gradle still asks Maven Central for those. Run the build again if one is refused. Gradle keeps what it has already downloaded.

```sh
export ORG_GRADLE_PROJECT_mavenCentralMirror=https://maven-central.storage-download.googleapis.com/maven2
```

The minimum device API is 29. The target is 37. The compiler needs the 37.1 platform. A local `sdk.dir` in `local.properties` also works. The helpers use Bash and Python 3.10+ with the standard library. On a machine with an unavailable Gradle cache, set `GRADLE_USER_HOME` to a writable directory before building. The first build needs the network for Gradle, Maven artifacts and Robolectric's Android runtime. Runtime functionality is offline.

## Add the first feature

1. Open `Home.kt` below `app/src/main/kotlin`. Keep the `Home(title: String)` signature while replacing its body. For example, replace the welcome text with a count of locally stored notes. Remove unused imports and strings. For stateful features, expose immutable screen state and pass actions to the feature from its owner.
2. Use `RisoTheme` typography, colors and spacing. `App.kt` places Home and the Settings button in a single `RisoScaffold`. The scaffold owns insets, scrolling, snap behavior and page buttons. Avoid adding another full-height scroll or window padding to Home. For custom scrolling, give the pane bounded space, disable the scaffold's pane scrolling and pass the active `RisoPaging` configuration to `risoVerticalScroll`. For a long list, use `RisoPagedColumn` instead. It needs a bounded height too, so pass `scrollPanes = false` to the scaffold. A single pane stops growing at 720 dp. To fill a wide window, pass `RisoTheme` a `layout` with a larger `singlePaneMaxWidth`.
3. Update the Home preview and review its screenshot. Keep the Settings route accessible and add a host test for your new behavior. Use the [device checklist](DEVICE-TESTING.md) to check large text and small windows.
4. Edit `app/src/main/res/drawable/press.xml` to replace the black foreground vector. The adaptive icon at `res/mipmap-anydpi/ic_launcher.xml` uses the same silhouette for its monochrome mask. Check a small icon on light, dark and themed launchers, including circular crops. Review `res/values/strings.xml`, application ID, license and privacy policy before distribution.

## Open the app from a widget, notification or other app

Widgets, notifications, shortcuts and other apps start `MainActivity` with an intent. Broadcasts can wake the app without showing a screen.

- **Wait for the data.** An intent can arrive before the app has loaded what it refers to. Read it in `onNewIntent`, and in `onCreate` only when `savedInstanceState` is null. Keep the request in saved state, apply it once loading finishes and then clear it. Otherwise rotation loses the request or repeats it.
- **Check every value.** `MainActivity` is exported, so any app can send it an intent. Turn extras and URIs into a small type of your own, check their ranges and ignore anything that does not fit.
- **Keep other components closed.** Set `android:exported="false"` on receivers, services and providers. Broadcasts from Android itself still arrive, including boot and widget updates. Broadcasts from other apps do not, and that includes preinstalled ones such as the calendar provider. If another app has to reach a component, protect it with a permission.
- **Record it.** The release check rejects any permission or exported component missing from `config/release-policy.json`. Add the permission that protects the component and a `reason`, or say under `open` why any app may use it. Do not change the check in `scripts/android.py` to make it pass.

Add a host test for a request that arrives before loading finishes, one that survives recreation and one with invalid values.

## Where behavior lives

- `MainActivity` enables edge-to-edge drawing, collects lifecycle-aware state and sets the window surface and bar contrast. The OS launch window follows the system theme. An explicit Paper or Ink override takes effect when local preferences load, so the launch window may briefly differ on a cold start.
- `App` restores the Settings route and handles Back. Theme defaults to System. Paper and Ink force the light and dark Riso palettes. The initial loading surface is blank.
- `SettingsStore` reads and atomically saves theme and hardware paging together in app-private Preferences DataStore. Rows keep keyboard focus during saves. `SettingsModel` displays the last confirmed values and combines new edits into the next write. Repeated taps while the switch still shows On all request Off. After a write failure, Retry or a new edit saves the latest requested combination. A read failure exposes defaults with editing disabled until Retry succeeds. The error message and Retry stay in place during either retry. Keep stored key names and enum values stable or provide a migration.
- `src/debug` provides Diagnostics. `src/release` supplies a no-op entry. Put synthetic data and debugging controls in the debug source set. Avoid polling, continuous animations, timer-driven redraws and transient-only errors.
- The manifest disables backup. The rules in `res/xml/backup_rules.xml` exclude all nine storage domains from cloud backup and device transfer, including the files directory that holds DataStore preferences. The starter needs no Internet permission, account, Play Services or vendor SDK. Review the data policy, tests and release checks together when adding a capability.

## Run checks

| Purpose | Command |
| --- | --- |
| Fix formatting | `./gradlew :app:detektDebug --auto-correct :app:detektDebugUnitTest --auto-correct` |
| Check style, compile and test on the host | `./scripts/verify.sh --quick` |
| Host UI tests only | `./gradlew :app:testDebugUnitTest` |
| Lint and Detekt | `./gradlew :app:lintDebug :app:detektMain :app:detektDebugUnitTest` |
| Compare preview images | `./gradlew :app:validateDebugScreenshotTest` |
| Complete local verification | `./scripts/verify.sh` |
| Inspect the unsigned release | `./scripts/check-release.sh` |

The quick check runs Detekt on the debug sources and unit tests first and stops there if it finds a problem. The full check adds the release sources, device tests and previews. Auto-correct edits source files. It fixes import order, indentation and spacing and leaves findings that need a decision. Full verification includes the quick tasks, Python script tests, static analysis, screenshot comparison, instrumentation compilation and release inspection. It never selects a connected device. Reports are under `app/build/reports/` and `build/reports/`. Host UI tests use Robolectric at API 35. The device workflow runs the restart check separately.

CI also tests two Semgrep rules for Android command-line tool paths and atomic sandbox recovery writes. To run the same checks locally with Semgrep 1.190.0, use

```sh
semgrep --test config/semgrep
semgrep scan --error --config config/semgrep/android.yml --config config/semgrep/recovery.yml \
  .github/actions .github/workflows scripts/device.py
```

Previews in `app/src/screenshotTest/kotlin/preview/Screens.kt` fix the title, size, palette, locale and font scale. The title stays constant through initialization. Compare Paper Home, Ink Settings and double-size RTL Settings. To accept an intentional change, run `./gradlew :app:updateDebugScreenshotTest`, inspect the images in `app/src/screenshotTestDebug/reference/` and commit them with the UI change. A screenshot plugin path encoding bug can cause `NoSuchFileException` in checkouts with non-ASCII characters in the absolute path. Use an ASCII checkout path for these tasks. Spaces in the path and Unicode in the app label work.

## Maintain a generated project

Git ignores `build/` and `output/` across modules and keeps those names available in source packages. If a module itself is named `output` or `build`, add an exception for its exact directory at the end of the root `.gitignore`. For example, `!/features/output/` tracks that module while its generated `build/` and `output/` folders stay ignored.

Keep `.riso.json` as a record of the original identity and template version. The [template's changelog](https://github.com/hbmartin/Riso-Template/blob/main/CHANGELOG.md) lists what changed since. Adopt future template improvements as reviewed patches. The project builds independently. Compare Gradle wrapper checksums, `gradle/libs.versions.toml`, SDK versions in CI and scripts, Riso behavior, settings migrations and release checks when upgrading. Use the published Riso dependency. Review `config/detekt/detekt.yml` and `app/lint.xml` before accepting rule changes. Lint skips `GradleDependency` and `AndroidGradlePluginVersion` so newer library, Gradle and Android Gradle Plugin releases remain advisory. Other enabled lint warnings still fail verification.

GitHub Actions runs host verification and disposable emulator tests. Dependabot checks Gradle dependencies and action pins weekly. Review grouped updates, inspect screenshot diffs, then exercise the supported API endpoints and an in-place update before [publishing](RELEASING.md).
