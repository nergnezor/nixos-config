#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
: "${TOOLS:?Set TOOLS to the directory containing jdk, android.jar, json.jar and r8.jar}"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
"$TOOLS/jdk/bin/javac" --release 8 -cp "$TOOLS/android.jar:$TOOLS/json.jar" -d "$out" JellyWake.java TestWake.java
"$TOOLS/jdk/bin/java" -ea -cp "$out:$TOOLS/json.jar:$TOOLS/android.jar" TestWake
"$TOOLS/jdk/bin/java" -Xmx384m -cp "$TOOLS/r8.jar" com.android.tools.r8.D8 --min-api 34 --lib "$TOOLS/android.jar" --output "$out/wake.zip" "$out"/JellyWake*.class
install -m 400 "$out/wake.zip" "$TOOLS/wake.zip.new"
mv "$TOOLS/wake.zip.new" "$TOOLS/wake.zip"
