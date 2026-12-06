package com.zoz.webapp;

import android.app.Activity;
import android.app.DownloadManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.webkit.JavascriptInterface;
import android.webkit.DownloadListener;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import com.onesignal.Continue;
import com.onesignal.OneSignal;
import com.onesignal.notifications.INotificationClickEvent;
import com.onesignal.notifications.INotificationClickListener;
import java.util.HashMap;
import org.json.JSONObject;

public class MainActivity extends Activity {
    WebView w;
    DownloadManager dm;
    ValueCallback<Uri[]> fcb;
    String pendingApp = "";
    final HashMap<Long, String> ids = new HashMap<>();

    void js(final String code) {
        runOnUiThread(new Runnable() { public void run() { w.evaluateJavascript(code, null); } });
    }

    class Bridge {
        @JavascriptInterface public void download(final String url, final String name, final String id) {
            runOnUiThread(new Runnable() { public void run() { startDl(url, name, id); } });
        }
        @JavascriptInterface public void share(String text) {
            Intent i = new Intent(Intent.ACTION_SEND);
            i.setType("text/plain");
            i.putExtra(Intent.EXTRA_TEXT, text);
            Intent c = Intent.createChooser(i, "مشاركة");
            c.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(c);
        }
        @JavascriptInterface public void tag(String k, String v) { OneSignal.getUser().addTag(k, v); }
        @JavascriptInterface public void push(boolean on) {
            if (on) OneSignal.getUser().getPushSubscription().optIn();
            else OneSignal.getUser().getPushSubscription().optOut();
        }
        @JavascriptInterface public String pending() { String p = pendingApp; pendingApp = ""; return p; }
        @JavascriptInterface public void post(final String url, final String auth, final String body, final String cb) {
            if (url == null || !url.startsWith("https://api.onesignal.com/") || cb == null || !cb.matches("[A-Za-z_][A-Za-z0-9_]*")) return;
            new Thread(new Runnable() {
                public void run() {
                    int code = -1;
                    String res;
                    try {
                        java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(url).openConnection();
                        c.setRequestMethod("POST");
                        c.setConnectTimeout(20000);
                        c.setReadTimeout(30000);
                        c.setDoOutput(true);
                        c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                        c.setRequestProperty("Authorization", auth);
                        java.io.OutputStream os = c.getOutputStream();
                        os.write(body.getBytes("UTF-8"));
                        os.close();
                        code = c.getResponseCode();
                        java.io.InputStream is = code >= 400 ? c.getErrorStream() : c.getInputStream();
                        StringBuilder sb = new StringBuilder();
                        if (is != null) {
                            java.io.BufferedReader br = new java.io.BufferedReader(new java.io.InputStreamReader(is, "UTF-8"));
                            String line;
                            while ((line = br.readLine()) != null) sb.append(line);
                            br.close();
                        }
                        res = sb.toString();
                    } catch (Exception e) {
                        code = -1;
                        res = "ERR:" + e.getClass().getSimpleName() + " " + e.getMessage();
                    }
                    try {
                        JSONObject o = new JSONObject();
                        o.put("code", code);
                        o.put("body", res);
                        js("window." + cb + "&&" + cb + "(" + JSONObject.quote(o.toString()) + ")");
                    } catch (Exception e) {}
                }
            }).start();
        }
    }

