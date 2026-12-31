package com.op46b1.vpnhotspot;

import android.provider.Settings;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;
import android.util.Log;
import java.lang.reflect.Method;

public class VpnHotspotTileService extends TileService {
    private static final String TAG = "Op46b1VpnHotspot";
    private static final String PROP = "persist.sys.op46b1.vpn_hotspot";
    private static final String SECURE_KEY = "tethering_allow_vpn_upstreams";

    private static String getProp(String key, String def) {
        try {
            Class<?> sp = Class.forName("android.os.SystemProperties");
            Method m = sp.getMethod("get", String.class, String.class);
            String v = (String) m.invoke(null, key, def);
            return v != null ? v : def;
        } catch (Throwable t) {
            return def;
        }
    }

    private static void setProp(String key, String val) {
        try {
            Class<?> sp = Class.forName("android.os.SystemProperties");
            Method m = sp.getMethod("set", String.class, String.class);
            m.invoke(null, key, val);
        } catch (Throwable t) {
            Log.w(TAG, "setProp failed: " + t);
        }
    }

    private boolean isEnabled() {
        return "1".equals(getProp(PROP, "0"));
    }

    private void updateTile() {
        Tile tile = getQsTile();
        if (tile == null) return;
        boolean on = isEnabled();
        tile.setState(on ? Tile.STATE_ACTIVE : Tile.STATE_INACTIVE);
        tile.setSubtitle(getString(on ? R.string.tile_on : R.string.tile_off));
        tile.updateTile();
    }

    @Override
    public void onStartListening() {
        super.onStartListening();
        updateTile();
    }

    @Override
    public void onClick() {
        super.onClick();
        boolean next = !isEnabled();
        setProp(PROP, next ? "1" : "0");
        try {
            Settings.Secure.putInt(getContentResolver(), SECURE_KEY, next ? 1 : 0);
        } catch (Throwable t) {
            Log.w(TAG, "putInt " + SECURE_KEY + " failed: " + t);
        }
        updateTile();
    }
}
