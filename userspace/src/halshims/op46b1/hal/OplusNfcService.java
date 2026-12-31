package op46b1.hal;

import android.os.Parcel;

/**
 * OP46B1-M4: lightweight AIDL stub for vendor.oplus.hardware.nfc.IOplusNfc/default
 * so nfc (uid=1027) does not hang or spam ServiceManager lookup failures.
 */
final class OplusNfcService extends AidlService {
    OplusNfcService() {
        super("vendor.oplus.hardware.nfc.IOplusNfc", 1,
              "0000000000000000000000000000000000000000");
    }

    @Override boolean call(int code, Parcel in, Parcel out, boolean oneway) {
        if (oneway) return true;
        out.writeNoException();
        out.writeInt(0);
        return true;
    }
}
