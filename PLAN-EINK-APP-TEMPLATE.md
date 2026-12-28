# Implementation plan for eink-app-template

**Proposed repository** · `hbmartin/eink-app-template`, a GitHub template for standalone Android apps

**Audience** · The person building the template, future maintainers and the first developer generating an app

**Status** · Design and work breakdown. The commands and filenames below describe the proposed repository. Use them as acceptance targets when implementing the template.

[Repository](#4-repository-structure) · [Initialization](#5-first-run-experience-and-initialization) · [App shell](#6-app-shell-and-interaction-rules) · [Sample](#7-reading-list-reference-app) · [CI](#8-developer-workflow-and-ci) · [Device tests](#9-device-isolation-and-acceptance) · [Work sequence](#11-implementation-sequence)

## 1. What the template should deliver

A developer chooses **Use this template**, clones the result, gives the app a name and package, and runs it on an e-ink device. The first screen already has readable type, stable controls, predictable Back behavior and usable paging. The developer can open the project in Android Studio without editing Gradle files or obtaining credentials.

Provide two outputs from the same source tree.

| Output | Use it when | What ships |
| --- | --- | --- |
| `empty` | You already know the product you want to build | The same theme, activity, adaptive screen, settings, static welcome state, diagnostics in debug builds, tests, CI and release checks. |

### Success measures for version 1

- **First run** in under ten minutes on a machine with JDK, Android SDK, project dependencies and an authorized device already available. Time from clone to the selected screen appearing. Report cold setup separately.
- **Usable offline** from first launch, including after force-stop. No runtime permission prompt, network access, account, analytics or periodic work in either default app.
- **E-ink behavior** verified on the BOOX Note Air4 C. Static content stays still. Search, paging, Back, resizing, error recovery, large type and physical input have reproducible checks.
- **Easy replacement** demonstrated by replacing the reading list with a different feature without modifying the activity, Gradle conventions, device runner or signing workflow.

## 2. Own the right code

| Owner | Responsibility | Boundary |
| --- | --- | --- |
| [Riso Compose](https://github.com/hbmartin/Riso-Compose) | Theme, controls, dialogs, paging, page-key support, adaptive pane layout and accessibility behavior inside components | Consume a published artifact. Send broadly useful UI fixes upstream. |
| Template | Build and release conventions, app shell, state ownership, navigation, persistence example, lifecycle, checks, documentation and device testing | Copy once into the generated app. Do not require future synchronization with the template. |
| Generated app | Product features, copy, data, device policy, privacy decisions, identities, signing and distribution | No shared account, secret, package, remote or production data from the source repo. |
| `hbmartin-detekt-rules` | Reusable static analysis for Kotlin and Compose | Propose optional `EinkRuleSet` there. The template opts in only after a compatible release exists. |

Start from a clean Android project. Reuse proven patterns from E-ink Todos, especially its [version catalog](https://github.com/hbmartin/eink-todos/blob/a8e5d2ac9c82e67cc61f0cb1ee5be3e25d2cca70/gradle/libs.versions.toml), [Android build](https://github.com/hbmartin/eink-todos/blob/a8e5d2ac9c82e67cc61f0cb1ee5be3e25d2cca70/app/build.gradle.kts) and [release inspection](https://github.com/hbmartin/eink-todos/blob/a8e5d2ac9c82e67cc61f0cb1ee5be3e25d2cca70/scripts/check-release.sh) as design references. Omit `sync-core`, `jvm-peer`, Automerge, LAN discovery, pairing, recovery journals, reminders, widgets and their manifests and tests. Keep the first application module small enough to read in one sitting.

## 3. Build baseline and Riso release dependency

Pin versions in `gradle/libs.versions.toml` and the wrapper. The following values come from the local E-ink Todos dependency update at `78fd2f9` and can differ from the linked main-branch snapshot. Recheck compatibility when starting the new repo. Change related tools together in tested updates.

| Area | Starting decision |
| --- | --- |
| Android | `minSdk = 29` for the initial device matrix, target 37, compile SDK 37 with `minorApiLevel = 1`. The minimum is a template choice. Supporting API 26–28 requires adding those devices to verification. |
| JVM and build | JDK and JVM target 21, Gradle 9.9.4 with distribution checksum, AGP 9.5.3 built-in Kotlin, Compose compiler plugin 2.5.0. Use Kotlin DSL. |
| UI | Compose BOM 2026.12.00, Activity Compose 1.13.1, Lifecycle 2.11.1. Explicitly declare APIs the app uses, including lifecycle-aware collection and ViewModel integration. |
| Riso | `me.haroldmartin:riso-compose:0.4.0` is the published baseline observed during planning. Gate full paging and the v1 template release on a published version with the required capabilities below. |
| State | AndroidX Preferences DataStore for small settings and bounded sample changes. Pin a tested stable release during setup. No default ORM, network stack or DI framework. |
| Quality | Detekt and ktlint wrapper 2.0.0-alpha.8, hbmartin rules 2.0.0-beta.2, Compose rules 0.7.0, Android Lint, JUnit and Compose tests. Keep the prerelease choices explicit. Do not infer that every plugin has the same release channel. |

### 3.1 Dependency gates

1. **Start now.** On 0.4.0 build the activity, theme, settings, simple adaptive screen, storage, initialization and scripts. Use only symbols present in the [0.4.0 API](https://github.com/hbmartin/Riso-Compose/blob/0.4.0/api/riso-compose.api). A short static list is sufficient for this milestone.
2. **Exercise the next APIs.** [Riso main at 70b9fa3](https://github.com/hbmartin/Riso-Compose/blob/70b9fa33813d0243125ad763ee9ec0dcb699d76b/README.md) describes the planned 0.5.0 capabilities. Test against an isolated, pinned candidate on a development branch if useful. Keep early integration changes off the default branch until their dependencies resolve normally.
3. **Adopt the first published release** that provides `RisoPagedColumn`, `RisoPageKeys`, `RisoTopBar`, `RisoListItem`, `RisoSegmentedControl`, `RisoBanner`, `RisoUndoBar`, `RisoLoadingState` and `RisoEmptyState`. Check the matching tag's SDK requirements. Verify both generated apps from an empty Gradle cache using standard repositories.
4. **Avoid an unnecessary second gate.** Use one small application-level search composition with `RisoTextField` and a confirmation composition with `RisoPickerDialog`. Replace them with `RisoSearchField` and `RisoConfirmationDialog` when those proposed APIs are published and pass the same behavior tests. Neither addition blocks v1. The companion brief, `RISO-IMPLEMENTATION-SPEC.md`, defines the proposed contracts and their tests.

No dynamic dependency versions, automatic fallback to snapshots, `mavenLocal()` or relative `includeBuild` of Riso in generated builds. The template must work on a clean machine. Keep the dependency contract in `docs/UPGRADING.md`.

## 4. Repository structure

Use one `:app` module. Organize by feature so deleting the example is a mechanical operation. Extract another module when a second consumer or a genuine dependency boundary appears.

```text
eink-app-template/
├── .github/
│   ├── workflows/{checks,device,release}.yml
│   ├── dependabot.yml
│   └── pull_request_template.md
├── app/
│   ├── build.gradle.kts
│   ├── proguard-rules.pro
│   └── src/
│       ├── main/
│       │   ├── AndroidManifest.xml
│       │   ├── kotlin/<package>/
│       │   │   ├── MainActivity.kt
│       │   │   ├── App.kt
│       │   │   ├── Home.kt
│       │   │   ├── ui/{AppTheme,AppScaffold,PageInput}.kt
│       │   │   ├── settings/{Settings,SettingsStore,SettingsScreen}.kt
│       │   ├── assets/reading/
│       │   └── res/{drawable,mipmap-anydpi-v26,values,values-night}/
│       ├── debug/kotlin/<package>/diagnostics/
│       ├── release/kotlin/<package>/diagnostics/
│       ├── test/kotlin/<package>/
│       └── androidTest/kotlin/<package>/
├── config/{detekt,semgrep}/
├── docs/{GETTING-STARTED,ARCHITECTURE,EINK-UX,DEVICE-TESTING,RELEASING,UPGRADING}.md
├── docs/recipes/
├── gradle/{libs.versions.toml,wrapper/}
├── scripts/{init-project,verify,install-debug,device-test,check-release}.sh
├── scripts/tests/
├── template/{manifest.json,empty/,tests/}
├── AGENTS.md
├── README.md
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
├── gradlew
└── gradlew.bat
```

- `MainActivity` handles edge-to-edge setup, the Compose host and lifecycle integration. `App` provides the theme and settings route. `Home.kt` is the sole feature entry point. Keep feature types and actions out of the activity and settings.
- `AppScaffold` owns shared screen insets and slots. `PageInput` binds screen state to Riso's key handling. Keep both thin. Expose ordinary Riso components directly to feature code.
- Keep sample-only assets, tests and localized strings in predictable locations, such as `res/values/reading_strings.xml`. The empty overlay supplies a tiny `Home.kt`, welcome resources and an empty-home test. Keep generic settings tests in both profiles.
- The debug source set owns diagnostics. The release counterpart contains only a no-op entry point if needed. Never include debug screens, fixture mutation tools, logs or diagnostic routes in the release manifest.
- `template/` contains generation rules and CI fixtures. Generated apps keep their own build, device and release scripts. Remove generation-only workflows, documentation and tests after initialization.

## 5. First-run experience and initialization

### 5.1 Target commands

After using GitHub's template action and cloning the new repository, a developer should be able to run the following from its root. The angle-bracket serial represents the chosen device from `adb devices -l`.

```sh
./scripts/init-project.sh --name "Field Notes" --package me.example.fieldnotes \
  --sample empty --dry-run
./scripts/init-project.sh --name "Field Notes" --package me.example.fieldnotes \
  --sample empty
./scripts/verify.sh --quick
./scripts/install-debug.sh --serial "<serial>"
```

For desktop-only work, stop after verification and use Android Studio's run configuration or an emulator. A dry run prints the proposed identity, moved paths, sample choice, deleted template files and missing prerequisites without writing anything.

Use a portable shell entry point and a tested Python 3 standard-library implementation for transformations. Document Bash, Python, JDK, Android SDK and ADB prerequisites and the equivalent Gradle tasks for developers who skip the helpers. Make ordinary builds independent of Python.

### 5.2 Identity and safety contract

1. **Preflight.** Locate the root by a tracked marker. Validate the template schema and expected file digests. Refuse conflicting local modifications in managed paths, symlinks escaping the repo, destination collisions and missing source files. Preserve unrelated files, local SDK configuration, IDE state, Git history and remotes.
2. **Validate input.** Require a nonempty display name and a lower-case dotted package with at least two segments. For this tool each segment starts with a letter and continues with ASCII letters, digits or underscores. Reject Java and Kotlin keywords, placeholders, slashes, path traversal and empty segments. Support Unicode names, spaces, apostrophes and ampersands. Escape values for Android resources, XML, Kotlin DSL and Markdown independently. Never execute input as a command.
3. **Plan exact edits.** Use `template/manifest.json` to enumerate source roots, text tokens, profile files and expected output paths. Change namespace, application ID, Kotlin package declarations, imports, test packages, directories, app label, Gradle project name, README examples, artifact names and any custom identifiers. Derive provider authorities and variant-specific actions from the actual application ID. Keep the license and third-party notices intact.
4. **Stage and verify.** Render into a temporary sibling on the same filesystem. Parse changed XML, check path collisions and validate a complete output manifest before changing the working tree. Avoid blind replacement in binary assets, generated files, dependency coordinates or tool caches.
5. **Apply with recovery.** Store an inventory and restorable originals for managed paths. On failure restore the prior contents. On interruption detect the unfinished operation and offer a deterministic resume or rollback before new changes. Keep backups out of version control and never delete unrelated files. Test an injected failure after a move and after a write.
6. **Finish.** Write a small provenance record containing the template version, schema, profile and chosen identity. No machine paths or secrets. Remove generator-only files last. Provide an idempotent check for the same identity and reject attempts to silently retarget an initialized project. A minimal retained launcher may read provenance and print “Already initialized” without keeping the full generator.
7. **Report.** Print the changed files, final IDs for each variant, commands to run and a short personalization checklist for icons, license, privacy, backup policy, app description and signing. Leave commits, pushes, repository creation and publishing to the developer.

### 5.3 Removing the example

Generate the empty profile directly and via sample removal with the same identity in CI. Compare their normalized trees, allowing only documented provenance differences. Build and test both. Keep this as a source-repository operation. It must never clear an installed app's data. A product already distributed to users needs its own data migration decision.

## 6. App shell and interaction rules

### 6.1 Display defaults

- Use `RisoTheme` throughout. Offer System, Paper and Ink choices with a clearly selected setting. Default to System. Keep the launch background, window surface, status and navigation bars consistent with the resolved palette. Show a plain matching surface until settings load. Test cold start for a bright flash in dark mode and record any unavoidable system transition.
- Use a single owner for system bar and IME insets. Preserve reachable touch targets, 48 dp where space allows, and readable wrapped text at a font scale of 2.0. Give every meaningful icon a label. Keep visible state indicators independent of color.
- Default to static transitions, steady text input, page-on-release swipes, visible page controls on overflow and a persistent status area. Avoid automatic scrolling, clocks updated every second, transient toasts as the sole error, continuous animation and app-driven full-screen flashes.
- Use high-contrast adaptive launcher and monochrome icons with a recognizable silhouette at small sizes. Supply an editable source asset, replacement instructions and launcher checks for light and dark backgrounds.
- Do not infer physical size, color support, stylus presence or page keys from the manufacturer. Keep the first release vendor-neutral. Offer hardware paging as a setting with explicit copy about volume keys and an accessible off switch.


### 6.2 Diagnostics for debug builds

Supply a labeled debug-only entry accessible without a secret gesture. Show window size in dp, font scale, resolved theme, layout mode, active input target, visible range, focused control category and the most recent page event. Offer local fixtures for empty content, a long item, RTL, simulated load failure and failed writes. Keep the diagnostics view event-driven with manual reset. No polling, recording entered text, uploading data or writing user content to logs. Verify the release APK cannot reach or include these fixtures.

## 8. Developer workflow and CI

### 8.1 Commands and automation

| Command to implement | Required behavior |
| --- | --- |
| `./scripts/verify.sh --quick` | Check toolchain prerequisites, run local unit tests and assemble debug. Report missing SDK components with a concrete fix. No device needed. |
| `./scripts/verify.sh` | Run quick checks, Android Lint, Detekt, script tests, UI behavior tests available on the host, screenshot validation and release inspection. Run generator checks in the template repo only. |
| `./scripts/install-debug.sh --serial SERIAL` | Validate the selected device, build and install only the debug variant, launch it and report the resolved application ID. Preserve existing debug data. Never uninstall on a signature mismatch. |
| `./scripts/device-test.sh --serial SERIAL` | Verify package isolation, install the sandbox and instrumentation APKs, execute required tests, perform the independent restart check and collect results. |
| `./scripts/check-release.sh` | Assemble the minified unsigned release, inspect the resolved dependency graph and APK, print a concise report and fail on policy violations. |

Use the Gradle wrapper for every build. Make each script work from a path containing spaces. Print the failing step and preserve the underlying exit code. Keep timeouts bounded with useful diagnostics. Put transient results under `build/reports/`. Write script unit tests using temporary directories and a fake ADB command. Avoid tests that call an attached device implicitly.

### 8.2 Pull request gates

1. **Build and static analysis.** Validate the wrapper checksum, set up JDK 21 and the declared Android SDK, compile and run `:app:testDebugUnitTest`, `:app:assembleDebug`, `:app:lintDebug` and `:app:detektMain`. Treat new lint and Detekt findings as failures. Keep exclusions narrow, reasoned and checked in.
2. **Host UI and screenshots.** Exercise configuration, state restoration, list semantics and events in host Compose tests. Add deterministic preview references for the empty shell, settings. Pin fonts, locale, size, time and rendering environment. Review reference updates in the PR.
3. **Template generation.** In separate temporary checkouts generate at least `Field Notes`, `me.example.fieldnotes` with the default profile and `L'été & Ink`, `org.example.paper.reader` with the empty profile. Test both profiles with identical identities for the removal equivalence check. Validate paths, XML, labels, package casing, test runners and variant IDs. Run the generated projects' own checks without invoking the generator recursively.
4. **Negative generator tests.** Try a keyword segment, path traversal, a missing fixture, stale file hash, edited sample, conflicting target and interrupted write. Assert exact preservation or recoverability of original files. Confirm dry-run leaves a byte-identical tree. Test repeated initialization with the same and a different identity.
5. **Release inspection.** Check a clean build of each profile. Scan the runtime graph and merged release manifest. Reject unresolved dependencies, unexpected Play Services, Firebase or ML Kit, sample-only files in the empty profile, debug-only tooling, unintended exported components, unexpected permissions and desktop native libraries. Allow AndroidX and Compose. Verify package, version, launcher, backup policy, shrinking and absence of `debuggable=true`. Do not inherit the Todos-specific Automerge ABI requirement.
6. **Device automation.** Run a compact emulator smoke test on changes to UI, state, generator or build logic. Run both endpoints of the supported API range and a wide window in scheduled and pre-release checks. Include both generated profiles. Preserve an explicit physical acceptance gate for versioned template releases.

Use read-only workflow token permissions by default, pinned action commit SHAs, a dependency update schedule and separate verified publishing jobs. Keep untrusted PRs away from release credentials. Group related Android, Compose and Detekt updates. Add a small reviewed Semgrep configuration only for checks that complement the compiler, Lint and Detekt.

### 8.3 Proposed e-ink rules

Develop these in `hbmartin-detekt-rules` after collecting examples from two apps. Start in reporting mode. Promote a rule to blocking only after testing false positives and documenting a narrowly scoped suppression. The template can ship with a human review checklist until a compatible rules release exists.

| Candidate rule | Flag | Allow and test |
| --- | --- | --- |
| Continuous animation | Known Compose infinite transitions, repeated pulse or shimmer in production UI | Static states, one-shot nonvisual work and fixtures in isolated test code. |
| Indeterminate progress | Known indeterminate progress indicator overloads | An explicit static loading message or determinate state that updates on meaningful events. |
| Animated screen transitions | Known transition APIs with a moving or fading default in a screen host | Instant navigation and documented accessibility exceptions. |
| Repeated UI refresh | A tight repeating delay loop that mutates rendered time or progress without input | Backoff in repositories and user-triggered refresh. Leave advisory if scope cannot be identified reliably. |

Use resolved symbols when possible. Include aliased imports, unrelated same-name functions, shadowing, production and test source sets, and positive and negative fixtures. Avoid banning all coroutines, Compose effects, Material imports or uses of `delay`. Record rule version, configuration path and rationale for each enabled check.

## 9. Device isolation and acceptance

### 9.1 Package identities

Use three mutually exclusive identities. For `me.example.fieldnotes`, release uses the base ID, developer builds use `.debug` and device automation uses `.sandbox`. Instrumentation targets the sandbox and uses its own test ID, normally `.sandbox.test`. A debug suffix selected by `-PisolatedDeviceTest` should **replace** the normal debug suffix. Do not let this property change a release build.

1. Require an explicit, authorized serial and bind every ADB command to it. Check API level, storage availability and installation capability. If multiple devices are attached, target only the supplied device. Reject offline, ambiguous and missing targets.
2. Resolve app ID, instrumentation ID and runner from build outputs and verify the runner's target. Reject a release or ordinary debug ID before installing. Ensure variant authorities, actions and storage names cannot collide. Abort when an existing sandbox or test package is present unless a separate, explicit cleanup operation established ownership.
3. Run a known test inventory per profile. Parse test results, require every expected case to pass and fail on skips, ignored tests, runner crashes, truncation, timeout, missing cases and zero-test runs. Include unit tests of the result parser with malformed and complete fixtures.
4. Do the restart check in two invocations. Seed a bookmark, a removal and a preference. Wait for commit acknowledgments. End the first instrumentation process, force-stop only the verified sandbox, then launch a separate verification run without clearing data. Keep configuration recreation and cold launch as distinct checks.
5. Collect test results, screenshots of synthetic data and limited diagnostic logs. Report exact serial locally, redact it from shared reports and record model, OS, API and build ID. Clean up only packages installed by this invocation. On interruption retain a recoverable run manifest and explain any remaining sandbox packages.

### 9.2 Permanent regression matrix

| ID | Scope | Required evidence |
| --- | --- | --- |
| T01 | Both, host | Theme and page-key preference load, survive recreation and recover after injected read and write failures. |
| T02 | Both, UI | Settings, Back, edge-to-edge, gesture and three-button navigation, large text, RTL and visible keyboard keep actions reachable. |
| T03 | Both, UI | Disabled paging leaves volume keys to the system. At the end of content a key does not unexpectedly switch panes or trigger an action. |
| T09 | Both, device | Recreate mid-edit or with a dialog open. A pending decision never triggers a destructive action. Distinguish restored task state from cold-start preferences. |
| T10 | Empty, package | Open the welcome screen and Settings, then inspect the APK and source tree for absence of sample classes, strings, fixtures and tests. |
| T11 | Both, tooling | Reject a wrong serial, installed sandbox, wrong APK, wrong runner or incomplete test output without changing a normal installation. |
| T12 | Template, generation | Both fresh outputs pass the child build. Sample removal yields the same app as a direct empty initialization. No sibling repositories or signing secrets available. |


## 10. Release, documentation and maintenance

### 10.1 Distribution

- **Template release.** Version the template itself, publish a changelog with toolchain and Riso versions and record which profiles and physical cases passed. Mark the repository as a GitHub template once the first dry run passes. Check a project created via **Use this template** as well as a local source copy.
- **Child app release.** Start with a usable unsigned minified APK and a documented opt-in signing workflow. Require an explicit release trigger, matching version and verified commit. Keep signing material and distribution credentials outside source control. Verify the signed APK, certificate identity, package, version and checksum before distributing it.
- **Secrets.** Build and test without signing secrets. Pass only the verified artifact and its digest to a restricted signing job. Disable shared writable caches there. Leave publication off in newly generated repositories. A missing signing configuration must not fail normal pull requests.
- **Upgrades.** Generated apps are independent. Publish concise migration notes for target SDK, Riso, settings schemas, release checks and rule changes. Let projects adopt selected updates through reviewed patches. Never overwrite application code by rerunning the generator.

## 11. Implementation sequence

Land each work package with its checks. Keep the default branch buildable after every step. The external dependency in step 5 does not block steps 1–4. Introduce the sample directory and a static fixture in step 2 so step 3 can already exercise removal.

| Step | Deliverable | Depends on | Acceptance gate |
| --- | --- | --- | --- |
| 1 | Bootstrap one app, wrapper, catalog, theme, static welcome screen and CI | Published Riso baseline | Clean checkout assembles debug and minified release on JDK 21. No sibling paths, services or secrets. |
| 2 | Settings, state ownership, adaptive shell, debug diagnostics and empty profile | 1 | Launch, Back, rotation, theme and failure tests work on compact and wide screens. |
| 3 | Initializer, empty overlay, sample boundary and child CI | 2 | Both identity fixtures build. Dry run, path safety, repeat runs, rollback and profile removal pass. |

### Before calling v1 complete

- [ ] Rehearse both profiles from new checkouts and record setup time, first build time and first launch time separately.
- [ ] Verify a clean cache resolves every pinned dependency. Confirm the release README names only published Riso APIs.
- [ ] Run both child CI configurations and all applicable T01–T12 checks. Inspect actual release APKs.
- [ ] Use the generated app offline on the BOOX, record physical observations and explain any untested hardware.
- [ ] Replace the sample with a tiny unrelated feature in a disposable generated project. Document any remaining coupling and remove it before release.
- [ ] Confirm the generated repository contains no template-only workflows, old app IDs, private credentials, machine-specific paths or inherited signing configuration.

The first useful milestone is a buildable empty app with correct e-ink defaults. The release milestone is a tested template that developers can copy, simplify and maintain independently.
