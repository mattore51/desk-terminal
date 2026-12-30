package io.github.mattore51.deskterminal;

import android.app.Application;
import android.content.Intent;
import android.net.Uri;
import android.webkit.WebSettings;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.RemoteViewsService;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.shadows.ShadowWebView;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

/** Exercises the Android activity and its navigation without fetching a chart or starting Python. */
@RunWith(RobolectricTestRunner.class)
@Config(application = Application.class, sdk = 35)
public class ChartScreenTest {
    @Test
    public void opensWithoutBridgeAndReturnsToDesk() {
        Application app = RuntimeEnvironment.getApplication();
        Intent chart = ChartActivity.of(app, "NASDAQ:TEST", "America/New_York");
        assertNotNull(chart);
        assertEquals(ChartActivity.class.getName(), chart.getComponent().getClassName());
        try (ActivityController<ChartActivity> controller = Robolectric.buildActivity(ChartActivity.class, chart).setup()) {
            ChartActivity screen = controller.get();
            ShadowWebView web = shadowOf(screen.web);
            assertNull(web.getJavascriptInterface("DeskAndroid"));
            assertFalse(screen.web.getSettings().getAllowContentAccess());
            assertFalse(screen.web.getSettings().getAllowFileAccess());
            assertEquals(WebSettings.MIXED_CONTENT_NEVER_ALLOW, screen.web.getSettings().getMixedContentMode());
            Uri uri = Uri.parse(web.getLastLoadedUrl());
            assertEquals("https://s.tradingview.com/widgetembed/", uri.buildUpon().clearQuery().build().toString());
            assertEquals("NASDAQ:TEST", uri.getQueryParameter("symbol"));
            assertEquals("America/New_York", uri.getQueryParameter("timezone"));
            LinearLayout frame = (LinearLayout) screen.web.getParent();
            ((Button) frame.getChildAt(0)).performClick();
            assertTrue(screen.isFinishing());
        }
    }

    @Test
    public void readsWidgetCacheInTestPackage() throws Exception {
        Application app = RuntimeEnvironment.getApplication();
        File cache = new File(app.getFilesDir(), "widget-news.json");
        try (FileOutputStream out = new FileOutputStream(cache)) {
            out.write("{\"items\":[{\"title\":\"Synthetic\",\"symbols\":[\"TEST\"],\"time\":1800000000}]}".getBytes(StandardCharsets.UTF_8));
        }
        NewsService service = Robolectric.buildService(NewsService.class).create().get();
        RemoteViewsService.RemoteViewsFactory rows = service.onGetViewFactory(new Intent());
        rows.onCreate();
        assertEquals(1, rows.getCount());
        assertEquals(app.getPackageName(), rows.getViewAt(0).getPackage());
        assertEquals(R.layout.widget_news_item, rows.getViewAt(0).getLayoutId());
    }

    @Test
    public void restrictsRequestsAndIntentParameters() {
        Application app = RuntimeEnvironment.getApplication();
        assertNull(ChartActivity.of(app, "NASDAQ:TEST&x=1", "Europe/Rome"));
        assertNull(ChartActivity.of(app, "NASDAQ:TEST", "Europe/Rome#x"));
        assertTrue(ChartActivity.allowed(Uri.parse("https://s.tradingview.com/widgetembed/")));
        assertTrue(ChartActivity.allowed(Uri.parse("https://static.tradingview.com:443/a.js")));
        for (String url : new String[]{"http://127.0.0.1:8765/", "https://localhost/", "https://[::1]/",
                "https://127.1/", "https://s.tradingview.com:8765/", "https://s.tradingview.com.example.test/",
                "https://example.test@s.tradingview.com/", "file:///data/x", "content://x/y", "https://example.test/"})
            assertFalse(url, ChartActivity.allowed(Uri.parse(url)));
    }
}
