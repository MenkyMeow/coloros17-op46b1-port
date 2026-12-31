package op46b1.hal;

import android.os.*;
import java.io.*;

/**
 * vendor.oplus.hardware.charger.ICharger/default, AIDL V1 (ColorOS 17.0.2.300).
 * Full 123-method stubbed implementation against the real interface description
 * (vendor.oplus.hardware.charger-V1-java.jar HASH 049782b2370590b7ce37aec3e3070adcd99f96fe).
 *
 * V6-P1.2 rewrite:
 *  - Return types now strictly follow the AIDL signatures. The old build returned int for
 *    getPsyBatteryStatus()/getBmsHeatingRunningStatus() (both String) and String for
 *    getChargerCriticalLog()/getChargerLog() (both int), so the framework ended up reading
 *    garbage / BadParcelable out of those replies.
 *  - getPsyBatteryStatus() now returns the real sysfs status string ("Charging", ...).
 *  - getBattAuthenticate() = 1 (genuine), short/moisture/heating/notify queries = 0 (normal).
 *  - getBatteryRm / getPsyBatteryFcc derive from the BMS coulomb counter and fall back to
 *    capacity * 3765 mAh so the battery percentage / remaining-time estimate has a real base.
 *  - Wireless-charging queries all answer 0 / "" (OP46B1 has no wireless coil).
 *  - setPsyOtgSwitch now reads the String argument the AIDL actually declares.
 */
final class ChargerService extends AidlService {
    private static final String BAT = "/sys/class/power_supply/battery/";
    private static final String USB = "/sys/class/power_supply/usb/";
    private static final String BMS = "/sys/class/power_supply/bms/";
    private static final int DESIGN_MAH = 3765;

    ChargerService() {
        super("vendor.oplus.hardware.charger.ICharger", 1,
              "049782b2370590b7ce37aec3e3070adcd99f96fe");
    }

    private static String readStr(String path) {
        try (BufferedReader r = new BufferedReader(new FileReader(path))) {
            String s = r.readLine();
            return s == null ? "" : s.trim();
        } catch (IOException | SecurityException e) { return ""; }
    }

    private static int readInt(String path, int dflt) {
        String s = readStr(path);
        if (s.isEmpty()) return dflt;
        try { return Integer.parseInt(s); } catch (NumberFormatException e) { return dflt; }
    }

    private static boolean writeStr(String path, String val) {
        try (FileOutputStream o = new FileOutputStream(path)) {
            o.write(val.getBytes());
            return true;
        } catch (IOException | SecurityException e) { return false; }
    }

    private String batteryStatusStr() {
        String s = readStr(BAT + "status");
        return s.isEmpty() ? "Unknown" : s;
    }

    private int batteryStatus() {
        String s = batteryStatusStr();
        if ("Charging".equalsIgnoreCase(s)) return 2;
        if ("Discharging".equalsIgnoreCase(s)) return 3;
        if ("Not charging".equalsIgnoreCase(s)) return 4;
        if ("Full".equalsIgnoreCase(s)) return 5;
        return 1;
    }

    private boolean isCharging() {
        return batteryStatus() == 2;
    }

    private int usbOnline() {
        int v = readInt(USB + "online", 0);
        if (v != 0) return v;
        return readInt(USB + "present", 0);
    }

    private boolean isVooc() {
        int fast = readInt(BAT + "fastchg_starting", 0);
        if (fast != 0) return true;
        String t = readStr(USB + "real_type");
        return t.contains("VOOC") || t.contains("DASH");
    }

    private boolean isPd() {
        String t = readStr(USB + "real_type");
        if (t.contains("USB_PD") || t.contains("PD")) return true;
        if (readInt(USB + "pd_active", 0) != 0) return true;
        if (readInt(USB + "voltage_now", 0) > 5000000) return true;
        return false;
    }

    /** battery current in mA, positive while charging */
    private int batteryCurrentMa() {
        int raw = readInt(BAT + "current_now", 0) / 1000;
        if (isCharging() && raw < 0) raw = -raw;
        return raw;
    }

    /** remaining capacity (mAh) from coulomb counter, falling back to soc * design capacity */
    private int batteryRmMa() {
        int c = readInt(BMS + "charge_counter", Integer.MIN_VALUE);
        if (c == Integer.MIN_VALUE) c = readInt(BAT + "charge_counter", Integer.MIN_VALUE);
        if (c != Integer.MIN_VALUE && c > 0) {
            // qpnp-fg reports uAh, some kernels report mAh; guard against tiny values
            return c > 100000 ? c / 1000 : c;
        }
        int soc = readInt(BAT + "capacity", 50);
        if (soc < 0) soc = 0; if (soc > 100) soc = 100;
        return (int) ((long) soc * DESIGN_MAH / 100);
    }

