package com.zoz.webapp;

import android.app.Application;
import com.onesignal.OneSignal;

public class App extends Application {
    static final String ONESIGNAL_APP_ID = "49a42bda-59e4-4798-9e34-2f4ba9aa29b0";

    @Override
    public void onCreate() {
        super.onCreate();
        OneSignal.initWithContext(this, ONESIGNAL_APP_ID);
    }
}