    void startDl(String url, final String name, final String id) {
        try {
            DownloadManager.Request r = new DownloadManager.Request(Uri.parse(url));
            r.setTitle(name);
            r.setDescription("جاري تحميل التطبيق");
            boolean file = id.equals("file");
            if (!file) r.setMimeType("application/vnd.android.package-archive");
            r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            r.setDestinationInExternalFilesDir(this, Environment.DIRECTORY_DOWNLOADS, file ? URLUtil.guessFileName(url, null, null) : id + "_" + System.currentTimeMillis() + ".apk");
            final long did = dm.enqueue(r);
            ids.put(did, id);
            new Thread(new Runnable() {
                public void run() {
                    int miss = 0;
                    boolean go = true;
                    while (go && miss < 20) {
                        Cursor c = dm.query(new DownloadManager.Query().setFilterById(did));
                        if (c != null && c.moveToFirst()) {
                            miss = 0;
                            int s = c.getInt(c.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS));
                            long done = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR));
                            long tot = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_TOTAL_SIZE_BYTES));
                            int pct = tot > 0 ? (int) (done * 100 / tot) : 0;
                            if (s == DownloadManager.STATUS_SUCCESSFUL || s == DownloadManager.STATUS_FAILED) go = false;
                            js("window.dlp&&dlp('" + id + "'," + pct + "," + s + ")");
                        } else miss++;
                        if (c != null) c.close();
                        try { Thread.sleep(400); } catch (Exception e) {}
                    }
                }
            }).start();
        } catch (Exception e) {
            js("window.dlp&&dlp('" + id + "',0,16)");
        }
    }

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        dm = (DownloadManager) getSystemService(Context.DOWNLOAD_SERVICE);
        w = new WebView(this);
        setContentView(w);
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        w.addJavascriptInterface(new Bridge(), "Android");
        w.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String ua, String cd, String mime, long len) {
                boolean apk = url.toLowerCase().contains(".apk") || (mime != null && mime.contains("android.package-archive"));
                startDl(url, URLUtil.guessFileName(url, cd, mime), apk ? "apk" : "file");
            }
        });
        w.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (fcb != null) fcb.onReceiveValue(null);
                fcb = cb;
                try { startActivityForResult(p.createIntent(), 77); }
                catch (Exception e) { fcb = null; return false; }
                return true;
            }
        });
        w.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                String sc = u.getScheme();
                if ("http".equals(sc) || "https".equals(sc) || "file".equals(sc)) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (Exception e) {}
                return true;
            }
        });
        BroadcastReceiver rc = new BroadcastReceiver() {
            @Override
            public void onReceive(Context c, Intent i) {
                long did = i.getLongExtra(DownloadManager.EXTRA_DOWNLOAD_ID, -1);
                if (!ids.containsKey(did) || "file".equals(ids.get(did))) return;
                Uri u = dm.getUriForDownloadedFile(did);
                if (u == null) return;
                Intent in = new Intent(Intent.ACTION_VIEW);
                in.setDataAndType(u, "application/vnd.android.package-archive");
                in.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                try { startActivity(in); } catch (Exception e) {}
            }
        };
        IntentFilter f = new IntentFilter(DownloadManager.ACTION_DOWNLOAD_COMPLETE);
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(rc, f, Context.RECEIVER_EXPORTED);
        else registerReceiver(rc, f);
        w.loadUrl("file:///android_asset/index.html");
        OneSignal.getNotifications().requestPermission(false, Continue.none());
        OneSignal.getNotifications().addClickListener(new INotificationClickListener() {
            @Override
            public void onClick(INotificationClickEvent e) {
                JSONObject d = e.getNotification().getAdditionalData();
                if (d != null) {
                    String id = d.optString("appId", "");
                    if (!id.isEmpty()) {
                        pendingApp = id;
                        js("window.openApp&&openApp('" + id + "')");
                    }
                }
            }
        });
    }

    @Override
    protected void onActivityResult(int rq, int rs, Intent d) {
        if (rq == 77 && fcb != null) {
            fcb.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(rs, d));
            fcb = null;
        } else super.onActivityResult(rq, rs, d);
    }

    @Override
    public void onBackPressed() {
        w.evaluateJavascript("(window.onBack?onBack():false)", new ValueCallback<String>() {
            public void onReceiveValue(String v) {
                if ("true".equals(v)) return;
                if (w.canGoBack()) w.goBack(); else finish();
            }
        });
    }
}
