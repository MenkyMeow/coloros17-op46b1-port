package op46b1.hal;

import android.os.*;

/**
 * vendor.oplus.hardware.sendextcamcmd.ISendExtCamCmdService/default, AIDL V2.
 * Eliminates the 15s (3x5s) cameraserver wait stall on OP46B1.
 * Methods: sendOplusExtCamCmd(ExtCamCmd) -> int, readOplusExtCamCmd(ExtCamCmd) -> String
 */
final class SendExtCamCmdService extends AidlService {
    SendExtCamCmdService() {
        super("vendor.oplus.hardware.sendextcamcmd.ISendExtCamCmdService", 2,
              "610f61216467101421d18beba7b78d65eece7966");
    }

    @Override boolean call(int code, Parcel in, Parcel out, boolean oneway) {
        if (oneway) return true;
        out.writeNoException();
        if (code == 1) {
            out.writeInt(0);
        } else {
            out.writeString("");
        }
        return true;
    }
}
