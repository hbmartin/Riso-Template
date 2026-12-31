# Changes to the template

Generated apps record the template version in `.riso.json`. The newest heading here is the current version.

## 0.2.0

- The quick check runs Detekt before the tests. Detekt also covers the unit, device and screenshot tests.
- `config/release-policy.json` lists the permissions and exported components a release may have. Apps no longer edit `scripts/android.py` to add one. Move any entries you added there.
- `config/android-sdk-packages.txt` lists the Android SDK packages for CI and the scripts. `scripts/setup-machine.sh` installs them on Linux.
- Gradle waits longer when Maven Central answers HTTP 429 and accepts a `mavenCentralMirror` property.
- Riso Compose 0.6.0, DataStore 1.3.0 and hbmartin's Detekt rules 2.0.0-beta.3 with its nine new rules.
- `AGENTS.md` and the development guide cover formatting, version checks, the Riso Compose sources, long lists, wide panes and other ways into the app.

## 0.1.0

The first template. Every commit before 0.2.0 recorded this version.
