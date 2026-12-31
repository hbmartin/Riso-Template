#!/usr/bin/env bash
# Install the Android SDK packages in config/android-sdk-packages.txt on Linux.
set -euo pipefail
cd "$(dirname "$0")/.."

archive=commandlinetools-linux-17093898_latest.zip
checksum=c71a5ad028f8cd0ed744b0876beb0007f93d082a7ba3e215685bb2b6420da9d3

fail() {
    echo "$1" >&2
    exit 1
}

# Look in the same variables, in the same order, as scripts/android.py.
variable=ANDROID_HOME
[[ ${ANDROID_HOME:-} ]] || variable=ANDROID_SDK_ROOT
configured=${!variable:-}
sdk=${configured:-$HOME/Android/Sdk}
accept=
while (($#)); do
    case $1 in
        --sdk)
            sdk=${2:?Give --sdk a directory}
            shift
            ;;
        --accept-licenses) accept=1 ;;
        *) fail "Usage: $0 --accept-licenses [--sdk DIRECTORY]" ;;
    esac
    shift
done

[[ $(uname -sm) == 'Linux x86_64' ]] || fail 'This script supports x86-64 Linux. On other systems, use SDK Manager in Android Studio.'
for command in curl python3 sha256sum; do
    command -v "$command" >/dev/null || fail "Install $command first."
done
# This version of sdkmanager installs packages without asking about their licenses.
[[ $accept ]] || fail 'Review the licenses at https://developer.android.com/studio/terms, then run this again with --accept-licenses.'
java=${JAVA_HOME:+$JAVA_HOME/bin/}java
[[ $("$java" -version 2>&1) =~ version\ \"21[.\"] ]] || fail 'Install JDK 21 and point JAVA_HOME or PATH to it.'

mkdir -p "$sdk"
sdk=$(cd "$sdk" && pwd)
tools=$sdk/cmdline-tools/latest
if [[ ! -x $tools/bin/sdkmanager ]]; then
    [[ ! -e $tools ]] || fail "$tools has no sdkmanager. Move it away and run this again."
    download=$(mktemp -d "$sdk/.setup-XXXXXX")
    trap 'rm -rf "$download"' EXIT
    curl --fail --location --silent --show-error --retry 4 --output "$download/$archive" \
        "https://dl.google.com/android/repository/$archive"
    echo "$checksum  $download/$archive" | sha256sum --check --quiet
    python3 -m zipfile -e "$download/$archive" "$download"
    # Python's extractor drops the executable bit.
    chmod +x "$download"/cmdline-tools/bin/*
    mkdir -p "$sdk/cmdline-tools"
    mv "$download/cmdline-tools" "$tools"
fi

mapfile -t packages < config/android-sdk-packages.txt
"$tools/bin/sdkmanager" --sdk_root="$sdk" "${packages[@]}" >/dev/null
for package in "${packages[@]}"; do
    [[ -d $sdk/${package//;//} ]] || fail "Could not install $package."
done

echo "Installed ${packages[*]} in $sdk."
if [[ ! $configured -ef $sdk ]]; then
    if [[ -e local.properties ]]; then
        echo 'local.properties already exists. Check that its sdk.dir is this directory.'
    else
        printf 'sdk.dir=%s\n' "$sdk" > local.properties
        echo 'Set sdk.dir in local.properties.'
    fi
    [[ ! $configured ]] || echo "$variable is $configured. Unset it or point it here before building."
fi
echo 'Next, run ./scripts/verify.sh --quick. If Maven Central answers HTTP 429, see docs/DEVELOPMENT.md.'
