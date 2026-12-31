#!/usr/bin/env bash
set -euo pipefail
B=/mnt/build/cos17_prep; AV=/mnt/build/avium17
AAPT2=$AV/out/host/linux-x86/bin/aapt2
ZIPALIGN=$AV/out/host/linux-x86/bin/zipalign
JAVA=$AV/prebuilts/jdk/jdk21/linux-x86/bin/java
ANDROID_JAR=$AV/prebuilts/sdk/36/public/android.jar
SIGNAPK=$AV/out/host/linux-x86/framework/signapk.jar
IDMAP2=$AV/out/host/linux-x86/bin/idmap2
RELCERT=<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>
RELPK8=<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>
OUT_APK=$B/v6/out_m6/Op46b1SystemUIOverlay.apk
W=/tmp/v6_sysuiov_m6
rm -rf "$W"; mkdir -p "$W/res/values" "$W/res/drawable"

cat > "$W/res/values/strings.xml" <<'XMLEOF'
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="config_cameraGesturePackage">org.lineageos.aperture</string>
    <string name="kgd_camera_pkg">org.lineageos.aperture</string>
    <string name="kgd_camera_pkg_new">org.lineageos.aperture</string>
    <string name="kgd_camera_intent_uri">intent:#Intent;action=android.intent.action.MAIN;category=android.intent.category.LAUNCHER;component=org.lineageos.aperture/org.lineageos.aperture.CameraLauncher;end</string>
    <string name="kgd_camera_intent_uri_new">intent:#Intent;action=android.intent.action.MAIN;category=android.intent.category.LAUNCHER;component=org.lineageos.aperture/org.lineageos.aperture.CameraLauncher;end</string>
</resources>
XMLEOF

# Transparent 1x1 empty vector drawables (no <path>) to kill ODM SystemUIOverlayOP46B1 black 245x245 corner masks
for name in rounded_corner_top rounded_corner_bottom; do
  cat > "$W/res/drawable/${name}.xml" <<'XMLEOF'
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="1px"
    android:height="1px"
    android:viewportWidth="1"
    android:viewportHeight="1" />
XMLEOF
done

cat > "$W/AndroidManifest.xml" <<'XMLEOF'
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.op46b1.systemui.overlay"
    android:versionCode="2"
    android:versionName="1.1">
    <overlay
        android:targetPackage="com.android.systemui"
        android:isStatic="true"
        android:priority="900" />
    <application android:hasCode="false" />
</manifest>
XMLEOF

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
"$JAVA" -Djava.library.path="$AV/out/host/linux-x86/lib64" -jar "$SIGNAPK" "$RELCERT" "$RELPK8" "$W/aligned.apk" "$OUT_APK"
unzip -lv "$OUT_APK" | grep resources.arsc

echo "--- Offline idmap2 check: Op46b1SystemUIOverlay vs SystemUI.apk ---"
"$IDMAP2" create \
  --target-apk-path "$B/v6/sys_root/system_ext/priv-app/SystemUI/SystemUI.apk" \
  --overlay-apk-path "$OUT_APK" \
  --idmap-path "$W/sysui.idmap" \
  --policy system
"$IDMAP2" dump --idmap-path "$W/sysui.idmap"

echo "--- Offline idmap2 check: Op46b1FrameworkOverlay vs framework-res.apk ---"
"$IDMAP2" create \
  --target-apk-path "$B/v6/sys_root/system/framework/framework-res.apk" \
  --overlay-apk-path "$B/v6/sys_root/product/overlay/Op46b1FrameworkOverlay.apk" \
  --idmap-path "$W/fw.idmap" \
  --policy system
"$IDMAP2" dump --idmap-path "$W/fw.idmap" | grep -E "useDevInput|Cutout|rounded_corner"

rm -rf "$W"
echo SYSUI_OVERLAY_M6_BUILT_AND_VERIFIED
