package io.github.mattore51.deskterminal;

import android.app.Activity;
import android.os.Bundle;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import com.chaquo.python.Python;

/** Starts the Python server inside the app and shows its page. */
public class MainActivity extends Activity {
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        WebView web = new WebView(this);
        web.setBackgroundColor(0xFF000000);
        web.getSettings().setJavaScriptEnabled(true);
        web.setWebViewClient(new WebViewClient());
        // Keep the page clear of the status bar, the navigation bar and the keyboard.
        android.widget.FrameLayout frame = new android.widget.FrameLayout(this);
        frame.setBackgroundColor(0xFF000000);
        frame.setFitsSystemWindows(true);
        frame.addView(web);
        setContentView(frame);
        web.loadData("<body style='background:#000;color:#ccc;font-family:sans-serif'>Starting...</body>", "text/html", "utf-8");

        new Thread(() -> {
            String page;
            try {
                page = Python.getInstance().getModule("trial").callAttr("start", getFilesDir().getAbsolutePath(),
                        (android.os.SystemClock.elapsedRealtime() - android.os.Process.getStartElapsedRealtime()) / 1000.0).toString();
            } catch (Exception e) {
                String error = android.text.TextUtils.htmlEncode(String.valueOf(e.getMessage()));
                runOnUiThread(() -> web.loadData(android.net.Uri.encode(
                        "<body style='background:#000;color:#f66'><h3>Could not start</h3><pre style='white-space:pre-wrap'>" + error + "</pre></body>"),
                        "text/html", "utf-8"));
                return;
            }
            runOnUiThread(() -> web.loadUrl(page));
        }).start();
    }
}