    private int fccMa() {
        int f = readInt(BMS + "charge_full", Integer.MIN_VALUE);
        if (f == Integer.MIN_VALUE) f = readInt(BAT + "charge_full", Integer.MIN_VALUE);
        if (f != Integer.MIN_VALUE && f > 1000) {
            return f > 100000 ? f / 1000 : f;
        }
        return DESIGN_MAH;
    }

    /** battery health %: charge_full / charge_full_design (never hardcoded 100) */
    private int uisoh() {
        int full = readInt(BAT + "charge_full", Integer.MIN_VALUE);
        if (full == Integer.MIN_VALUE || full <= 0) full = readInt(BMS + "charge_full", Integer.MIN_VALUE);
        int des = readInt(BAT + "charge_full_design", Integer.MIN_VALUE);
        if (des == Integer.MIN_VALUE || des <= 0) des = readInt(BMS + "charge_full_design", Integer.MIN_VALUE);
        if (des == Integer.MIN_VALUE || des <= 0) des = DESIGN_MAH * 1000;
        if (full > 0 && des > 0) {
            if (full < 100000 && des > 100000) full *= 1000;
            int h = (int) (((long) full * 100 + des / 2) / des);
            return Math.max(1, Math.min(100, h));
        }
        return 100;
    }

    private void okInt(Parcel out, int v) { out.writeNoException(); out.writeInt(v); }
    private void okStr(Parcel out, String v) { out.writeNoException(); out.writeString(v == null ? "" : v); }

