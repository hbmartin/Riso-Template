# Developing your app

Open the repository root in Android Studio. Choose JDK 21 for Gradle in the IDE. For direct wrapper commands, set `JAVA_HOME` to JDK 21. The scripts check the configured JDK and common installation paths on macOS and Linux. They change only their own process environment. Run `python3 -B scripts/jdk.py` to see the selected directory. Use the checked-in Gradle wrapper. No sibling checkout or local Maven publication is needed.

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

Start with one action a real user wants to finish. If you work with an agent, describe what should happen and how you will recognize success. Try the first working feature before the separate documentation, branding, privacy, licensing and language review in `AGENTS.md`.

1. Run the starter. Add Pencil and Ruler. Rename Pencil and press Back. Cancel keeps your edits. Discard forgets them. Save writes them before going to the requested screen. Settings uses a separate store.
2. Replace the `items` package with your data class, validation, draft defaults, store, rows and editor. For a checklist, use a task title, steps and completion switch. Compare immutable values to detect changes. The editor gives a new record a random positive ID when it creates the draft. Store each record under its ID and replace one that already has it. Then two windows never share an ID, and saving a draft twice stores it once. Keep that ID stable across renames. Implement `RecordStore` so a successful write returns the updated collection. Report read and write failures with `IOException`. Keep a versioned file and migrate old formats before changing field names. The sample rejects malformed data and unsupported versions without overwriting them. Use a different file for an unrelated feature.
3. In `Home.kt`, change `Feature`, `createFeature` and the calls to the row and field composables. Keep the rest of the app independent of the record type. `DraftTextField` limits new input and keeps undo history in memory. `EditorModel` restores navigation and small drafts from Android saved state. If an edited legacy draft is too large, it reopens the saved record and shows a notice. For long documents, persist a draft separately and restore its ID.
4. Keep `EditorScaffold` for automatic pane selection. A compact window shows the editor alone. Wide windows show both panes and tall ones stack them. The scaffold owns insets. Use a bounded `RisoPagedColumn` with the supplied state, keys and stable item keys for the list. The editor already has a paged scroll container. Use `RisoTheme` spacing and typography. Send edits through callbacks and collect observable state with lifecycle awareness at the owner.
5. Update string resources, test data, device journeys and feature previews. Delete the old feature and obsolete reference images. Verify Settings, Back, switching records with a dirty draft, retry, and paging at large text sizes and in RTL. Use the [device checklist](DEVICE-TESTING.md). When ready to brand the app, replace the foreground in `res/drawable/press.xml` and inspect launcher masks.

The template's `scripts/test-template.sh --build` demonstrates the replacement in a generated copy. It builds and tests a checklist with its own editor, storage and previews. The replacement fixture is removed during initialization.

## Open the app from a widget, notification or other app

Create an item in an ordinary debug build. From the project root, the second command prints the saved items with their IDs. With that app open or stopped, run the third with one of those IDs in place of `ID`.

```sh
package=$(python3 -B -c 'import sys; sys.path.insert(0,"scripts"); from android import coordinates; print(coordinates()[0])')
adb -s SERIAL shell run-as "$package.debug" cat files/datastore/items.json
adb -s SERIAL shell am start -n "$package.debug/$package.MainActivity" --el open_item ID
```

Only the debug source set reads `open_item`. The release parser ignores the example. To support real entry points, replace the release parser with the app's validated contract. Keep `Destination.Open` and the saved request in the shared editor. A request for a missing item leaves the current edit alone. A different saved item goes through the same unsaved changes prompt. Cancel drops that request. A failed save keeps the draft and destination for Retry.

Widgets, notifications, shortcuts and other apps start `MainActivity` with an intent. Broadcasts can wake the app without showing a screen.

- **Wait for the data.** An intent can arrive before the app has loaded what it refers to. Read it in `onNewIntent`, and in `onCreate` only when `savedInstanceState` is null. Keep the request in saved state, apply it once loading finishes and then clear it. Otherwise rotation loses the request or repeats it.
- **Check every value.** `MainActivity` is exported, so any app can send it an intent. Turn extras and URIs into a small type of your own, check their ranges and ignore anything that does not fit.
- **Keep other components closed.** Set `android:exported="false"` on receivers, services and providers. Broadcasts from Android itself still arrive, including boot and widget updates. Broadcasts from other apps do not, and that includes preinstalled ones such as the calendar provider. If another app has to reach a component, protect it with a permission.
- **Record it.** The release check rejects any permission or exported component missing from `config/release-policy.json`. Add the permission that protects the component and a `reason`, or say under `open` why any app may use it. Do not change the check in `scripts/android.py` to make it pass.

