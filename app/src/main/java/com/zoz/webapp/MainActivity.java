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
        @JavascriptInterface public String pkgTime(String pkg) {
            try {
                if (pkg == null || !pkg.matches("[A-Za-z0-9_.]+")) return "0";
                return String.valueOf(getPackageManager().getPackageInfo(pkg, 0).lastUpdateTime);
            } catch (Exception e) { return "0"; }
        }
        @JavascriptInterface public String readApkChunk(int idx, int size) {
            try {
                String us = getSharedPreferences("st", MODE_PRIVATE).getString("apkUri", "");
                if (us.isEmpty() || size <= 0) return "";
                java.io.InputStream in = getContentResolver().openInputStream(Uri.parse(us));
                long skip = (long) idx * size;
                long done = 0;
                while (done < skip) {
                    long k = in.skip(skip - done);
                    if (k <= 0) break;
                    done += k;
                }
                byte[] buf = new byte[size];
                int n = 0;
                int r;
                while (n < size && (r = in.read(buf, n, size - n)) > 0) n += r;
                in.close();
                if (n <= 0) return "";
                return Base64.encodeToString(buf, 0, n, Base64.NO_WRAP);
            } catch (Throwable e) { return ""; }
        }
        @JavascriptInterface public void stageAppend(String key, String b64, boolean reset) {
            try {
                java.io.File f = new java.io.File(getCacheDir(), "stage_" + String.valueOf(key).replaceAll("[^A-Za-z0-9_]", "") + ".apk");
                if (reset && f.exists()) f.delete();
                java.io.FileOutputStream fo = new java.io.FileOutputStream(f, true);
                fo.write(Base64.decode(b64, Base64.NO_WRAP));
                fo.close();
            } catch (Throwable e) {}
        }
        @JavascriptInterface public void stageUse(String key) {
            java.io.File f = new java.io.File(getCacheDir(), "stage_" + String.valueOf(key).replaceAll("[^A-Za-z0-9_]", "") + ".apk");
            getSharedPreferences("st", MODE_PRIVATE).edit().putString("apkUri", Uri.fromFile(f).toString()).putString("apkName", f.getName()).putLong("apkSize", f.length()).apply();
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
            if (url == null || !url.startsWith("https://api.onesignal.com/") || cb == null || !cb.matches("[A-Za-z0-9_]+")) return;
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
        boolean zipApp = false;
        try { getAssets().open("zipapp.flag").close(); zipApp = true; } catch (Exception e) {}
        final androidx.webkit.WebViewAssetLoader loader = zipApp ? new androidx.webkit.WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", new androidx.webkit.WebViewAssetLoader.AssetsPathHandler(this)).build() : null;
        w.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                if (loader != null) return loader.shouldInterceptRequest(r.getUrl());
                return null;
            }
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
        w.loadUrl(zipApp ? "https://appassets.androidplatform.net/assets/index.html" : "file:///android_asset/index.html");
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
        if (rq == 78) {
            if (rs == RESULT_OK && d != null && d.getData() != null) {
                Uri u = d.getData();
                try { getContentResolver().takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (Exception e) {}
                String name = "app.apk";
                long size = 0;
                Cursor cu = getContentResolver().query(u, null, null, null, null);
                try {
                    if (cu != null && cu.moveToFirst()) {
                        int ni = cu.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                        int si = cu.getColumnIndex(OpenableColumns.SIZE);
                        if (ni >= 0 && !cu.isNull(ni)) name = cu.getString(ni);
                        if (si >= 0 && !cu.isNull(si)) size = cu.getLong(si);
                    }
                } finally { if (cu != null) cu.close(); }
                getSharedPreferences("st", MODE_PRIVATE).edit().putString("apkUri", u.toString()).putString("apkName", name).putLong("apkSize", size).apply();
                js("window.apkPicked&&apkPicked(" + JSONObject.quote(name) + "," + size + ")");
            }
            return;
        }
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
