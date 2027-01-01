# Riso Template

<!-- begin template setup -->

## Set up a new app

- Initialize only a checkout generated from the template. Keep the `hbmartin/Riso-Template` source checkout available for template maintenance. If `.riso.json` exists, use the existing app identity and skip initialization. If `.riso-init` exists, follow the [README recovery instructions](README.md) before retrying.
- Use the app name and package the user provided. Ask for any missing identity value before initializing. Use a unique package based on a domain the user controls. From the repository root, set `app_name` and `app_package` to those values and run the preview first. Apply the setup only if the preview succeeds and shows the intended identity.

  ```sh
  ./scripts/init-project.sh --name "$app_name" --package "$app_package" --dry-run
  ./scripts/init-project.sh --name "$app_name" --package "$app_package"
  ```

- Run `./scripts/verify.sh --quick` after initialization.

<!-- end template setup -->

## Understand the feature

Interview the user before implementing a new feature or a meaningful change to how the app works. Ask one focused product question at a time and wait for their answer. Build on what they already told you. Find out who will use the feature, what they want to accomplish, what should happen as they use it, and how they will know it works. Focus on choices that affect the user's experience.

Use plain language and handle implementation decisions yourself. Ask technical questions only when the user has indicated both that they want to discuss the implementation and that they have the technical background to do so. Summarize the agreed behavior before coding.

When starting the first real feature, help the user adapt or replace Items. Keep the shared editing, navigation and paging behavior where it fits. Add tests and previews for the new behavior. Show the user how to try it.

## Review the app after its first working feature

Wait until the user can try their own feature. The starter, setup and a successful build alone do not trigger onboarding. Review these topics separately from the feature interview. Check existing project decisions first, skip settled topics and ask one focused question at a time. Wait for the answer before continuing.

- Identify the audience and what the README should help them do.
- Confirm the app name, icon and other branding.
- Describe data storage, privacy, backup, deletion and any permissions.
- Confirm the license and any attribution obligations before changing licensing files.
- Choose supported languages and decide which translations and RTL checks are needed.

Record agreed decisions in the appropriate project documentation. Leave deferred decisions explicit.

## Check for dependency updates

At the start of every substantial task, check for newer published versions of Riso Compose, Detekt, and hbmartin's Detekt rules. Compare the `riso`, `detekt`, and `hbmartinRules` pins in `gradle/libs.versions.toml` with upstream releases. Check the relevant prerelease track when a prerelease is pinned. [Riso Compose releases](https://github.com/hbmartin/Riso-Compose/releases), [Detekt releases](https://github.com/detekt/detekt/releases), [hbmartin's Detekt rules releases](https://github.com/hbmartin/hbmartin-detekt-rules/releases).

Use `./gradlew dependencyUpdates` when you need to confirm what Gradle can resolve. The task filters some prereleases, so use upstream release notes to check those versions. If you cannot read the GitHub release pages, take the newest versions from Maven Central's `maven-metadata.xml` files, for example `https://repo1.maven.org/maven2/me/haroldmartin/riso-compose/maven-metadata.xml`, and say that you did not read the release notes. Retry after a short wait if Maven Central answers HTTP 429. Mirrors can lag behind Maven Central, so do not take versions from them. Report newer versions, compatibility details that affect the task, and any check you could not complete. Update the pins when dependency upgrades are part of the task.

## Develop and verify

- Follow the existing Kotlin and Compose patterns. Hoist state to its owner, pass immutable state and action callbacks to screens, and collect observable state with lifecycle awareness. Keep user-facing strings in resources.
- Look up Riso Compose components and parameters in the published sources before writing your own. Download `riso-compose-VERSION-sources.jar` for the pinned version from `https://repo1.maven.org/maven2/me/haroldmartin/riso-compose/VERSION/`.
- Use `RisoTheme` and let `RisoScaffold` handle insets, pane scrolling and paging. Check focus, hardware paging, large text and RTL when changing relevant UI. Favor static content and avoid polling, continuous animation and other unnecessary redraws on e-ink.
- Preserve offline operation and app-private storage. Keep persisted DataStore keys and values compatible or migrate them. Put diagnostics and synthetic data in the debug source set.
- Before adding a widget, notification, receiver, service or permission, read [how other apps open this one](docs/DEVELOPMENT.md#open-the-app-from-a-widget-notification-or-other-app). Keep components closed to other apps. Record exceptions in `config/release-policy.json` with a reason and tell the user about them. Do not loosen the release check in `scripts/android.py`.
- Follow the [development guide](docs/DEVELOPMENT.md) for JDK 21, Android SDK packages and environment setup. Use the checked-in Gradle wrapper. After Android code changes, run `./gradlew :app:detektDebug --auto-correct :app:detektDebugUnitTest --auto-correct` to fix formatting and review what it changed. Then run `./scripts/verify.sh --quick`, which starts with Detekt.
- Match checks to the change. Run `./gradlew :app:lintDebug :app:detektMain :app:detektDebugUnitTest` for static analysis and `./gradlew :app:validateDebugScreenshotTest` for preview comparisons. Review intentional screenshot changes. Use `./scripts/verify.sh` for full local verification and the [device testing guide](docs/DEVICE-TESTING.md) for checks that need a device or emulator. Report what ran and any checks that were blocked.

## Report upstream bugs

Draft an issue as part of the current task for each new, qualifying upstream defect. The upstream trackers are public. Show the user the complete title and body and name the repository, then file only after they approve that draft. Keep working on the app while you wait or if filing is blocked.

1. Attribute the defect. Send Riso Compose bugs to [hbmartin/Riso-Compose](https://github.com/hbmartin/Riso-Compose/issues) and bugs in `HbmartinRuleSet` to [hbmartin/hbmartin-detekt-rules](https://github.com/hbmartin/hbmartin-detekt-rules/issues). Check the Detekt rule set before filing. Address valid lint findings and app-specific failures in the app.
2. File reproducible defects and likely upstream bugs with concrete evidence that points to the dependency. For a likely bug, state what you observed and what you could not reproduce or verify. Keep suspicions without concrete evidence in the task summary.
3. Search open and closed issues in the upstream repository. Share the existing issue URL if it covers the same defect. Otherwise, once the user approves the draft, use the GitHub integration or authenticated `gh` to open one issue in that repository. If a submission has an uncertain result, check the tracker before retrying.
4. Include the affected dependency and tool versions, expected and actual behavior, and minimal steps, synthetic code or sanitized evidence. Keep private source, credentials and app or user data out of the public issue. Share the new issue URL in the task summary. If the user has not approved the draft or GitHub access blocks filing, include the public-safe draft and the tracker link instead.
