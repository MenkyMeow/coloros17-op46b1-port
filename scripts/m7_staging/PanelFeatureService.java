package op46b1.hal;

import android.os.*;
import java.io.*;
import java.util.*;

/**
 * vendor.oplus.hardware.displaypanelfeature.IDisplayPanelFeature/default, AIDL V1.
 *
 * V6 (ColorOS 17.0.2 base): OP46B1 has no /sys/kernel/oplus_display driver; the real panel
 * control nodes live on the msm dsi display device:
 *   /sys/devices/platform/soc/soc:qcom,dsi-display-primary/{hbm,fingerprint_hbm,
 *                                                          fingerprint_idle_hbm,dc}
 * (msm-4.19 techpack/display dsi_display.c: dsi_panel_control_store, value 0/1).
 *
 *  - get 8/30 -> max_brightness, 29 -> brightness from panel0-backlight
 *  - get/set of the HBM / FOD-HBM / FOD-idle / DC ids below now really write those nodes
 *  - every accepted set is logged (rate limited per id) as "op46b1.hal: set id N: [..]"
 *    so the real ColorOS id usage can be verified from logcat and refined.
 *  - every other id: status -1 (unsupported), as the donor service does for ids without a handler.
 */
final class PanelFeatureService extends AidlService {
    private static final String BL = "/sys/class/backlight/panel0-backlight/";
    private static final String DSI = "/sys/devices/platform/soc/soc:qcom,dsi-display-primary/";
    // get ids that answer 0 = "not supported" / default
    private static final Set<Integer> PROBE = set(5, 6, 13, 14, 20, 34, 69, 179, 183, 211, 212, 233, 247, 264);
    // set ids that callers send in normal use; accepted and kept for get
    private static final Set<Integer> KEEP = set(4, 7, 18, 22, 28, 68, 184, 185, 186, 192, 194, 195, 199, 201, 210,
        213, 217, 234, 235, 245, 246, 260, 265, 267);
    // V6: panel feature id -> OP46B1 dsi sysfs node (value is clamped to 0/1 by the kernel)
    private static final String NODE_HBM = "hbm";
    private static final String NODE_FOD = "fingerprint_hbm";
    private static final String NODE_FOD_IDLE = "fingerprint_idle_hbm";
    private static final String NODE_DC = "dc";
    private static final Map<Integer, String> ID_NODE = new HashMap<>();
    static {
        // high brightness mode (sunlight HBM)
        for (int id : new int[] {68, 265}) ID_NODE.put(id, NODE_HBM);
        // finger-on-display HBM request (pressed / released) — ID 28 is called by UdfpsHelperExtImpl.writeLcdHighLightPath
        for (int id : new int[] {18, 22, 28, 267}) ID_NODE.put(id, NODE_FOD);
        // FOD idle illumination (doze / awake session)
        for (int id : new int[] {260}) ID_NODE.put(id, NODE_FOD_IDLE);
        // DC dimming (kept in KEEP list, id mapping to be confirmed from logcat before enabling)
        // for (int id : new int[] { }) ID_NODE.put(id, NODE_DC);
    }
    private static final String DEVINFO_LCD = "/proc/devinfo/lcd";
    private final Map<Integer, int[]> kept = new HashMap<>();

    PanelFeatureService() {
        super("vendor.oplus.hardware.displaypanelfeature.IDisplayPanelFeature", 1,
              "39afca22ac77253421ad681eeb2bae0c6ff62c13");
    }

    private static Set<Integer> set(int... v) {
        Set<Integer> s = new HashSet<>();
        for (int i : v) s.add(i);
        return Collections.unmodifiableSet(s);
    }

    static String readLine(String path) {
        try (BufferedReader r = new BufferedReader(new FileReader(path))) {
            String s = r.readLine();
            return s == null ? null : s.trim();
        } catch (IOException | SecurityException e) { return null; }
    }
    private static int readInt(String path, int dflt) {
        String s = readLine(path);
        try { return s == null ? dflt : Integer.parseInt(s); } catch (NumberFormatException e) { return dflt; }
    }

