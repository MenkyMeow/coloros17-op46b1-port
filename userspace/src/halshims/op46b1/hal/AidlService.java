package op46b1.hal;

import android.os.*;
import java.util.*;

abstract class AidlService extends Binder {
    static final int META_HASH = 16777214, META_VERSION = 16777215;
    final String descriptor, hash;
    final int version;

    AidlService(String descriptor, int version, String hash) {
        this.descriptor = descriptor;
        this.version = version;
        this.hash = hash;
        attachInterface(null, descriptor);
    }

    String name() { return descriptor + "/default"; }

    abstract boolean call(int code, Parcel in, Parcel out, boolean oneway) throws RemoteException;

    @Override protected boolean onTransact(int code, Parcel in, Parcel out, int flags) throws RemoteException {
        if (code == INTERFACE_TRANSACTION) { out.writeString(descriptor); return true; }
        if (code == META_HASH || code == META_VERSION) {
            in.enforceInterface(descriptor);
            out.writeNoException();
            if (code == META_HASH) out.writeString(hash); else out.writeInt(version);
            return true;
        }
        if (code < FIRST_CALL_TRANSACTION || code > LAST_CALL_TRANSACTION)
            return super.onTransact(code, in, out, flags);
        in.enforceInterface(descriptor);
        boolean oneway = (flags & FLAG_ONEWAY) != 0;
        try {
            boolean handled = call(code, in, out, oneway);
            if (handled && !oneway && out.dataSize() == 0) out.writeNoException();
            return handled;
        } catch (IllegalArgumentException | IllegalStateException | BadParcelableException e) {
            Log.w(descriptor, "code " + code + ": " + e);
            if (!oneway) { out.setDataPosition(0); out.setDataSize(0); out.writeException(e); }
            return true;
        }
    }

    static final class Log {
        private static final Map<String, Long> last = new HashMap<>();
        static synchronized void w(String key, String msg) {
            long now = SystemClock.elapsedRealtime();
            Long t = last.get(key);
            if (t != null && now - t < 60000) return;
            last.put(key, now);
            android.util.Log.w("op46b1.hal", key + ": " + msg);
        }
    }
}
