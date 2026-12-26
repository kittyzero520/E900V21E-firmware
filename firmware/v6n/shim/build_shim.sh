#!/usr/bin/env bash
# Rebuild IcntvHomeShim.apk from Java + AndroidManifest sources (macOS / Linux with Android SDK build-tools).
# Requires: ANDROID_HOME (or defaults to ~/Library/Android/sdk), build-tools 33.0.2, platforms/android-30.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SDK="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
BT="$SDK/build-tools/33.0.2"
JAR="$SDK/platforms/android-30/android.jar"

WORK="$HERE/build_out"
rm -rf "$WORK" "$HERE/IcntvHomeShim.apk"
mkdir -p "$WORK/classes"

javac -encoding UTF-8 -source 8 -target 8 -bootclasspath "$JAR" \
  -d "$WORK/classes" "$HERE/src/tv/icntv/ott/icntv.java"
"$BT/d8" --lib "$JAR" --min-api 21 --output "$WORK" $(find "$WORK/classes" -name '*.class')

"$BT/aapt2" link -o "$WORK/unsigned.apk" \
  -I "$JAR" --manifest "$HERE/AndroidManifest.xml"
(cd "$WORK" && zip -X -q unsigned.apk classes.dex)

"$BT/zipalign" -f 4 "$WORK/unsigned.apk" "$WORK/aligned.apk"

# Keystore alias/password: inspect/create with keytool if needed (alias default 'shim', password 'android')
ALIAS="$(keytool -list -keystore "$HERE/shim.keystore" -storepass android 2>/dev/null | awk -F, '/PrivateKeyEntry|trustedCertEntry|Entry/ {gsub(/^[ \t]+/,"",$1); print $1; exit}')"
"$BT/apksigner" sign --ks "$HERE/shim.keystore" --ks-pass pass:android \
  --ks-key-alias "$ALIAS" --key-pass pass:android \
  --out "$HERE/IcntvHomeShim.apk" "$WORK/aligned.apk"
"$BT/apksigner" verify --print-certs "$HERE/IcntvHomeShim.apk"
rm -f "$HERE/IcntvHomeShim.apk.idsig"
