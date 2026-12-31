package com.op46b1.motor;

import android.app.Service;
import android.content.Intent;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.hardware.camera2.CameraManager;
import android.widget.Toast;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Parcel;
import android.util.Log;

/**
 * Drives OP46B1's shark-fin pop-up module via vendor.oplus.hardware.motor.IMotor/default.
 *
 * Hardware fact (OPPO Reno / OP46B1): BOTH the rear flash LED (system torch) and the front
 * soft-light LED (front flash) are physically mounted inside the shark-fin module. Therefore the
 * fin must be raised whenever ANY of the following is active:
 *   - the front pop-up camera is in use (AvailabilityCallback, camera "1" unavailable)
 *   - the rear torch / system flashlight is on  (TorchCallback, non-front camera ids)
 *   - the front torch / front flash is on       (TorchCallback, camera "1")
 * and it is retracted only when ALL of them are off, after a short debounce so that switching
 * between photo flash and torch (or camera re-open) never causes a spurious retract.
 *
 * V6-P1.2: unified state machine (frontCameraActive / rearTorchOn / frontTorchOn) + 350 ms
 * retract debounce. Deliberately has NO android.uid.system so it never conflicts with the
 * ColorOS system signature.
 */
public class MotorService extends Service {
    private static final String TAG = "Op46b1Motor";
    private static final String MOTOR_SVC = "vendor.oplus.hardware.motor.IMotor/default";
    private static final String MOTOR_DESC = "vendor.oplus.hardware.motor.IMotor";
    private static final int TX_INIT_CAL = 1;
    private static final int TX_MOVE = 2;
    private static final int DIR_DOWN = 0;
    private static final int DIR_UP = 1;
    private static final int START_NORMAL = 1;
    private static final int START_FORCE = 2;
    private static final int TX_GET_POSITION = 3;
    private static final int TX_GET_MOVE_STATE = 4;
    private static final int POS_DOWN = 1;
    private static final int POS_UP = 0;
    private static final int POS_MID = 2;
    private static final long PRESS_POLL_MS = 250L;
    private static final long PRESS_GRACE_MS = 1500L;
    private static final long PRESS_TOAST_COOLDOWN_MS = 4000L;
    private static final String FRONT_CAMERA_ID = "1";
    private static final long RETRACT_DEBOUNCE_MS = 350L;

    private CameraManager mCm;
    private HandlerThread mThread;
    private Handler mHandler;
    private boolean mCalibrated = false;
    private int mLastDir = -1;
    private long mRaisedAtMs = 0L;
    private long mLastPressToastMs = 0L;
    private SensorManager mSm;
    private Sensor mAccel;
    private long mFreefallStartMs = 0L;
    private final Handler mMainHandler = new Handler(android.os.Looper.getMainLooper());
    private final SensorEventListener mFreefallListener = new SensorEventListener() {
        @Override public void onSensorChanged(SensorEvent event) {
            if (mLastDir != DIR_UP) { mFreefallStartMs = 0L; return; }
            float x = event.values[0], y = event.values[1], z = event.values[2];
            double g = Math.sqrt(x * x + y * y + z * z);
            long now = android.os.SystemClock.uptimeMillis();
            if (g < 2.5) {
                if (mFreefallStartMs == 0L) mFreefallStartMs = now;
                else if (now - mFreefallStartMs >= 120L) {
                    mFreefallStartMs = 0L;
                    Log.w(TAG, "freefall detected -> force retract motor");
                    moveMotor(DIR_DOWN, START_FORCE);
                    mMainHandler.post(new Runnable() { @Override public void run() { Toast.makeText(MotorService.this, "检测到手机跌落，已自动收回前置摄像头", Toast.LENGTH_LONG).show(); } });
                }
            } else {
                mFreefallStartMs = 0L;
            }
        }
        @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {}
    };

