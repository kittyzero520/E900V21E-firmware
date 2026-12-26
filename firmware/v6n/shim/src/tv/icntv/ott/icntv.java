package tv.icntv.ott;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.os.Bundle;

/**
 * Compatibility shim for Skyworth/ICNTV ROMs whose ActivityManagerService
 * hardcodes the home activity to tv.icntv.ott/.icntv.
 * It simply forwards to the real ATV launcher (Aerial) and finishes.
 */
public class icntv extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        try {
            Intent i = new Intent(Intent.ACTION_MAIN);
            i.addCategory(Intent.CATEGORY_HOME);
            i.setComponent(new ComponentName("app.orchard.tv", "app.orchard.tv.MainActivity"));
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            startActivity(i);
        } catch (Throwable t) {
            // keep silent; finish() below closes the trampoline
        }
        finish();
    }
}
