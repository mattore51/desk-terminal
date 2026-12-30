package io.github.mattore51.deskterminal;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.CookieManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;

import java.util.regex.Pattern;

/**
 * TradingView's chart on a screen of its own.
 *
 * Android gives an object added with addJavascriptInterface to every frame of its WebView, whoever wrote the
 * frame. So TradingView never shares a WebView with DeskAndroid: it runs in this one, which must never have
 * a native interface, nor a way to the terminal's local server.
 */
public class ChartActivity extends Activity {
    private static final String HOST = "s.tradingview.com";
    private static final Pattern SYMBOL = Pattern.compile("[A-Z0-9_]{1,20}:[A-Z0-9._!]{1,30}");
    private static final Pattern ZONE = Pattern.compile("[A-Za-z0-9_+/-]{1,60}");

    WebView web;

    /** The screen for one symbol, or null when the request is not a plain symbol and time zone. */
    static Intent of(Context context, String symbol, String zone) {
        if (symbol == null || zone == null || !SYMBOL.matcher(symbol).matches() || !ZONE.matcher(zone).matches()) return null;
        return new Intent(context, ChartActivity.class).putExtra("symbol", symbol).putExtra("zone", zone);
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(0xFF070604);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return allowed(request.getUrl()) ? null : MainActivity.refused();
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri to = request.getUrl();
                if (!request.isForMainFrame()) return !allowed(to);
                if (allowed(to) && HOST.equals(to.getHost())) return false;
                if (allowed(to) && "https".equals(to.getScheme()) && request.hasGesture()) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, to));
                    } catch (ActivityNotFoundException e) {
                        // no browser: stay on the chart
                    }
                }
                return true;
            }
        });

        Button back = new Button(this, null, android.R.attr.borderlessButtonStyle);
        back.setText(R.string.chart_back);
        back.setAllCaps(false);
        back.setOnClickListener(pressed -> finish());
        LinearLayout frame = new LinearLayout(this);
        frame.setOrientation(LinearLayout.VERTICAL);
        frame.setBackgroundColor(getSharedPreferences("look", MODE_PRIVATE).getInt("frame", 0xFF100D07));
        frame.setFitsSystemWindows(true);
        frame.addView(back, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        frame.addView(web, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));
        setContentView(frame);

        web.loadUrl(new Uri.Builder().scheme("https").authority(HOST).path("widgetembed/")
                .appendQueryParameter("symbol", getIntent().getStringExtra("symbol"))
                .appendQueryParameter("interval", "D").appendQueryParameter("theme", "dark")
                .appendQueryParameter("style", "1").appendQueryParameter("locale", "en")
                .appendQueryParameter("timezone", getIntent().getStringExtra("zone"))
                .appendQueryParameter("hidesidetoolbar", "0").appendQueryParameter("withdateranges", "1")
                .appendQueryParameter("symboledit", "0").appendQueryParameter("saveimage", "0").build().toString());
    }

    /** Only the chart provider on standard HTTPS and resources made inside the chart. */
    static boolean allowed(Uri to) {
        String scheme = to.getScheme(), host = to.getHost();
        if ("data".equals(scheme) || "blob".equals(scheme) || "about".equals(scheme)) return true;
        if (!"https".equals(scheme) || host == null || !host.matches("[a-zA-Z0-9.-]+")) return false;
        String authority = to.getEncodedAuthority();
        if (!host.equals(authority) && !(host + ":443").equals(authority)) return false;
        return host.equals("tradingview.com") || host.endsWith(".tradingview.com")
                || host.equals("tradingview-widget.com") || host.endsWith(".tradingview-widget.com");
    }

    @Override
    protected void onPause() {
        super.onPause();
        web.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }
}
