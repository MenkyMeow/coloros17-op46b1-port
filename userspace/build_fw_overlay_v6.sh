#!/usr/bin/env bash
# Rebuild Op46b1FrameworkOverlay.apk: power_profile.xml (3765 mAh) + OP46B1 display dimens/bools/strings/ints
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
    <dimen name="status_bar_height_default">28dp</dimen>
    <dimen name="status_bar_height_portrait">28dp</dimen>
    <dimen name="status_bar_height_landscape">28dp</dimen>
</resources>
EOF
cat > "$W/res/values/bools.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <bool name="config_fillMainBuiltInDisplayCutout">false</bool>
</resources>
EOF
cat > "$W/res/values/strings.xml" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="config_mainBuiltInDisplayCutout"></string>
    <string name="config_mainBuiltInDisplayCutoutRectApproximation"></string>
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
    android:versionCode="1"
    android:versionName="1.0">
    <overlay
        android:targetPackage="android"
        android:isStatic="true"
        android:priority="900" />
    <application android:hasCode="false" />
</manifest>
EOF
"$AAPT2" compile --dir "$W/res" -o "$W/res.zip"
"$AAPT2" link -o "$W/unaligned.apk" -I "$ANDROID_JAR" --manifest "$W/AndroidManifest.xml" "$W/res.zip" --auto-add-overlay
"$ZIPALIGN" -f -p 4 "$W/unaligned.apk" "$W/aligned.apk"
"$JAVA" -Djava.library.path="$AV/out/host/linux-x86/lib64" -jar "$SIGNAPK" "$RELCERT" "$RELPK8" "$W/aligned.apk" "$W/Op46b1FrameworkOverlay.apk"
ls -la "$W/Op46b1FrameworkOverlay.apk"
"$AAPT2" dump resources "$W/Op46b1FrameworkOverlay.apk" | grep -aE "resource 0x.*(config_mainBuiltInDisplayCutout|config_fillMainBuiltInDisplayCutout|rounded_corner_radius|status_bar_height_|config_stableDeviceDisplay|power_profile|battery)" | head -20
echo FW_OVERLAY_BUILT