#!/usr/bin/env bash
# Build Op46b1SystemUIOverlay.apk (V6-M5, versionCode=1) binding lockscreen/gesture camera to Aperture
set -euo pipefail
B=/mnt/build/cos17_prep; AV=/mnt/build/avium17
AAPT2=$AV/out/host/linux-x86/bin/aapt2
ZIPALIGN=$AV/out/host/linux-x86/bin/zipalign
JAVA=$AV/prebuilts/jdk/jdk21/linux-x86/bin/java
ANDROID_JAR=$AV/prebuilts/sdk/36/public/android.jar
SIGNAPK=$AV/out/host/linux-x86/framework/signapk.jar
RELCERT=<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>
RELPK8=<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>
W=/tmp/v6_sysuiov
rm -rf "$W"; mkdir -p "$W/res/values"
cat > "$W/res/values/strings.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="config_cameraGesturePackage">org.lineageos.aperture</string>
    <string name="kgd_camera_pkg">org.lineageos.aperture</string>
    <string name="kgd_camera_pkg_new">org.lineageos.aperture</string>
    <string name="kgd_camera_intent_uri">intent:#Intent;action=android.intent.action.MAIN;category=android.intent.category.LAUNCHER;component=org.lineageos.aperture/org.lineageos.aperture.CameraLauncher;end</string>
    <string name="kgd_camera_intent_uri_new">intent:#Intent;action=android.intent.action.MAIN;category=android.intent.category.LAUNCHER;component=org.lineageos.aperture/org.lineageos.aperture.CameraLauncher;end</string>
</resources>
EOF
cat > "$W/AndroidManifest.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.op46b1.systemui.overlay"
    android:versionCode="1"
    android:versionName="1.0">
    <overlay
        android:targetPackage="com.android.systemui"
        android:isStatic="true"
        android:priority="900" />
    <application android:hasCode="false" />
</manifest>
EOF
"$AAPT2" compile --dir "$W/res" -o "$W/res.zip"
"$AAPT2" link -o "$W/unaligned.apk" -I "$ANDROID_JAR" --manifest "$W/AndroidManifest.xml" "$W/res.zip" --auto-add-overlay
python3 - "$W/unaligned.apk" "$W/stored.apk" <<'PYEOF'
import sys, zipfile
src, dst = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(src, 'r') as zin, zipfile.ZipFile(dst, 'w') as zout:
    for info in zin.infolist():
        data = zin.read(info.filename)
        if info.filename == 'resources.arsc':
            info.compress_type = zipfile.ZIP_STORED
        zout.writestr(info, data)
PYEOF
"$ZIPALIGN" -f -p 4 "$W/stored.apk" "$W/aligned.apk"
"$JAVA" -Djava.library.path="$AV/out/host/linux-x86/lib64" -jar "$SIGNAPK" "$RELCERT" "$RELPK8" "$W/aligned.apk" "$B/v6/out/Op46b1SystemUIOverlay.apk"
rm -rf "$W"
unzip -lv "$B/v6/out/Op46b1SystemUIOverlay.apk" | grep resources.arsc
echo SYSUI_OVERLAY_V1_BUILT
