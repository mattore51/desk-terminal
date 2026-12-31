package io.github.mattore51.deskterminal;

import android.app.Activity;
import android.app.NotificationManager;
import android.appwidget.AppWidgetManager;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.text.TextUtils;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import com.chaquo.python.Python;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.IOException;
import java.io.FileInputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Starts the terminal inside the app and shows its page, the same one as on the computer. */
public class MainActivity extends Activity {
    private static final int PICK_FILE = 1;
    private static final int SAVE_FILE = 2;
    private static final int ASK_NOTIFY = 3;
    private static final String NOTIFY = "android.permission.POST_NOTIFICATIONS";

    private AndroidUpdates updates;
    private PortfolioSync portfolioSync;
    private final Runnable syncTimer = new Runnable() {
        public void run() {
            if (shown) portfolioSync.tick();
            web.postDelayed(this, 60000);
        }
    };
    WebView web;
    volatile Uri home;       // the terminal's own address, once its server is up: nothing else loads in this WebView
    private FrameLayout frame;
    private ValueCallback<Uri[]> picking;
    private String saving;
    private String opening;  // the page a tapped notification asks for, until the page takes it
    private boolean shown;   // the terminal's page is on screen

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        updates = new AndroidUpdates(this);
        portfolioSync = new PortfolioSync(this);
        web = new WebView(this);
        web.setBackgroundColor(0xFF070604);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMediaPlaybackRequiresUserGesture(false);  // so that a price alert can sound
        // Every frame of this WebView can call this object, so no outside page may ever load here, not even in
        // a frame: see ours(). TradingView's chart has a WebView of its own, in ChartActivity.
        web.addJavascriptInterface(this, "DeskAndroid");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                shown = ours(Uri.parse(url));
                if (shown) updates.check(false);
                if (shown) portfolioSync.tick();
                if (shown) Watch.soon(MainActivity.this);  // the server is up: look, and keep looking later
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                // "data" is the start screen and small pictures; frames of it are stopped by the page's own policy.
                return ours(request.getUrl()) || "data".equals(request.getUrl().getScheme()) ? null : refused();
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri to = request.getUrl();
                if (ours(to)) return false;
                if (!request.isForMainFrame()) return true;
                // Articles and documents open in the phone's browser.
                if ("https".equals(to.getScheme()) || "http".equals(to.getScheme())) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, to));
                    } catch (ActivityNotFoundException e) {
                        Toast.makeText(MainActivity.this, "No browser found", Toast.LENGTH_LONG).show();
                    }
                }
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {  // also shows the page's questions
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> done, FileChooserParams params) {
                if (picking != null) picking.onReceiveValue(null);
                picking = done;
                Intent choose = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                startActivityForResult(choose, PICK_FILE);
                return true;
            }
        });

        // Keep the page clear of the status bar, the navigation bar and the keyboard.
        frame = new FrameLayout(this);
        frame.setBackgroundColor(getSharedPreferences("look", MODE_PRIVATE).getInt("frame", 0xFF100D07));
        frame.setFitsSystemWindows(true);
        frame.addView(web);
        setContentView(frame);
        opening = getIntent().getStringExtra("open");
        welcome();

        new Thread(() -> {
            String page;
            try {
                page = Python.getInstance().getModule("desk_android").callAttr("start", getFilesDir().getAbsolutePath()).toString();
            } catch (Exception e) {
                String error = TextUtils.htmlEncode(String.valueOf(e.getMessage()));
                runOnUiThread(() -> {
                    show("<h3 style='color:#f66'>Could not start</h3><pre style='white-space:pre-wrap'>" + error + "</pre>");
                    File[] backups = updates.backups();
                    if (backups != null && backups.length > 0) updates.exportBackup();
                });
                return;
            }
            runOnUiThread(() -> {
                home = Uri.parse(page);
                web.loadUrl(page);
            });
        }).start();
    }

    @Override
    public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused && shown) {
            updates.check(false);
            portfolioSync.tick();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.post(syncTimer);
    }

    @Override
    protected void onPause() {
        web.removeCallbacks(syncTimer);
        super.onPause();
    }

    @JavascriptInterface
    public void portfolioSync() {
        runOnUiThread(() -> {
            if (shown && hasWindowFocus()) portfolioSync.open();
        });
    }

    @JavascriptInterface
    public int stableBuild() {
        return AndroidUpdates.enabled() ? BuildConfig.VERSION_CODE : 0;
    }

    @JavascriptInterface
    public void checkUpdates(boolean manual) {
        runOnUiThread(() -> { if (shown) updates.check(manual); });
    }

    @JavascriptInterface
    public void exportUpdateBackup() {
        runOnUiThread(() -> { if (shown) updates.exportBackup(); });
    }

    /** Is this the terminal's own server? Another port of the phone may belong to another app. */
    boolean ours(Uri to) {
        Uri known = home;
        return known != null && known.getScheme().equals(to.getScheme()) && known.getEncodedAuthority().equals(to.getEncodedAuthority());
    }

    static WebResourceResponse refused() {
        return new WebResourceResponse("text/plain", "utf-8", 403, "Forbidden", null, new ByteArrayInputStream(new byte[0]));
    }

    /** The same start screen as the computer's window, with the greeting chosen in Customize. */
    private void welcome() {
        try {
            String page = LocalText.read(getAssets().open("welcome.html"));
            try {
                File saved = new File(getFilesDir(), "data/welcome.json");
                JSONArray chosen = new JSONArray(LocalText.read(new FileInputStream(saved)));
                String greeting = cut(chosen.getString(0), 48, "Welcome"), name = cut(chosen.getString(1), 32, "Trader");
                page = page.replace("Welcome <strong>Trader</strong>",
                        TextUtils.htmlEncode(greeting) + " <strong>" + TextUtils.htmlEncode(name) + "</strong>");
            } catch (IOException | JSONException nothingChosen) {
                // the usual greeting stays
            }
            web.loadDataWithBaseURL(null, page, "text/html", "utf-8", null);
        } catch (IOException e) {
            show("<h2>Desk Terminal</h2><p>Loading.</p>");
        }
    }

    private static String cut(String text, int most, String otherwise) {
        String kept = text.trim();
        if (kept.length() > most) kept = kept.substring(0, most);
        return kept.isEmpty() ? otherwise : kept;
    }

    private void show(String body) {
        String html = "<meta name='viewport' content='width=device-width'><body style='background:#070604;color:#ccc;font-family:sans-serif;padding:24px'>" + body;
        web.loadData(Base64.encodeToString(html.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP), "text/html; charset=utf-8", "base64");
    }

    /** Called by the page: the strips around it, behind the phone's own bars, take the theme's colour. */
    @JavascriptInterface
    public void tint(int red, int green, int blue) {
        int colour = 0xFF000000 | red << 16 | green << 8 | blue;
        getSharedPreferences("look", MODE_PRIVATE).edit().putInt("frame", colour).apply();
        runOnUiThread(() -> frame.setBackgroundColor(colour));
    }

    /** Called by the page: TradingView's chart, on a screen that cannot reach this object. */
    @JavascriptInterface
    public void tradingview(String symbol, String zone) {
        Intent chart = ChartActivity.of(this, symbol, zone);
        if (chart != null) runOnUiThread(() -> startActivity(chart));
    }

    /** Called by the page to save an export file where the user chooses. */
    @JavascriptInterface
    public void save(String name, String text) {
        saving = text;
        Intent create = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType("application/json").putExtra(Intent.EXTRA_TITLE, name);
        runOnUiThread(() -> startActivityForResult(create, SAVE_FILE));
    }

    /** Called by the page: the copy button of the import help. */
    @JavascriptInterface
    public void copy(String text) {
        runOnUiThread(() -> getSystemService(ClipboardManager.class)
                .setPrimaryClip(ClipData.newPlainText("Desk Terminal", text)));
    }

    /** A tap on a notification while the app is already open. */
    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        String open = intent.getStringExtra("open");
        if (open == null) return;
        if (shown) web.evaluateJavascript("window.phoneOpen && window.phoneOpen(" + JSONObject.quote(open) + ")", null);
        else opening = open;
    }

    /** Called by the page as it starts: where the tapped notification leads, once. */
    @JavascriptInterface
    public synchronized String takeOpen() {
        String open = opening == null ? "" : opening;
        opening = null;
        return open;
    }

    /** Called by the page: may the app show notifications? */
    @JavascriptInterface
    public boolean canNotify() {
        return getSystemService(NotificationManager.class).areNotificationsEnabled();
    }

    /** Called by the page: ask to show notifications, or open Android's settings if it was refused before. */
    @JavascriptInterface
    public void askNotify() {
        runOnUiThread(() -> {
            Watch.channels(getSystemService(NotificationManager.class));
            SharedPreferences asked = getSharedPreferences("notify", MODE_PRIVATE);
            if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(NOTIFY) != PackageManager.PERMISSION_GRANTED
                    && (!asked.getBoolean("asked", false) || shouldShowRequestPermissionRationale(NOTIFY))) {
                asked.edit().putBoolean("asked", true).apply();
                requestPermissions(new String[]{NOTIFY}, ASK_NOTIFY);
            } else if (!canNotify()) {
                Intent settings = Build.VERSION.SDK_INT >= 26
                        ? new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName())
                        : new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()));
                startActivity(settings);
            }
        });
    }

    /** Called by the page after a change to the alerts or to the news choices. */
    @JavascriptInterface
    public void watch() {
        Watch.soon(this);
    }

    private void notifyChanged() {
        if (shown) web.evaluateJavascript("window.notifyChanged && window.notifyChanged()", null);
        if (shown) Watch.soon(this);
    }

    @Override
    public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(request, permissions, results);
        if (request == ASK_NOTIFY) notifyChanged();
    }

    @Override
    protected void onRestart() {
        super.onRestart();
        notifyChanged();  // perhaps back from Android's settings
    }

    /** Called by the page: offer to put the news widget on the Home screen. */
    @JavascriptInterface
    public void addWidget() {
        runOnUiThread(() -> {
            AppWidgetManager manager = getSystemService(AppWidgetManager.class);
            if (Build.VERSION.SDK_INT < 26 || !manager.isRequestPinAppWidgetSupported()
                    || !manager.requestPinAppWidget(new ComponentName(this, NewsWidget.class), null, null))
                Toast.makeText(this, "Touch and hold the Home screen, then Widgets, Desk Terminal", Toast.LENGTH_LONG).show();
        });
    }

    @Override
    protected void onStop() {
        super.onStop();
        NewsWidget.refresh(this);  // show the choices just made in Customize
        if (shown) Watch.soon(this);
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == AndroidUpdates.SETTINGS) {
            updates.returnedFromSettings();
            return;
        }
        Uri uri = result == RESULT_OK && data != null ? data.getData() : null;
        if (request == PICK_FILE && picking != null) {
            picking.onReceiveValue(uri == null ? null : new Uri[]{uri});
            picking = null;
        } else if (request == SAVE_FILE && saving != null) {
            if (uri != null) {
                try (OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
                    out.write(saving.getBytes(StandardCharsets.UTF_8));
                    Toast.makeText(this, "Saved", Toast.LENGTH_SHORT).show();
                } catch (Exception e) {
                    Toast.makeText(this, "The file could not be saved", Toast.LENGTH_LONG).show();
                }
            }
            saving = null;
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        // First back inside the page; from the first page, leave the terminal running in the background.
        web.evaluateJavascript("window.phoneBack ? window.phoneBack() : false", went -> {
            if (!"true".equals(went)) moveTaskToBack(true);
        });
    }
}