Exercise requests before loading finishes, across recreation and with invalid values. See [optional features](RECIPES.md) for app-specific integrations.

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
| Concise output and full log | `./scripts/verify.sh --summary` |
| Up to two host test processes | `./scripts/verify.sh --quick --workers 2` |
| Disposable emulator, separate from verification | `./scripts/emulator-test.sh` |
| Complete local verification | `./scripts/verify.sh` |
| Inspect the unsigned release | `./scripts/check-release.sh` |

The quick check runs Detekt on the debug sources and unit tests first and stops there if it finds a problem. The full check adds the release sources, device tests and previews. Auto-correct edits source files. It fixes import order, indentation and spacing and leaves findings that need a decision. Full verification includes the quick tasks, Python script tests, static analysis, screenshot comparison, instrumentation compilation and release inspection. It never selects a connected device. Reports are under `app/build/reports/` and `build/reports/`. Host UI tests use Robolectric at API 35. The device workflow runs the restart check separately.

Summary mode writes combined output to `build/reports/verification.log` and preserves the failing command's status. Keep the default single host test process on small machines. Use `--workers 1` through `--workers 4` to choose the maximum. Each process can load Robolectric separately. This option only affects host tests. Parallel execution trades memory for possible speedups, so compare uncached runs locally before opting in.

Use `@Test(timeout = 30_000)` for host tests. A stalled test reports its class and method, with a 15-minute task timeout as a fallback. `testing/Fixtures.kt` and `MemorySettings.kt` provide ready state and controllable stores. Hold a read or write with `CompletableDeferred`, assert the loading state, complete it from the test and wait for Compose to settle. Use `waitUntil` with a deadline for asynchronous storage. Avoid sleeping and waiting on the UI thread. Scroll controls into view before interacting inside a scroll container. Paged lists compose only the current rows, so page to the row first.

The custom Detekt rules inherit the pinned version's delegate, list, conversion and inline callback options. Composable callbacks are an explicit exception. Test doubles can use mutable fields and collections, and tests can bridge suspending calls off the UI thread. Named arguments, function limits, Boolean naming and file naming remain enforced. Avoid file-specific exceptions for types absent from your project.

CI also tests two Semgrep rules for Android command-line tool paths and atomic sandbox recovery writes. To run the same checks locally with Semgrep 1.190.0, use

```sh
semgrep --test config/semgrep
semgrep scan --error --config config/semgrep/android.yml --config config/semgrep/recovery.yml \
  .github/actions .github/workflows scripts/device.py
```

Previews in `app/src/screenshotTest/kotlin/preview/` fix the title, size, palette, locale and font scale. The title stays constant through initialization. Compare the empty list, compact, wide, stacked and large RTL editors, Ink Settings and double-size RTL Settings. Keep the existing local and CI reports.

The comparison engine counts every changed pixel equally. The threshold of 0.0000006 permits one or two changed pixels across these references. All seven matched exactly on Apple Silicon and an emulated Linux x86-64 JVM. The pinned engine accepted one low-contrast pixel and rejected a four-pixel stroke, a solid 7 × 7 mark and a 22 × 8 focus outline in each Items preview. Repeat those checks on copies of the images when changing preview sizes, thresholds or the renderer.

To accept an intentional change, run `./gradlew :app:updateDebugScreenshotTest`, inspect the images in `app/src/screenshotTestDebug/reference/` and commit them with the UI change. A screenshot plugin path encoding bug can cause `NoSuchFileException` in checkouts with non-ASCII characters in the absolute path. Use an ASCII checkout path for these tasks. Spaces in the path and Unicode in the app label work.

## Maintain a generated project

Git ignores `build/` and `output/` across modules and keeps those names available in source packages. If a module itself is named `output` or `build`, add an exception for its exact directory at the end of the root `.gitignore`. For example, `!/features/output/` tracks that module while its generated `build/` and `output/` folders stay ignored.

Keep `.riso.json` as a record of the original identity and template version. The [template's changelog](https://github.com/hbmartin/Riso-Template/blob/main/CHANGELOG.md) lists what changed since. Adopt future template improvements as reviewed patches. The project builds independently. Compare Gradle wrapper checksums, `gradle/libs.versions.toml`, SDK versions in CI and scripts, Riso behavior, settings migrations and release checks when upgrading. Use the published Riso dependency. Review `config/detekt/detekt.yml` and `app/lint.xml` before accepting rule changes. Lint skips `GradleDependency` and `AndroidGradlePluginVersion` so newer library, Gradle and Android Gradle Plugin releases remain advisory. Other enabled lint warnings still fail verification.

GitHub Actions runs host verification and disposable emulator tests. Dependabot checks Gradle dependencies and action pins weekly. Review grouped updates, inspect screenshot diffs, then exercise the supported API endpoints and an in-place update before [publishing](RELEASING.md).
