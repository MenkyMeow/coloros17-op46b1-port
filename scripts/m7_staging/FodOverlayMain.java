package op46b1.hal;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.PixelFormat;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.Settings;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.ImageView;

import java.io.FileInputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

/**
 * V6-M7 native FOD bright-spot renderer + pocket-mistouch/fingerprint default writer.
 * Runs in a native init service (user system, seclabel u:r:system_app:s0, inside appdomain).
 * Pure Java framework + WindowManager, zero shell scripts, zero boot .sh files.
 */
public final class FodOverlayMain {
    private static final String STATE_FILE = "/data/misc/op46b1_port/fod_state";
    private static final String SPOT_PNG = "/system_ext/op46b1_port/fod_spot.png";
    private static volatile Context sContext = null;
    private static volatile Overlay sOverlay = null;
    private static volatile long sShownSince = 0;

    public static final class Overlay {
        final Context ctx;
        final WindowManager wm;
        final ImageView iv;
        final WindowManager.LayoutParams lp;
        volatile boolean added = false;

        Overlay(Context ctx) {
            this.ctx = ctx;
            this.wm = (WindowManager) ctx.getSystemService(Context.WINDOW_SERVICE);
            Bitmap bmp = BitmapFactory.decodeFile(SPOT_PNG);
            this.iv = new ImageView(ctx);
            if (bmp != null) this.iv.setImageBitmap(bmp);
            this.iv.setBackgroundColor(0x00000000);
            this.iv.setScaleType(ImageView.ScaleType.FIT_XY);
            this.iv.setVisibility(View.VISIBLE);
            this.lp = new WindowManager.LayoutParams(
                    196, 196, 2315,
                    WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                            | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
                            | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
                            | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS
                            | WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED,
                    PixelFormat.TRANSLUCENT);
            this.lp.gravity = Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL;
            this.lp.y = 208;
            try {
                Field f = this.lp.getClass().getField("fitInsetsTypes");
                f.setInt(this.lp, 0);
            } catch (Throwable t) {
                Log.w("M7Fod", "fitInsetsTypes not set: " + t);
            }
            this.lp.setTitle("M7FodSpot");
            this.lp.packageName = "android";
        }

        synchronized void show() {
            if (wm == null) return;
            try {
                if (added) {
                    try { wm.removeViewImmediate(iv); } catch (Throwable ignore) {}
                    added = false;
                }
                wm.addView(iv, lp);
                added = true;
                sShownSince = SystemClock.uptimeMillis();
            } catch (Throwable t) {
                Log.e("M7Fod", "show failed", t);
            }
        }

        synchronized void hide() {
            if (!added || wm == null) return;
            try {
                wm.removeViewImmediate(iv);
            } catch (Throwable t) {
                Log.w("M7Fod", "hide warn: " + t);
            }
            added = false;
        }
    }

    private static synchronized Context ensureContext() throws Exception {
        if (sContext == null) {
            Class<?> atCls = Class.forName("android.app.ActivityThread");
            Method sm = atCls.getDeclaredMethod("systemMain");
            sm.setAccessible(true);
            Object at = sm.invoke(null);
            Method gs = atCls.getDeclaredMethod("getSystemContext");
            gs.setAccessible(true);
            sContext = (Context) gs.invoke(at);
        }
        return sContext;
    }

    private static String readState() {
        byte[] buf = new byte[32];
        try (FileInputStream in = new FileInputStream(STATE_FILE)) {
            int n = in.read(buf);
            if (n <= 0) return "0";
            return new String(buf, 0, n).trim();
        } catch (Exception e) {
            return "0";
        }
    }

    private static void applyDefaults(Context ctx) {
        try {
            android.content.ContentResolver cr = ctx.getContentResolver();
            String[][] sys = {
                {"key_is_open_prevent_mode", "false"},
                {"gesture_mistouch_prevention_enable", "0"},
                {"oplus_customize_prevent_misoperation_enabled", "0"},
            };
            for (String[] kv : sys) Settings.System.putString(cr, kv[0], kv[1]);
            String[][] sec = {
                {"key_is_open_prevent_mode", "false"},
                {"gesture_mistouch_prevention_enable", "0"},
                {"oplus_customize_prevent_misoperation_enabled", "0"},
                {"oplus_customize_fingerprint_unlock_switch", "1"},
            };
            for (String[] kv : sec) Settings.Secure.putString(cr, kv[0], kv[1]);
            Log.i("M7Fod", "Pocket mistouch OFF & FOD switch defaults applied");
        } catch (Throwable t) {
            Log.e("M7Fod", "applyDefaults error", t);
        }
    }

    public static void main(String[] args) {
        Log.i("M7Fod", "FodOverlayMain starting");
        Looper.prepareMainLooper();
        final Handler mainHandler = new Handler(Looper.getMainLooper());

        // Settings defaults writer thread
        Thread defThread = new Thread(new Runnable() {
            @Override public void run() {
                for (int i = 0; i < 120; i++) {
                    try {
                        Thread.sleep(i < 5 ? 2000 : 4000);
                        Class<?> sp = Class.forName("android.os.SystemProperties");
                        Method m = sp.getMethod("get", String.class, String.class);
                        String bc = (String) m.invoke(null, "sys.boot_completed", "");
                        if ("1".equals(bc)) {
                            Context ctx = ensureContext();
                            applyDefaults(ctx);
                            // Re-apply once more after 15s to guard late Settings restore
                            Thread.sleep(15000);
                            applyDefaults(ctx);
                            return;
                        }
                    } catch (Throwable t) {
                        Log.w("M7Fod", "defaults wait: " + t);
                    }
                }
            }
        }, "M7Defaults");
        defThread.setDaemon(true);
        defThread.start();

        // FOD spot watcher thread
        Thread watch = new Thread(new Runnable() {
            @Override public void run() {
                while (true) {
                    try {
                        Thread.sleep(80);
                        final String val = readState();
                        final Overlay ov = sOverlay;
                        final boolean showReq = "1".equals(val);
                        final boolean isAdded = ov != null && ov.added;
                        if (showReq && (!isAdded || SystemClock.uptimeMillis() - sShownSince > 12000)) {
                            mainHandler.post(new Runnable() {
                                @Override public void run() {
                                    try {
                                        if (sOverlay == null) sOverlay = new Overlay(ensureContext());
                                        sOverlay.show();
                                    } catch (Throwable t) {
                                        Log.e("M7Fod", "post show err", t);
                                    }
                                }
                            });
                        } else if (!showReq && isAdded) {
                            mainHandler.post(new Runnable() {
                                @Override public void run() {
                                    if (sOverlay != null) sOverlay.hide();
                                }
                            });
                        }
                    } catch (Throwable t) {
                        try { Thread.sleep(500); } catch (InterruptedException ignore) {}
                    }
                }
            }
        }, "M7FodWatch");
        watch.setDaemon(true);
        watch.start();

        Looper.loop();
    }
}
