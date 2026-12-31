# Publishing an Android release

Ordinary builds need no release key. GitHub Releases is the only publication destination. Signing locally creates files in `build/signed/`. Uploading them requires an explicit `--publish` request or an enabled, manually dispatched release workflow.

## Before the first release

Choose a permanent application ID, update the launcher icon, review the license and backup exclusions, and check operation offline. Pick one Android signing key for the lifetime of the app. Use the same certificate for local and automated releases so Android can install updates over existing data.

If you already have a release keystore, use that one. To make a new key, use Android Studio's **Generate Signed Bundle / APK** dialog or run the following command with a private path outside the repository. Enter passwords at the prompts.

```sh
keytool -genkeypair -keystore "$HOME/keys/app-release.p12" -storetype PKCS12 \
  -alias release -keyalg RSA -keysize 4096 -validity 10000
keytool -list -v -keystore "$HOME/keys/app-release.p12" -alias release
```

Create the private directory first. Record the alias and the certificate's SHA-256 fingerprint independently. Store encrypted backup copies and recovery instructions separately from the passwords. Test restoring a copy and checking the fingerprint before publishing. A lost key can prevent updates to existing installations. If the key might be compromised, stop publishing and review [Android signing and upgrade options](https://developer.android.com/studio/publish/app-signing) before changing it.

## Verify a version

1. Raise `versionCode` above the last published value and set `versionName` in `app/build.gradle.kts`. Keep the package, namespace and version declarations as single literal assignments so the inspection scripts can read them. The tag must be `v` followed by the version name.
2. Commit and review the intended changes. Run `./scripts/verify.sh` and the [device checks](DEVICE-TESTING.md). Inspect the changes to the release graph in `build/reports/release-dependencies.txt` and retain the R8 mapping in `app/build/outputs/mapping/release/` privately for crash reports.
3. Tag the reviewed commit, for example `git tag -a v0.1.0 -m "Release 0.1.0"`. Push the reviewed commit and tag to the intended GitHub repository before publishing. Check the tag's CI and emulator results. Do not move a published tag.
4. From a clean checkout of the tag run `./scripts/check-release.sh`. It builds the unsigned minified APK, checks the packaged manifest, permissions, launcher, exported components, backup flag, version, R8 output, debug markers and resolved runtime dependencies. When the checkout is clean, `build/reports/checked-apk.txt` records the commit and unsigned APK digest.

Verification and signing check for untracked files even if your Git configuration hides them. They also look for ignored Gradle scripts and files under `src/`, including inside ignored repositories and linked worktrees. A checkout with only notes is fine, but a directory link in it that leads outside the project blocks signing because the check does not follow links. If a module named `build` or `output` is hidden, [add a module exception](DEVELOPMENT.md#maintain-a-generated-project) and commit its sources and build script before tagging.

For projects with a tracked `build.gradle` or `build.gradle.kts`, the check treats `build/kotlin-dsl/plugins-blocks/` and generated sources under `build/<generator>/…/src/` as output. Direct `build/src/` files and `build/build.gradle.kts` still count as inputs. So do hidden files in a `build/<module>/` directory that has committed files. The check skips `.DS_Store` and the initializer's root `.riso-stage-*` directories. Keep custom source directories and other build inputs in version control.

`config/release-policy.json` lists the permissions the release may request and the components other apps may reach, each with a reason. The starter allows the launcher, AndroidX's DUMP-protected profile receiver and the package-specific AndroidX receiver permission. The check fails on anything missing from the list, on a component without the permission its entry names, and on entries the release no longer needs. Review a policy change as closely as the code that needs it.

## Sign locally

In a separate shell after verification, set `KEYSTORE_FILE` to the absolute path of the external keystore, `KEY_ALIAS` to its alias and `SIGNER_SHA256` to the expected certificate fingerprint. Supply `KEYSTORE_PASSWORD` and `KEY_PASSWORD` through a password manager or a hidden prompt. Use the store password for both if the keystore uses one password. Avoid printing the values, storing them in shell history or passing them to Gradle.

```sh
./scripts/sign-release.sh --tag v0.1.0
(cd build/signed && shasum -a 256 -c *.sha256)
```

The script checks the clean commit, local tag, version, checked input digest and app identity. It signs a temporary copy with `apksigner`, verifies the certificate and metadata, then writes `PACKAGE-VERSION.apk` and its `.sha256` file. Test an in-place update on a dedicated device. To create the release, confirm the repository with `gh repo view`, authenticate GitHub CLI and run

```sh
./scripts/sign-release.sh --tag v0.1.0 --publish
unset KEYSTORE_PASSWORD KEY_PASSWORD KEYSTORE_FILE KEY_ALIAS SIGNER_SHA256
```

The publisher checks the GitHub tag commit again. A run without `--publish` never uploads anything.

## Enable automated signing

1. Review `.github/workflows/release.yml` and the signing scripts. Protect version tags and restrict who may create them. Configure a GitHub [deployment environment](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments) named `signing` with required reviewers and deployment restricted to reviewed `v*` tags. Keep publishing disabled if those protections are unavailable.
2. In **that environment** add the secrets `KEYSTORE_BASE64`, `KEY_ALIAS`, `KEYSTORE_PASSWORD` and `KEY_PASSWORD`. Encode the same keystore as a single base64 value and transfer it directly to the secret store. Base64 is reversible. Never commit it or print it in CI. Add the environment variable `SIGNER_SHA256` with the independently recorded certificate fingerprint.
3. Set the repository Actions variable `ENABLE_RELEASES` to `true`. Ensure the workflow is on the default branch and the reviewed tag. Once checks pass, explicitly request publication with matching ref and input, for example

```sh
gh workflow run release.yml --ref v0.1.0 -f tag=v0.1.0
```

4. Review the exact tagged commit and the build result before approving the environment. Approval authorizes signing **and publication**. The build job has no key. The isolated signing job takes the unsigned APK and its SHA-256 from that build, runs no Gradle tasks, verifies the signature and removes the temporary keystore. Only the final publication job has repository write access. It checks the signed checksum and remote tag commit before creating the GitHub release.

Before switching modes, rehearse a local release and a higher-version automated update in a test repository. Install the earlier APK on a dedicated device, choose Ink, update with `adb -s SERIAL install -r PATH_TO_NEW_APK`, and check that Ink remains selected. A signing mismatch must stop release. Never resolve it by asking users to remove the existing installation. Disable future workflow releases by removing `ENABLE_RELEASES`.
