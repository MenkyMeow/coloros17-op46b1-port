package op46b1.hal;

import android.os.*;
import java.io.File;
import java.lang.reflect.Method;
import java.util.*;

/**
 * Single lightweight app_process hosting 6 OP46B1 AIDL HAL shims:
 *   performance, charger, sendextcamcmd, cryptoeng, panel, misc
 */
public final class HalHost {
    private static Method sm(String name, Class<?>... args) throws Exception {
        return Class.forName("android.os.ServiceManager").getMethod(name, args);
    }

    private static IBinder check(String name) throws Exception {
        return (IBinder) sm("checkService", String.class).invoke(null, name);
    }

    private static void add(String name, IBinder binder) throws Exception {
        sm("addService", String.class, IBinder.class).invoke(null, name, binder);
    }

    private static void registerOne(String name, IBinder binder) {
        try {
            if (check(name) != null) {
                android.util.Log.i("op46b1.hal", "exists, skipped: " + name);
                return;
            }
            add(name, binder);
            android.util.Log.i("op46b1.hal", (check(name) != null ? "registered " : "FAILED ") + name);
        } catch (Throwable t) {
            android.util.Log.w("op46b1.hal", "add failed " + name + ": " + t);
        }
    }

    public static void main(String[] args) throws Exception {
        Looper.prepareMainLooper();
        File ceDir = new File("/data/misc/op46b1_port/cryptoeng");
        ceDir.mkdirs();
        ceDir.setReadable(false, false); ceDir.setWritable(false, false); ceDir.setExecutable(false, false);
        ceDir.setReadable(true, true); ceDir.setWritable(true, true); ceDir.setExecutable(true, true);

        AidlService[] aidl = new AidlService[] {
            new PerformanceService(),
            new ChargerService(),
            new SendExtCamCmdService(),
            new PanelFeatureService(),
            new MiscService(),
            new OplusNfcService(),
        };
        for (AidlService s : aidl) {
            registerOne(s.name(), s);
        }
        registerOne(CryptoEngShim.NAME, new CryptoEngShim(ceDir));
        android.util.Log.i("op46b1.hal", "Op46b1HalHost ready (7 shims)");
        Looper.loop();
    }
}
