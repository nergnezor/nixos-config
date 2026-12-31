#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK directory}"
export PATH="$ANDROID_HOME/build-tools/35.0.0:$PATH"
jar="$ANDROID_HOME/platforms/android-34/android.jar"
keys="${XDG_DATA_HOME:-$HOME/.local/share}/rog6-backups/signing/roghem"
dest="${1:-$HOME/Downloads/ROG-Hem.apk}"
work=$(mktemp -d)
mkdir -p "$keys" "$work/classes"
if [[ ! -e "$keys/home.p12" ]]; then
    openssl rand -hex 24 > "$keys/pw"
    keytool -genkeypair -keystore "$keys/home.p12" -alias home -storepass:file "$keys/pw" -keyalg RSA -keysize 3072 -validity 3650 -dname "CN=ROG Hem"
fi
javac --release 11 -classpath "$jar" -d "$work/classes" *.java
d8 --min-api 33 --lib "$jar" --output "$work" "$work"/classes/se/nerg/roghem/*.class
aapt package -f -A assets -M AndroidManifest.xml -I "$jar" -F "$work/app.apk"
(cd "$work" && aapt add app.apk classes.dex)
apksigner sign --ks "$keys/home.p12" --ks-pass "file:$keys/pw" --out "$dest" "$work/app.apk"
apksigner verify "$dest"
