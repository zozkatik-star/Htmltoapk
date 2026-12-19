package com.zoz.webapp;

import android.app.Activity;
import android.app.DownloadManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.provider.OpenableColumns;
import android.util.Base64;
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
import android.webkit.WebResourceResponse;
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
        @JavascriptInterface public void pickApk() {
            runOnUiThread(new Runnable() { public void run() {
                try {
                    Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                    i.addCategory(Intent.CATEGORY_OPENABLE);
                    i.setType("*/*");
                    startActivityForResult(i, 78);
                } catch (Exception e) {
                    js("window.toast&&toast('تعذر فتح مدير الملفات')");
                }
            } });
        }
        @JavascriptInterface public String apkInfo() {
            SharedPreferences p = getSharedPreferences("st", MODE_PRIVATE);
            if (p.getString("apkUri", "").isEmpty()) return "";
            return "{\"name\":" + JSONObject.quote(p.getString("apkName", "")) + ",\"size\":" + p.getLong("apkSize", 0) + "}";
        }
        @JavascriptInterface public void openUrl(final String url) {
            if (url == null || !(url.startsWith("https://") || url.startsWith("http://"))) return;
            runOnUiThread(new Runnable() { public void run() {
                try { Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url)); i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK); startActivity(i); } catch (Exception e) {}
            } });
        }
        @JavascriptInterface public String pkgVer(String pkg) {
            try {
                if (pkg == null || !pkg.matches("[A-Za-z0-9_.]+")) return "";
                String v = getPackageManager().getPackageInfo(pkg, 0).versionName;
                return v == null ? "installed" : v;
            } catch (Exception e) { return ""; }
        }
        @JavascriptInterface public void uninstall(final String pkg) {
            if (pkg == null || !pkg.matches("[A-Za-z0-9_.]+")) return;
            runOnUiThread(new Runnable() { public void run() {
                try { Intent i = new Intent(Intent.ACTION_DELETE, Uri.parse("package:" + pkg)); i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK); startActivity(i); } catch (Exception e) {}
            } });
        }
        @JavascriptInterface public void clearApk() {
            getSharedPreferences("st", MODE_PRIVATE).edit().clear().apply();
        }
        String ghCall(String method, String url, String token, String ctype, byte[] body, int[] code, boolean prog) throws Exception {
            java.net.HttpURLConnection h = (java.net.HttpURLConnection) new java.net.URL(url).openConnection();
            h.setRequestMethod(method);
            h.setConnectTimeout(30000);
            h.setReadTimeout(180000);
            h.setRequestProperty("Authorization", "Bearer " + token);
            h.setRequestProperty("Accept", "application/vnd.github+json");
            h.setRequestProperty("User-Agent", "StoreApp");
            if (body != null) {
                h.setDoOutput(true);
                h.setRequestProperty("Content-Type", ctype);
                h.setFixedLengthStreamingMode(body.length);
                java.io.OutputStream os = h.getOutputStream();
                int chunk = 32768;
                int last = -1;
                for (int off = 0; off < body.length; off += chunk) {
                    int len = Math.min(chunk, body.length - off);
                    os.write(body, off, len);
                    if (prog) {
                        int pct = (int) ((long) (off + len) * 100 / body.length);
                        if (pct != last) { last = pct; js("window.apkProg&&apkProg(" + pct + ")"); }
                    }
                }
                os.close();
            }
            code[0] = h.getResponseCode();
            java.io.InputStream in = code[0] >= 400 ? h.getErrorStream() : h.getInputStream();
            String out = "";
            if (in != null) {
                java.io.ByteArrayOutputStream ro = new java.io.ByteArrayOutputStream();
                byte[] b2 = new byte[4096];
                int m;
                while ((m = in.read(b2)) > 0) ro.write(b2, 0, m);
                out = ro.toString("UTF-8");
                in.close();
            }
            h.disconnect();
            return out;
        }
        @JavascriptInterface public void uploadApk(final String token, final String repo, final String path, final String cb) {
            if (cb == null || !cb.matches("[A-Za-z0-9_]+") || repo == null || !repo.matches("[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+") || path == null || !path.matches("[A-Za-z0-9_./-]+")) return;
            new Thread(new Runnable() {
                public void run() {
                    int[] code = new int[] { -1 };
                    String out = "";
                    try {
                        String us = getSharedPreferences("st", MODE_PRIVATE).getString("apkUri", "");
                        if (us.isEmpty()) throw new Exception("لا يوجد ملف APK مختار");
                        java.io.InputStream in0 = getContentResolver().openInputStream(Uri.parse(us));
                        java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
                        byte[] buf = new byte[65536];
                        int n;
                        while ((n = in0.read(buf)) > 0) {
                            bo.write(buf, 0, n);
                            if (bo.size() > 80 * 1024 * 1024) throw new Exception("الملف أكبر من 80MB");
                        }
                        in0.close();
                        byte[] data = bo.toByteArray();
                        bo = null;
                        if (data.length == 0) throw new Exception("الملف فاضي");
                        String pkgName = "";
                        String vname = "";
                        try {
                            java.io.File tf = new java.io.File(getCacheDir(), "chk.apk");
                            java.io.FileOutputStream fo = new java.io.FileOutputStream(tf);
                            fo.write(data);
                            fo.close();
                            android.content.pm.PackageInfo pi = getPackageManager().getPackageArchiveInfo(tf.getAbsolutePath(), 0);
                            if (pi != null) { pkgName = pi.packageName; vname = pi.versionName == null ? "" : pi.versionName; }
                            tf.delete();
                        } catch (Throwable e2) {}
                        String name = path.substring(path.lastIndexOf('/') + 1);
                        String tag = "store-" + System.currentTimeMillis();
                        String rel = ghCall("POST", "https://api.github.com/repos/" + repo + "/releases", token, "application/json",
                            ("{\"tag_name\":\"" + tag + "\",\"name\":\"store apk\",\"body\":\"uploaded from store\"}").getBytes("UTF-8"), code, false);
                        if (code[0] != 201) {
                            out = rel;
                        } else {
                            long rid = new JSONObject(rel).getLong("id");
                            String res = ghCall("POST", "https://uploads.github.com/repos/" + repo + "/releases/" + rid + "/assets?name=" + name, token,
                                "application/vnd.android.package-archive", data, code, true);
                            if (code[0] == 201) {
                                out = "{\"content\":{\"download_url\":" + JSONObject.quote(new JSONObject(res).getString("browser_download_url")) + ",\"pkg\":" + JSONObject.quote(pkgName) + ",\"vname\":" + JSONObject.quote(vname) + ",\"size\":" + data.length + "}}";
                            } else {
                                out = res;
                            }
                        }
                    } catch (Throwable e) {
                        out = "{\"error\":" + JSONObject.quote(String.valueOf(e.getMessage())) + "}";
                    }
                    js("window." + cb + "&&" + cb + "(" + code[0] + "," + JSONObject.quote(out) + ")");
                }
            }).start();
        }
        @JavascriptInterface public void post(final String url, final String auth, final String body, final String cb) {
            if (url == null || !url.startsWith|| cb == null || !cb.matches("[A-Za-z0-9_]+")) return;
            new Thread(new Runnable() {
                public void run() {
                    int code = -1;
                    String out = "";
                    try {
                        java.net.HttpURLConnection h = (java.net.HttpURLConnection) new java.net.URL(url).openConnection();
                        h.setRequestMethod("POST");
                        h.setConnectTimeout(20000);
                        h.setReadTimeout(30000);
                        h.setDoOutput(true);
                        h.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                        h.setRequestProperty("Authorization", auth);
                        java.io.OutputStream os = h.getOutputStream();
                        os.write(body.getBytes("UTF-8"));
                        os.close();
                        code = h.getResponseCode();
                        java.io.InputStream in = code >= 400 ? h.getErrorStream() : h.getInputStream();
                        if (in != null) {
                            java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
                            byte[] b = new byte[4096];
                            int n;
                            while ((n = in.read(b)) > 0) bo.write(b, 0, n);
                            out = bo.toString("UTF-8");
                            in.close();
                        }
                    } catch (Exception e) {
                        out = "{\"error\":" + JSONObject.quote(String.valueOf(e.getMessage())) + "}";
                    }
                    js("window." + cb + "&&" + cb + "(" + code + "," + JSONObject.quote(out) + ")");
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
                            long done = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_BYTES_DOWNLOAD