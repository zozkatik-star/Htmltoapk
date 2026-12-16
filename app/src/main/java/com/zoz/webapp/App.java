package com.zoz.webapp;

import android.app.Application;
import com.onesignal.OneSignal;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class App extends Application {
    static final String DEFAULT_ID = "49a42bda-59e4-4798-9e34-2f4ba9aa29b0";

    String findId() {
        try {
            InputStream in;
            try { in = getAssets().open("index.html"); }
            catch (java.io.IOException e) { in = getAssets().open("www/index.php"); }
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[8192];
            int n;
            while ((n = in.read(b)) > 0 && o.size() < 300000) o.write(b, 0, n);
            in.close();
            Matcher m = Pattern.compile("name=[\"']onesignal-app-id[\"'][^>]*content=[\"']([0-9a-fA-F-]{36})[\"']").matcher(o.toString("UTF-8"));
            if (m.find()) return m.group(1);
        } catch (Exception e) {}
        return DEFAULT_ID;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        OneSignal.initWithContext(this, findId());
    }
}