    /** unified lift state */
    private boolean frontCameraActive = false;
    private boolean rearTorchOn = false;
    private boolean frontTorchOn = false;
    /** V6-P1.3: rear camera open in camera app + rear flash LED lit (photo flash / in-app torch) */
    private boolean rearCameraActive = false;
    private boolean rearFlashLedOn = false;
    private static final String[] FLASH_LED_NODES = {
        "/sys/class/leds/led:flash_0/brightness", "/sys/class/leds/led:flash_1/brightness",
        "/sys/class/leds/led:torch_0/brightness", "/sys/class/leds/led:torch_1/brightness",
        "/sys/class/leds/led:flash_2/brightness", "/sys/class/leds/led:torch_2/brightness",
        "/sys/class/leds/led:switch_0/brightness", "/sys/class/leds/led:switch_1/brightness",
        "/sys/class/leds/flashlight/brightness" };
    private static final long LED_POLL_MS = 150L;
    private final Runnable mLedPoll = new Runnable() {
        @Override public void run() {
            if (!rearCameraActive) return;
            boolean on = readFlashLed();
            if (on != rearFlashLedOn) { rearFlashLedOn = on; updateMotorState("rear flash LED " + (on ? "on" : "off")); }
            mHandler.postDelayed(this, LED_POLL_MS);
        }
    };
    private boolean readFlashLed() {
        for (String p : FLASH_LED_NODES) {
            try (java.io.BufferedReader r = new java.io.BufferedReader(new java.io.FileReader(p))) {
                String s = r.readLine();
                if (s != null && Integer.parseInt(s.trim()) > 0) return true;
            } catch (Throwable ignored) { }
        }
        return false;
    }

    private int readMotorPosSysfs() {
        try (java.io.BufferedReader r = new java.io.BufferedReader(new java.io.FileReader("/sys/class/motor/position"))) {
            String s = r.readLine();
            return s == null ? -1 : Integer.parseInt(s.trim());
        } catch (Throwable ignored) {
            return -1;
        }
    }

    private int queryMotorInt(int txCode) {
        IBinder b = getMotorBinder();
        if (b == null) return -1;
        Parcel data = Parcel.obtain();
        Parcel reply = Parcel.obtain();
        try {
            data.writeInterfaceToken(MOTOR_DESC);
            b.transact(txCode, data, reply, 0);
            reply.readException();
            return reply.readInt();
        } catch (Throwable ignored) {
            return -1;
        } finally {
            data.recycle();
            reply.recycle();
        }
    }

    private final Runnable mPressPoll = new Runnable() {
        @Override public void run() {
            if (mLastDir != DIR_UP) return;
            long now = android.os.SystemClock.uptimeMillis();
            if (now - mRaisedAtMs >= PRESS_GRACE_MS) {
                int pos = queryMotorInt(TX_GET_POSITION);
                if (pos < 0) pos = readMotorPosSysfs();
                int mv = queryMotorInt(TX_GET_MOVE_STATE);
                // If user manually pushes the fin down while it should be raised (mv==2 moving down or pos==DOWN/MID)
                if (mv == 2 || pos == POS_DOWN || pos == POS_MID) {
                    Log.w(TAG, "force-press detected (pos=" + pos + " mv=" + mv + ") -> retract motor");
                    moveMotor(DIR_DOWN, START_FORCE);
                    if (now - mLastPressToastMs >= PRESS_TOAST_COOLDOWN_MS) {
                        mLastPressToastMs = now;
                        mMainHandler.post(new Runnable() {
                            @Override public void run() {
                                Toast.makeText(MotorService.this, "请勿手动按压前置摄像头，已自动收回以保护电机", Toast.LENGTH_LONG).show();
                            }
                        });
                    }
                    return;
                }
            }
            mHandler.postDelayed(this, PRESS_POLL_MS);
        }
    };

    private final Runnable mRetractRunnable = new Runnable() {
        @Override public void run() {
            if (!isAnyActive()) {
                Log.i(TAG, "all sources idle after debounce -> motor DOWN");
                moveMotor(DIR_DOWN);
            }
        }
    };

    private boolean isAnyActive() {
        return frontCameraActive || rearTorchOn || frontTorchOn || rearFlashLedOn;
    }

    /** Re-evaluate the combined state: raise immediately, retract only after a short debounce. */
    private void updateMotorState(String reason) {
        if (mHandler == null) return;
        mHandler.removeCallbacks(mRetractRunnable);
        if (isAnyActive()) {
            Log.i(TAG, "lift required (" + reason + "): frontCam=" + frontCameraActive
                    + " rearTorch=" + rearTorchOn + " frontTorch=" + frontTorchOn);
            moveMotor(DIR_UP);
        } else {
            Log.i(TAG, "all sources idle (" + reason + "), retract in " + RETRACT_DEBOUNCE_MS + "ms");
            mHandler.postDelayed(mRetractRunnable, RETRACT_DEBOUNCE_MS);
        }
    }

    private IBinder getMotorBinder() {
        try {
            return (IBinder) Class.forName("android.os.ServiceManager")
                .getMethod("getService", String.class).invoke(null, MOTOR_SVC);
        } catch (Throwable t) {
            return null;
        }
    }

    private void moveMotor(int dir) { moveMotor(dir, START_NORMAL); }