    @Override boolean call(int code, Parcel in, Parcel out, boolean oneway) {
        if (oneway) return true;
        switch (code) {
            // ---- 1..30 ----
            case 1:  // VolDividerIcWorkModeSet(String) -> int
            case 90: case 92: case 93: case 94: case 95: case 96: case 97:
            case 98: case 99: case 100: case 101: case 102: case 103: case 104: case 105:
            case 106: case 107:
                okInt(out, 0); return true;
            case 2: case 3: okInt(out, 0); return true;                      // chgExchange*Init()
            case 4: { // getAcType
                String t = readStr(USB + "real_type");
                okInt(out, (t.contains("USB_HVDCP") || t.contains("USB_PD") || t.contains("DCP") || isPd()) ? 1 : 0);
                return true;
            }
            case 5: okInt(out, 1); return true;                              // getBattAuthenticate
            case 6: case 7: okInt(out, 0); return true;                      // PPS
            case 8: okStr(out, ""); return true;                             // getBattParamNoplug
            case 9: okInt(out, 0); return true;                              // getBattShortIcOtpStatus
            case 10: okInt(out, batteryCurrentMa()); return true;            // getBattSubCurrent
            case 11: okInt(out, isVooc() ? 1 : 0); return true;              // getBattVoocChgIng
            case 12: okInt(out, readInt(BAT + "voltage_now", 4000000) / 1000); return true;
            case 13: okStr(out, ""); return true;                            // getBccCsvData
            case 14: okInt(out, 0); return true;                             // getBccExpStatus
            case 15: okStr(out, "0"); return true;                           // getBmsHeatingRunningStatus (String!)
            case 16: okInt(out, 0); return true;                             // getBmsHeatingStatus
            case 17: okStr(out, ""); return true;                            // getChargerControl (String)
            case 18: okInt(out, 0); return true;                             // getChargerCoolDown
            case 19: okInt(out, 0); return true;                             // getChargerCriticalLog (int)
            case 20: okInt(out, 0); return true;                             // getChargerIdVolt
            case 21: okInt(out, 0); return true;                             // getChargerLog (int)
            case 22: okInt(out, 0); return true;                             // getCustomSelectChgMode
            case 23: okStr(out, ""); return true;                            // getDevinfoFastchg
            case 24: okInt(out, isVooc() ? 1 : 0); return true;              // getFastCharge
            case 25: okInt(out, 0); return true;                             // getParallelChgMosTestResult
            case 26: okInt(out, readInt("/sys/class/power_supply/ac/online", 0)); return true;
            case 27: { int cc = readInt(BMS + "cycle_count", 0); if (cc <= 0) cc = readInt(BAT + "cycle_count", 0); okInt(out, cc); return true; }
            case 28: okInt(out, batteryCurrentMa()); return true;
            case 29: okInt(out, fccMa()); return true;
            case 30: okInt(out, 1); return true;                             // getPsyBatteryHmac (int) - M3 genuine
            // ---- 31..60 ----
            case 31: okInt(out, readInt(BAT + "capacity", 50)); return true;
            case 32: okInt(out, 0); return true;                             // getPsyBatteryNotify
            case 33: case 34: okInt(out, 0); return true;
            case 35: okInt(out, batteryRmMa()); return true;
            case 36: case 37: okInt(out, 0); return true;                    // short feature/status
            case 38: okStr(out, batteryStatusStr()); return true;            // getPsyBatteryStatus (String!)
            case 39: okInt(out, readInt(BAT + "temp", 250)); return true;
            case 40: okInt(out, isPd() ? 1 : 0); return true;                // getPsyChargeTech
            case 41: okInt(out, isVooc() ? 1 : (isPd() ? 2 : 0)); return true;
            case 42: case 60: {                                              // getPsyInputCurrent / getUsbInputCurrentNow
                int ma = readInt(USB + "input_current_now", 0) / 1000;
                if (ma == 0) ma = readInt(USB + "current_max", 0) / 1000;
                if (ma == 0) ma = batteryCurrentMa();
                okInt(out, ma); return true;
            }
            case 43: case 62: okInt(out, readInt(USB + "otg_online", 0)); return true;
            case 44: okInt(out, readInt(USB + "otg_switch", 0)); return true;
            case 45: okInt(out, "CONFIGURED".equals(readStr("/sys/class/android_usb/android0/state")) ? 1 : 0); return true;
            case 46: okInt(out, 0); return true;                             // getPsyQGVbatDeviation
            case 47: okInt(out, 0); return true;                             // getPsyTypeOrientation
            case 48: okInt(out, usbOnline()); return true;                   // TRANSACTION_getPsyUsbOnline
            case 49: okInt(out, 0); return true;                             // TRANSACTION_getPsyUsbStatus (0=normal, fixes false moisture alert)
            case 50: case 51: case 52: case 53: okStr(out, ""); return true; // wireless strings
            case 54: okInt(out, 0); return true;                             // getQgVbatDeviation
            case 55: okStr(out, ""); return true;                            // getQuickModeGain
            case 56: okStr(out, ""); return true;                            // getReserveSocDebug
            case 57: okInt(out, 0); return true;                             // getSmartChgMode
            case 58: okInt(out, uisoh()); return true;                           // getUIsohValue
            case 59: okStr(out, ""); return true;                            // getUisohDebugParameterInfo
            // ---- 61..80 ----
            case 61: { // getUsbPrimalType
                String t = readStr(USB + "real_type");
                int ty = 0;
                if (t.contains("USB_PD")) ty = 4;
                else if (t.contains("USB_HVDCP")) ty = 3;
                else if (t.contains("USB_DCP")) ty = 2;
                else if (t.contains("USB_SDP") || t.contains("USB_CDP")) ty = 1;
                okInt(out, ty); return true;
            }
            case 63: case 64: case 65: case 66: case 68: case 69: case 70:
            case 71: case 72: case 74: case 75:
                okInt(out, 0); return true;                                  // all wireless ints
            case 67: case 73: okStr(out, ""); return true;                   // getWirelessDeviated / getWirelessTXEnable
            case 76: okStr(out, ""); return true;                            // healthd_update_ui_soc_decimal (String)
            case 77: okInt(out, 0); return true;                             // nightstandby(int)
            case 78: okInt(out, 0); return true;                             // notifyScreenStatus(int)
            case 79: okStr(out, ""); return true;                            // queryChargeInfo (String)
            case 80: okInt(out, 0); return true;
            // ---- 81..107 setters (String/int args, int return) ----
            case 81: case 82: case 83: case 84: case 85: case 86: case 87:
            case 88: case 89:
                okInt(out, 0); return true;
            case 91: { // setPsyOtgSwitch(String) -> int
                String s = in.readString();
                boolean en = "1".equals(s) || "true".equalsIgnoreCase(s) || "on".equalsIgnoreCase(s);
                boolean ok = writeStr(USB + "otg_switch", en ? "1" : "0");
                if (!ok) ok = writeStr("/sys/class/power_supply/otg/online", en ? "1" : "0");
                okInt(out, ok ? 0 : -1); return true;
            }
            // ---- 108..123 ----
            case 108: out.writeNoException(); out.writeInt(0); return true;  // testKitFeatureTest -> null parcelable
            case 109: case 110: case 113: case 114: okStr(out, ""); return true;
            case 111: case 112: case 115: case 116: case 117: case 118:
            case 119: case 120: case 121: case 122: case 123:
                okInt(out, 0); return true;
            default:
                okInt(out, 0); return true;
        }
    }
}