#!/usr/bin/env bash
# V6 component builder: halshims.jar (v6) + Op46b1MotorHelper.apk (v6)
# Uses only read-only toolchain files from /mnt/build/avium17 and the release key to sign.
set -euo pipefail
N=/mnt/build/cos17_prep/v6
V5=/mnt/build/cos17_prep/v5
AV=/mnt/build/avium17
SRC=$N/src
OUT=$N/out
mkdir -p "$OUT"

JAVAC=$AV/prebuilts/jdk/jdk21/linux-x86/bin/javac
JAVA=$AV/prebuilts/jdk/jdk21/linux-x86/bin/java
JAR=$AV/prebuilts/jdk/jdk21/linux-x86/bin/jar
D8=$AV/out/host/linux-x86/bin/d8
AAPT2=$AV/out/host/linux-x86/bin/aapt2
ZIPALIGN=$AV/out/host/linux-x86/bin/zipalign
ANDROID_JAR=$AV/prebuilts/sdk/36/public/android.jar
SIGNAPK=$AV/out/host/linux-x86/framework/signapk.jar
RELCERT=<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>
RELPK8=<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>
SIGLIBPATH=$AV/out/host/linux-x86/lib64

# ---------- 1) halshims.jar ----------
echo "== [1] building halshims.jar"
H=$SRC/halshims
rm -rf "$H/classes" "$H/dex"
mkdir -p "$H/classes" "$H/dex"
find "$H/op46b1" -name '*.java' > "$H/sources.txt"
"$JAVAC" -encoding UTF-8 -source 8 -target 8 -bootclasspath "$ANDROID_JAR" -cp "$ANDROID_JAR" \
    -d "$H/classes" @"$H/sources.txt" 2>&1 | grep -v 'bootstrap class path\|source value 11\|target value 11\|deprecat' || true
find "$H/classes" -name '*.class' > "$H/classes.txt"
"$D8" --min-api 34 --lib "$ANDROID_JAR" --output "$H/dex" $(cat "$H/classes.txt")
rm -f "$OUT/halshims.jar"
"$JAR" cf "$OUT/halshims.jar" -C "$H/dex" classes.dex
echo "halshims.jar: $(stat -c %s "$OUT/halshims.jar") bytes; dex classes: $(ls "$H/classes/op46b1/hal" | tr '\n' ' ')"

# ---------- 2) Op46b1MotorHelper.apk ----------
echo "== [2] building Op46b1MotorHelper.apk"
M=$SRC/motor
rm -rf "$M/classes" "$M/dex" "$M/build"
mkdir -p "$M/classes" "$M/dex" "$M/build"
find "$M/src" -name '*.java' > "$M/sources.txt"
"$JAVAC" -encoding UTF-8 -source 8 -target 8 -bootclasspath "$ANDROID_JAR" -cp "$ANDROID_JAR" \
    -d "$M/classes" @"$M/sources.txt" 2>&1 | grep -v 'bootstrap class path\|source value 11\|target value 11\|deprecat' || true
find "$M/classes" -name '*.class' > "$M/classes.txt"
"$D8" --min-api 34 --lib "$ANDROID_JAR" --output "$M/dex" $(cat "$M/classes.txt")
"$AAPT2" compile --dir "$M/res" -o "$M/build/res.zip"
"$AAPT2" link -I "$ANDROID_JAR" --manifest "$M/AndroidManifest.xml" --min-sdk-version 29 --target-sdk-version 36 \
    -o "$M/build/base.apk" "$M/build/res.zip"
python3 - "$M/build/base.apk" "$M/dex/classes.dex" "$M/build/unaligned.apk" <<'PYEOF'
import sys, zipfile
base, dex, out = sys.argv[1:4]
with zipfile.ZipFile(base) as zin, open(dex, 'rb') as fdex, zipfile.ZipFile(out, 'w') as zout:
    for it in zin.infolist():
        zout.writestr(it, zin.read(it.filename))
    zi = zipfile.ZipInfo('classes.dex', date_time=(2009,1,1,0,0,0))
    zi.compress_type = zipfile.ZIP_DEFLATED
    zout.writestr(zi, fdex.read())
PYEOF
"$ZIPALIGN" -p -f 4 "$M/build/unaligned.apk" "$M/build/aligned.apk"
rm -f "$OUT/Op46b1MotorHelper.apk"
"$JAVA" -Djava.library.path="$SIGLIBPATH" -jar "$SIGNAPK" "$RELCERT" "$RELPK8" \
    "$M/build/aligned.apk" "$OUT/Op46b1MotorHelper.apk"
echo "Op46b1MotorHelper.apk: $(stat -c %s "$OUT/Op46b1MotorHelper.apk") bytes"

# ---------- 3) unchanged V5 components copied ----------
cp -f "$V5/out/Op46b1DolbyService.apk" "$OUT/Op46b1DolbyService.apk"
cp -f "$V5/out/Op46b1TierOverlay.apk" "$OUT/Op46b1TierOverlay.apk"
# [m4] preserved consolidated v6 Op46b1FrameworkOverlay.apk: cp -f "$V5/out/Op46b1FrameworkOverlay.apk" "$OUT/Op46b1FrameworkOverlay.apk"
ls -la "$OUT"
echo "BUILD_COMPONENTS_V6_DONE"