package com.hitel.life;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import androidx.webkit.WebViewAssetLoader;
import java.util.HashMap;
import java.util.Map;

public final class MainActivity extends Activity {
    private static final int PICK_FILE = 4102;
    private static final String ASSET_HOST = "appassets.androidplatform.net";
    private static final Map<String,String> APPS = new HashMap<>();
    static {
        APPS.put("naver_map","com.nhn.android.nmap");
        APPS.put("kakao_t","com.kakao.taxi");
        APPS.put("baemin","com.sampleapp");
        APPS.put("coupang","com.coupang.mobile");
        APPS.put("airbnb","com.airbnb.android");
        APPS.put("translate","com.google.android.apps.translate");
        APPS.put("kakao_talk","com.kakao.talk");
        APPS.put("trip","ctrip.english");
    }

    private WebView web;
    private ValueCallback<Uri[]> fileCallback;
    private WebViewAssetLoader assetLoader;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(Color.rgb(36,85,217));
        getWindow().setNavigationBarColor(Color.WHITE);
        if (android.os.Build.VERSION.SDK_INT >= 26)
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);

        assetLoader = new WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
            .build();

        web = new WebView(this);
        web.setId(R.id.hitel_webview);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(true);
        s.setSupportZoom(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.addJavascriptInterface(new NativeBridge(), "HitelBridge");
        web.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                return assetLoader.shouldInterceptRequest(r.getUrl());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return openExternal(r.getUrl());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView v, String url) {
                return openExternal(Uri.parse(url));
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = callback;
                Intent pick = new Intent(Intent.ACTION_GET_CONTENT);
                pick.addCategory(Intent.CATEGORY_OPENABLE);
                pick.setType("*/*");
                pick.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"application/json","text/plain","application/octet-stream"});
                try {
                    startActivityForResult(Intent.createChooser(pick, "HITEL 데이터 파일 선택"), PICK_FILE);
                } catch (ActivityNotFoundException e) {
                    fileCallback = null;
                    callback.onReceiveValue(null);
                    Toast.makeText(MainActivity.this, "파일 선택 앱을 찾을 수 없습니다.", Toast.LENGTH_SHORT).show();
                }
                return true;
            }
        });
        web.setBackgroundColor(Color.WHITE);
        setContentView(web);
        web.loadUrl("https://" + ASSET_HOST + "/assets/www/life.html");
    }

    private boolean openExternal(Uri uri) {
        String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase();
        String host = uri.getHost() == null ? "" : uri.getHost().toLowerCase();
        if ("https".equals(scheme) && ASSET_HOST.equals(host)) return false;
        if ("https".equals(scheme) || "http".equals(scheme) || "tel".equals(scheme)
                || "mailto".equals(scheme) || "nmap".equals(scheme) || "market".equals(scheme)) {
            try { startActivity(new Intent(Intent.ACTION_VIEW, uri)); }
            catch (ActivityNotFoundException e) {
                Toast.makeText(this, "연결할 앱을 찾을 수 없습니다.", Toast.LENGTH_SHORT).show();
            }
        }
        return true;
    }

    private void launchApp(String key, String fallbackUrl) {
        String pkg = APPS.get(key);
        if (pkg != null) {
            Intent launch = getPackageManager().getLaunchIntentForPackage(pkg);
            if (launch != null) {
                try { startActivity(launch); return; } catch (ActivityNotFoundException ignored) { }
            }
        }
        if (fallbackUrl != null) {
            Uri fallback = Uri.parse(fallbackUrl);
            if ("https".equalsIgnoreCase(fallback.getScheme())) {
                try { startActivity(new Intent(Intent.ACTION_VIEW, fallback)); return; }
                catch (ActivityNotFoundException ignored) { }
            }
        }
        Toast.makeText(this, "연결할 앱이나 웹 서비스를 찾을 수 없습니다.", Toast.LENGTH_SHORT).show();
    }

    private final class NativeBridge {
        @JavascriptInterface public void openApp(String key, String fallbackUrl) {
            runOnUiThread(() -> launchApp(key, fallbackUrl));
        }
        @JavascriptInterface public String appVersion() { return BuildConfig.VERSION_NAME; }
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == PICK_FILE && fileCallback != null) {
            Uri[] result = resultCode == RESULT_OK && data != null && data.getData() != null
                ? new Uri[]{data.getData()} : null;
            fileCallback.onReceiveValue(result);
            fileCallback = null;
        }
    }

    @Override public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        if (web != null) {
            web.removeJavascriptInterface("HitelBridge");
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
