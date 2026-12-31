#!/usr/bin/env bash
# Rebuild consolidated Op46b1FrameworkOverlay.apk (V6-M5, versionCode=6)
set -euo pipefail
B=/mnt/build/cos17_prep; AV=/mnt/build/avium17
AAPT2=$AV/out/host/linux-x86/bin/aapt2
ZIPALIGN=$AV/out/host/linux-x86/bin/zipalign
JAVA=$AV/prebuilts/jdk/jdk21/linux-x86/bin/java
ANDROID_JAR=$AV/prebuilts/sdk/36/public/android.jar
SIGNAPK=$AV/out/host/linux-x86/framework/signapk.jar
RELCERT=<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>
RELPK8=<BUILD_KEYS_DIR>/release-keys/<REDACTED_KEY_FILE>
W=/tmp/v6_fwov
rm -rf "$W"; mkdir -p "$W/res/xml" "$W/res/values"
cp "$B/v5/overlays/fw/res/xml/power_profile.xml" "$W/res/xml/power_profile.xml"
cat > "$W/res/values/dimens.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <dimen name="rounded_corner_radius">100px</dimen>
    <dimen name="rounded_corner_radius_top">100px</dimen>
    <dimen name="rounded_corner_radius_bottom">100px</dimen>
    <dimen name="status_bar_height_default">96px</dimen>
    <dimen name="status_bar_height_portrait">96px</dimen>
    <dimen name="status_bar_height_landscape">28dp</dimen>
</resources>
EOF
cat > "$W/res/values/bools.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <bool name="config_fillMainBuiltInDisplayCutout">false</bool>
    <bool name="config_useDevInputEventForAudioJack">true</bool>
    <bool name="config_device_volte_available">true</bool>
    <bool name="config_carrier_volte_available">true</bool>
    <bool name="config_device_vt_available">true</bool>
    <bool name="config_device_wfc_ims_available">true</bool>
</resources>
EOF
cat > "$W/res/values/strings.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="config_mainBuiltInDisplayCutout"></string>
    <string name="config_mainBuiltInDisplayCutoutRectApproximation"></string>
</resources>
EOF
cat > "$W/res/values/arrays.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string-array name="config_ntpServers">
        <item>ntp://ntp.aliyun.com</item>
        <item>ntp://ntp.ntsc.ac.cn</item>
        <item>ntp://ntp.tencent.com</item>
        <item>ntp://cn.pool.ntp.org</item>
    </string-array>
</resources>
EOF
cat > "$W/res/values/integers.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <integer name="config_stableDeviceDisplayWidth">1080</integer>
    <integer name="config_stableDeviceDisplayHeight">2340</integer>
</resources>
EOF
cat > "$W/AndroidManifest.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.op46b1.framework.overlay"
    android:versionCode="6"
    android:versionName="1.6">
    <overlay
        android:targetPackage="android"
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
"$JAVA" -Djava.library.path="$AV/out/host/linux-x86/lib64" -jar "$SIGNAPK" "$RELCERT" "$RELPK8" "$W/aligned.apk" "$B/v6/out/Op46b1FrameworkOverlay.apk"
rm -rf "$W"
unzip -lv "$B/v6/out/Op46b1FrameworkOverlay.apk" | grep resources.arsc
echo FW_OVERLAY_V6_BUILT
