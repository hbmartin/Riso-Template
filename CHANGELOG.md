# Changes to the template

Generated apps record the template version in `.riso.json`. The newest heading here is the current version.

## 0.3.0

- Generated apps now open an offline Items list with a name and description editor, adaptive panes and Settings. A shared editor keeps drafts, asks before leaving and handles requests to open a record.
- The editor stays above the soft keyboard. Name and Description stop at 200 and 10,000 characters. A new record gets a random ID with its draft, so two windows cannot overwrite each other's new items and saving a draft twice stores it once. Settings can always be left, also while the unsaved changes prompt waits.
- Setup deletes its own scripts when it finishes. Apps created with an earlier version can delete `scripts/init-project.sh` and `scripts/init_project.py`. `./scripts/verify.sh` no longer runs `scripts/test-template.sh --build`. Run it directly in the template.
- Setup records the Items profile. Remove `--sample empty` from old commands. Existing app records and Settings keys stay unchanged.
- Generated projects include first-feature guidance and a later onboarding review. The template tests replace Items with a checklist in a disposable generated project.
- Host checks support JDK 21 discovery, summary output, optional parallel tests and per-test time limits. The preview checks use a small measured tolerance. Custom Detekt rules inherit their published options with documented exceptions.
- Run the ordered device tests with `./scripts/emulator-test.sh` or install named debug copies with `./scripts/install-debug.sh --serial SERIAL --copy NAME`.
- An interrupted `./scripts/emulator-test.sh` waits for the tests to uninstall and removes its own install record. The scripts ask a `java` launcher on `PATH` for its JDK, and `--summary` ends a failed run with the last lines it had hidden.
- Setup stops instead of deleting notes written inside the `AGENTS.md` setup block, and titles that file with the app name.
- Agents draft upstream issues and file them only after the user approves.

## 0.2.0

- The quick check runs Detekt before the tests. Detekt also covers the unit, device and screenshot tests.
- `config/release-policy.json` lists the permissions and exported components a release may have. Apps no longer edit `scripts/android.py` to add one. Move any entries you added there.
- `config/android-sdk-packages.txt` lists the Android SDK packages for CI and the scripts. `scripts/setup-machine.sh` installs them on Linux.
- Gradle waits longer when Maven Central answers HTTP 429 and accepts a `mavenCentralMirror` property.
- Riso Compose 0.6.0, DataStore 1.3.0 and hbmartin's Detekt rules 2.0.0-beta.3 with its nine new rules.
- `AGENTS.md` and the development guide cover formatting, version checks, the Riso Compose sources, long lists, wide panes and other ways into the app.

## 0.1.0

The first template. Every commit before 0.2.0 recorded this version.