    private void moveMotor(int dir, int mode) {
        if (dir == mLastDir) return;
        IBinder b = getMotorBinder();
        if (b == null) {
            Log.w(TAG, "IMotor/default not available");
            return;
        }
        Parcel data = Parcel.obtain();
        Parcel reply = Parcel.obtain();
        try {
            if (!mCalibrated) {
                data.writeInterfaceToken(MOTOR_DESC);
                b.transact(TX_INIT_CAL, data, reply, 0);
                reply.readException();
                data.recycle(); reply.recycle();
                data = Parcel.obtain(); reply = Parcel.obtain();
                mCalibrated = true;
            }
            data.writeInterfaceToken(MOTOR_DESC);
            data.writeInt(dir);
            data.writeInt(mode);
            b.transact(TX_MOVE, data, reply, 0);
            reply.readException();
            mLastDir = dir;
            if (dir == DIR_UP) {
                mRaisedAtMs = android.os.SystemClock.uptimeMillis();
                mHandler.removeCallbacks(mPressPoll);
                mHandler.postDelayed(mPressPoll, PRESS_POLL_MS);
            } else {
                mHandler.removeCallbacks(mPressPoll);
            }
            Log.i(TAG, "motor moved dir=" + dir);
        } catch (Throwable t) {
            Log.w(TAG, "motor transact failed: " + t);
        } finally {
            data.recycle();
            reply.recycle();
        }
    }

    private final CameraManager.AvailabilityCallback mCb = new CameraManager.AvailabilityCallback() {
        @Override public void onCameraUnavailable(String cameraId) {
            if (FRONT_CAMERA_ID.equals(cameraId)) {
                frontCameraActive = true;
                updateMotorState("front camera in use");
            } else if (cameraId != null && !cameraId.equals(FRONT_CAMERA_ID) && cameraId.length() == 1) {
                rearCameraActive = true;               // start watching rear flash LED
                mHandler.removeCallbacks(mLedPoll); mHandler.removeCallbacks(mPressPoll);
                mHandler.post(mLedPoll);
            }
        }
        @Override public void onCameraAvailable(String cameraId) {
            if (FRONT_CAMERA_ID.equals(cameraId)) {
                frontCameraActive = false;
                updateMotorState("front camera released");
            } else if (cameraId != null && cameraId.length() == 1) {
                rearCameraActive = false;
                mHandler.removeCallbacks(mLedPoll);
                rearFlashLedOn = false;
                updateMotorState("rear camera released");
            }
        }
    };

    private final CameraManager.TorchCallback mTorchCb = new CameraManager.TorchCallback() {
        @Override public void onTorchModeChanged(String cameraId, boolean enabled) {
            if (FRONT_CAMERA_ID.equals(cameraId)) {
                frontTorchOn = enabled;
                updateMotorState("front torch " + (enabled ? "on" : "off"));
            } else {
                rearTorchOn = enabled;
                updateMotorState("rear torch " + (enabled ? "on" : "off"));
            }
        }
        @Override public void onTorchModeUnavailable(String cameraId) {
            if (FRONT_CAMERA_ID.equals(cameraId)) {
                frontTorchOn = false;
            } else {
                rearTorchOn = false;
            }
            updateMotorState("torch unavailable (" + cameraId + ")");
        }
    };

    @Override public void onCreate() {
        super.onCreate();
        mThread = new HandlerThread("Op46b1MotorThread");
        mThread.start();
        mHandler = new Handler(mThread.getLooper());
        mCm = (CameraManager) getSystemService(CAMERA_SERVICE);
        mSm = (SensorManager) getSystemService(SENSOR_SERVICE);
        if (mSm != null) {
            mAccel = mSm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER);
            if (mAccel != null) mSm.registerListener(mFreefallListener, mAccel, SensorManager.SENSOR_DELAY_GAME, mHandler);
        }
        if (mCm != null) {
            mCm.registerAvailabilityCallback(mCb, mHandler);
            mCm.registerTorchCallback(mTorchCb, mHandler);
            Log.i(TAG, "registered AvailabilityCallback + TorchCallback (joint state machine)");
        }
    }

    @Override public void onDestroy() {
        if (mSm != null) mSm.unregisterListener(mFreefallListener);
        if (mCm != null) {
            mCm.unregisterAvailabilityCallback(mCb);
            mCm.unregisterTorchCallback(mTorchCb);
        }
        if (mHandler != null) { mHandler.removeCallbacks(mRetractRunnable); mHandler.removeCallbacks(mLedPoll); }
        if (mThread != null) mThread.quitSafely();
        super.onDestroy();
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        return START_STICKY;
    }

    @Override public IBinder onBind(Intent intent) { return null; }
}