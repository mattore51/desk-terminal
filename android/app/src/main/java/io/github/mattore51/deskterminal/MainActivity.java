package io.github.mattore51.deskterminal;

import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.text.TextUtils;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import com.chaquo.python.Python;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

import org.json.JSONArray;
import org.json.JSONException;

/** Starts the terminal inside the app and shows its page, the same one as on the computer. */
public class MainActivity extends Activity {
    private static final int PICK_FILE = 1;
    private static final int SAVE_FILE = 2;

    private WebView web;
    private ValueCallback<Uri[]> picking;
    private String saving;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(0xFF0A0E16);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setMediaPlaybackRequiresUserGesture(false);  // so that a price alert can sound
        web.addJavascriptInterface(this, "DeskAndroid");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri to = request.getUrl();
                if ("127.0.0.1".equals(to.getHost())) return false;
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
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(0xFF0A0E16);
        frame.setFitsSystemWindows(true);
        frame.addView(web);
        setContentView(frame);
        welcome();

        new Thread(() -> {
            String page;
            try {
                page = Python.getInstance().getModule("desk_android").callAttr("start", getFilesDir().getAbsolutePath()).toString();
            } catch (Exception e) {
                String error = TextUtils.htmlEncode(String.valueOf(e.getMessage()));
                runOnUiThread(() -> show("<h3 style='color:#f66'>Could not start</h3><pre style='white-space:pre-wrap'>" + error + "</pre>"));
                return;
            }
            runOnUiThread(() -> web.loadUrl(page));
        }).start();
    }

    /** The same start screen as the computer's window, with the greeting chosen in Customize. */
    private void welcome() {
        try (InputStream in = getAssets().open("welcome.html")) {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            byte[] part = new byte[4096];
            for (int n; (n = in.read(part)) > 0; ) bytes.write(part, 0, n);
            String page = bytes.toString("UTF-8");
            try {
                File saved = new File(getFilesDir(), "data/welcome.json");
                JSONArray chosen = new JSONArray(new String(Files.readAllBytes(saved.toPath()), StandardCharsets.UTF_8));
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
        String html = "<meta name='viewport' content='width=device-width'><body style='background:#0a0e16;color:#ccc;font-family:sans-serif;padding:24px'>" + body;
        web.loadData(Base64.encodeToString(html.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP), "text/html; charset=utf-8", "base64");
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
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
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
