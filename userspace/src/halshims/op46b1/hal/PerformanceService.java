package op46b1.hal;

import android.os.*;

/**
 * vendor.oplus.hardware.performance.IPerformance/default, AIDL V2.
 * Prevents liboplusvideoboostservice.so (OplusPerformanceController::initHal) from
 * looping inside mediaserver NPDecoder-CL, fixing Settings->Sound&Vibration and
 * Fingerprint Enrollment ANRs.
 */
final class PerformanceService extends AidlService {
    PerformanceService() {
        super("vendor.oplus.hardware.performance.IPerformance", 2,
              "acb8b4f9dbecfc3818e1b9e0e203b191d2ba7648");
    }

    @Override boolean call(int code, Parcel in, Parcel out, boolean oneway) {
        if (!oneway) {
            out.writeNoException();
            out.writeInt(0);
            out.writeInt(0);
        }
        return true;
    }
}
