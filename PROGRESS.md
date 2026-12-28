# Riso Template progress

## Scope after the implementation interview

The approved scope supersedes the earlier offline-development limit and the sample/profile portions of [the original plan](PLAN-EINK-APP-TEMPLATE.md). The template ships a single empty application. Development can download tools and dependencies. The app runs offline.

Every generated project retains its Android checks, screenshot references, device tests, CI, Dependabot, documentation and opt-in GitHub Releases workflow. The initializer removes template-only files. Self-hosted F-Droid support is deferred to [repository generation](https://github.com/hbmartin/Riso-Template/issues/1) and [hosting](https://github.com/hbmartin/Riso-Template/issues/2).

## Implemented for 0.1.0

- JDK 21, checksummed Gradle 9.9.4, AGP 9.5.3, Compose compiler 2.5.0, Compose BOM 2026.12.00 and published Riso Compose 0.4.0. Compile SDK 37.1, target 37, minimum 29.
- A replaceable Home, persisted System/Paper/Ink and hardware paging settings, Riso touch paging and a debug-only diagnostics screen. Hardware paging starts on. Preferences DataStore 1.1.7 keeps the last committed selection on write errors.
- A Python standard-library initializer with a shell entry point, dry run, compatible edit preservation, preflight checks, recoverable transaction, provenance record and repeat-run identity check.
- Host UI tests, Lint, Detekt, three preview comparisons and separate release, debug and sandbox identities. The device runner verifies two independent instrumentation runs and removes its own packages.
- Unsigned minified APK inspection, local signing and manually dispatched GitHub signing and publication. Signing and publishing are disabled by default in CI.

## Local evidence

- Full verification passed for the template, Field Notes and `L'été & Ink`. The source suite now includes 38 Python tests, 13 host Compose tests, three preview comparisons, Lint, Detekt and release inspection. Field Notes also rebuilt and passed host tests after replacing Home's welcome content. ShellCheck and actionlint passed.
- Regression tests cover interruptions before and after initialization, Git hook isolation, source packages and module build outputs, hidden untracked release inputs, backup domains, dependency lint policy, keyboard focus and queued edits during slow saves, ADB startup and sandbox recovery on filesystems without hard links. Generation exercises both a checkout SDK setting and a symlinked SDK.
- The toolchain and dependencies resolved with an isolated Gradle cache. The first dependency report took 2 min 38 s. This excludes SDK installation and is not a full cold-start benchmark.
- On a prepared machine, cloning a local source snapshot, initializing Field Notes, running quick checks and launching on an already booted API 37 emulator took 8 seconds. The APK label for `L'été & Ink` retained both accents, the apostrophe and the ampersand.
- The sandbox restart test passed on API 29 and 37 phones, an API 37 wide emulator with doubled text and a BOOX Note Air4 C running Android 13. The BOOX automatically disabled fresh installs. The opt-in `--enable-sandbox` path allowed the temporary packages to run and both were removed afterward.
- A disposable key signed Field Notes 1.0 locally. A 1.1 build signed through the verified-artifact path installed over it on API 37 and retained Ink across a cold launch. Negative checks rejected a wrong certificate and unsigned checksum. No production keys or live releases were used.
- Android's screenshot test plugin misreads non-ASCII checkout paths. See [Development](docs/DEVELOPMENT.md). Both template fixtures use checkout paths containing spaces.

## Before a public template release

1. Run `./scripts/verify.sh` after reviewing and refreshing the template inventory. It includes both disposable generated apps. Confirm the remote workflows and a new repository created through **Use this template** once the template source is published.
2. Complete the [physical checklist](docs/DEVICE-TESTING.md) for offline use, ghosting, splash contrast with overrides, hardware inputs and touch. Automated BOOX checks cannot judge the physical panel.
3. Rehearse protected signing and publication in a test repository. Record the supported SDK and Riso versions, physical results and upgrade notes with each release.
