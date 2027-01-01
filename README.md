# Riso Template

Create a standalone offline Android app with [Riso Compose](https://github.com/hbmartin/Riso-Compose). Use **Use this template**, clone your new repository and run these commands from its root.

```sh
./scripts/init-project.sh --name "Field Notes" --package me.example.fieldnotes --dry-run
./scripts/init-project.sh --name "Field Notes" --package me.example.fieldnotes
```

Choose a unique package based on a domain you control. Use at least two segments. The first accepts lowercase ASCII letters only. Each later segment starts with a lowercase letter and may also contain digits. Every new app starts with Items and Settings. Remove `--sample empty` from older commands. Both preview and setup reject the retired option before writing files.

The preview reports paths and app IDs without writing. The initializer preserves compatible edits and refuses conflicts. Setup runs once and then deletes its own scripts, their tests and the template workflow. The host tool tests in `scripts/tests` stay. It leaves Git history, remotes, signing and publication under your control.

If initialization stops with a `.riso-init` directory, run `./scripts/init-project.sh --rollback` before trying again. Rollback checks all changed files and required backups first. If the interruption happened before any planned changes, cleanup preserves subsequent edits. If rollback reports a conflict, preserve your edits and the recovery directory before resolving it. Once the initializer renames the journal into an ignored `.riso-stage-*` directory, the operation is complete. Delete `scripts/init-project.sh` and `scripts/init_project.py` if an interruption after that point leaves them behind.

**Template maintainers** should describe changes under the newest version in `CHANGELOG.md`, or under a new version once that one is tagged. Review changes to files managed by initialization, run `python3 -B scripts/record-template.py` and inspect the inventory diff. Run `scripts/test-template.sh --build` to build both generated projects and replace Items with a tested checklist in a temporary directory. `./scripts/verify.sh` does not run it. Never initialize the source checkout itself.
<!-- end template -->

## Run locally

Install JDK 21 and the Android SDK packages in `config/android-sdk-packages.txt`. Set `ANDROID_HOME`. The scripts locate JDK 21 automatically. Choose it in Android Studio or set `JAVA_HOME` for direct Gradle commands. On a bare Linux machine, `./scripts/setup-machine.sh` [installs the packages](docs/DEVELOPMENT.md#prepare-a-machine). Use Bash and Python 3.10+ for the helper scripts. Android Studio and ordinary Gradle builds work without Python. The first build downloads dependencies. The app works offline.

```sh
./scripts/verify.sh --quick
# Optional with an installed emulator and system image
./scripts/emulator-test.sh
adb devices -l
./scripts/install-debug.sh --serial SERIAL
```

Open the root directory in Android Studio or run `./gradlew :app:assembleDebug`. Choose **Add item**, enter a name and description, save and reopen it. Your items stay on this device. Follow the [first feature guide](docs/DEVELOPMENT.md#add-the-first-feature) to replace the example. Use Settings to change theme or paging. Diagnostics appears only in debug builds.

- [Build, test and customize](docs/DEVELOPMENT.md)
- [E-ink behavior and device checks](docs/DEVICE-TESTING.md)
- [Sign and publish to GitHub Releases](docs/RELEASING.md)
- [License](LICENSE.txt)

Review the icon, backup policy, description, privacy choices and license before distribution. Publishing starts disabled.