    /** Write 0/1 to an OP46B1 dsi-display-primary node. */
    private static boolean writeNode(String node, int value) {
        String v = value != 0 ? "1" : "0";
        try (FileOutputStream o = new FileOutputStream(DSI + node)) {
            o.write(v.getBytes());
            return true;
        } catch (IOException | SecurityException e) {
            Log.w("write " + node, "" + e);
            return false;
        }
    }

    private static boolean writeAbs(String path, int value) {
        String v = value != 0 ? "1" : "0";
        try (FileOutputStream o = new FileOutputStream(path)) {
            o.write(v.getBytes());
            return true;
        } catch (IOException | SecurityException e) {
            Log.w("writeAbs " + path, "" + e);
            return false;
        }
    }


    private static void writeFodState(String s) {
        try (FileOutputStream o = new FileOutputStream("/data/misc/op46b1_port/fod_state")) {
            o.write(s.getBytes());
        } catch (IOException | SecurityException e) {
            Log.w("writeFodState", "" + e);
        }
    }

    /** get: fill values, return status (0 ok, -1 unsupported). */
    synchronized int get(int id, int[] values) {
        if (id >= 0x1000) return -1;
        switch (id) {
            case 8: case 30: { int v = readInt(BL + "max_brightness", -1); if (v < 0) return -1; fill(values, v); return 0; }
            case 29: { int v = readInt(BL + "brightness", -1); if (v < 0) return -1; fill(values, v); return 0; }
            default:
                if (PROBE.contains(id)) return 0;   // zero-filled array
                String node = ID_NODE.get(id);
                if (node != null) {
                    fill(values, readInt(DSI + node, 0));
                    return 0;
                }
                int[] k = kept.get(id);
                if (k != null) { System.arraycopy(k, 0, values, 0, Math.min(k.length, values.length)); return 0; }
                return KEEP.contains(id) ? 0 : -1;
        }
    }
    private static void fill(int[] a, int v) { if (a.length > 0) a[0] = v; }

    synchronized int set(int id, int[] values) {
        if (id >= 0x1000 || values == null || !KEEP.contains(id)) return -1;
        kept.put(id, values.clone());
        Log.w("set id " + id, Arrays.toString(values));
        String node = ID_NODE.get(id);
        if (node != null) {
            int v = values.length > 0 ? values[0] : 0;
            if (NODE_FOD.equals(node)) {
                // V6-M7: Drive ONLY local fingerprint_hbm (never sunlight hbm which causes full-screen glare),
                // never touch /sys/kernel/oplus_display/* fallback (sysfs:s0 -> avc denied).
                // Signal native FodOverlayMain service to render bright spot above DimLayer.
                if (v != 0) {
                    writeNode(NODE_FOD, 1);
                    writeFodState("1");
                } else {
                    writeNode(NODE_HBM, 0);
                    writeNode(NODE_FOD, 0);
                    writeFodState("0");
                }
            } else {
                writeNode(node, v);
            }
        }
        return 0;
    }

    List<String> info(int id) {
        if (id == 9) {
            String s = readLine(DEVINFO_LCD);
            if (s != null && !s.isEmpty()) return Collections.singletonList(s);
        }
        return null;
    }

    @Override boolean call(int code, Parcel in, Parcel out, boolean oneway) {
        switch (code) {
            case 1: {   // int getDisplayPanelFeatureValue(int id, inout int[] values)
                int id = in.readInt(), len = in.readInt();
                if (len < 0 || len > 1024) throw new IllegalArgumentException("array length " + len);
                int[] values = new int[len];
                for (int i = 0; i < len && in.dataAvail() >= 4; i++) values[i] = in.readInt();
                int status = get(id, values);
                out.writeNoException(); out.writeInt(status); out.writeIntArray(values);
                return true;
            }
            case 2: {   // int setDisplayPanelFeatureValue(int id, in int[] values)
                int id = in.readInt();
                int[] values = in.createIntArray();
                if (values != null && values.length > 1024) throw new IllegalArgumentException("array length");
                int status = set(id, values);
                out.writeNoException(); out.writeInt(status);
                return true;
            }
            case 3: {   // int getDisplayPanelInfo(int id, out List<String> info); never a null list
                int id = in.readInt();
                List<String> info = info(id);
                out.writeNoException();
                out.writeInt(info == null ? -1 : 0);
                out.writeStringList(info == null ? Collections.singletonList("") : info);
                return true;
            }
            default: return false;
        }
    }
}