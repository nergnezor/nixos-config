#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
export PATH="$ANDROID_HOME/build-tools/35.0.0:$PATH"
jar="$ANDROID_HOME/platforms/android-34/android.jar"
keys="${MEDIER_KEYS:-$HOME/.local/share/rog-immich-test/arr/mobile}"
dest="${1:-$HOME/Downloads/Medier.apk}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/out"
aapt package -f -m -J "$tmp" -M AndroidManifest.xml -A assets -S res -I "$jar" -F "$tmp/temp.apk"
javac --release 11 -classpath "$jar" -d "$tmp/out" Main.java Widget.java Power.java Poll.java Target.java "$tmp/se/nerg/medier/R.java"
d8 --min-api 28 --lib "$jar" --output "$tmp" "$tmp"/out/se/nerg/medier/*.class
(cd "$tmp" && aapt add temp.apk classes.dex)
apksigner sign --ks "$keys/local.p12" --ks-pass "file:$keys/pw" --out "$dest" "$tmp/temp.apk"
apksigner verify "$dest"
