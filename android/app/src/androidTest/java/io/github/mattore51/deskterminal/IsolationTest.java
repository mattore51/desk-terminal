package io.github.mattore51.deskterminal;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.app.Instrumentation;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/** No outside page, in a frame or not, may reach the app's methods. Only made up pages, served by this test. */
@RunWith(AndroidJUnit4.class)
public class IsolationTest {
    private static final long WAIT = 180_000;  // an emulator without acceleration is very slow
    /** An outside page: tells its server whether it can see the app, and tries to use it. */
    private static final String ATTACK = "<script>var n = typeof DeskAndroid;"
            + "try { DeskAndroid.tint(1, 2, 3) } catch (e) {}"
            + "new Image().src = '/saw-' + n;</script>";

    private final Instrumentation phone = InstrumentationRegistry.getInstrumentation();
    private final Context app = phone.getTargetContext();
    private final List<String> asked = new CopyOnWriteArrayList<>();
    private ServerSocket outside;

    /** What the old layout gave to every frame. */
    public static class Bridge {
        volatile boolean called;

        @JavascriptInterface
        public void tint(int red, int green, int blue) {
            called = true;
        }
    }

    @Before
    public void serve() throws Exception {
        outside = new ServerSocket(0, 20, InetAddress.getByName("127.0.0.1"));
        Thread server = new Thread(() -> {
            while (!outside.isClosed()) {
                try (Socket one = outside.accept()) {
                    one.setSoTimeout(5000);
                    String line = new BufferedReader(new InputStreamReader(one.getInputStream())).readLine();
                    if (line == null) continue;
                    String path = line.split(" ")[1];
                    asked.add(path);
                    String page = path.equals("/attack") ? ATTACK : "";
                    byte[] body = page.getBytes(StandardCharsets.UTF_8);
                    one.getOutputStream().write(("HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\nContent-Length: "
                            + body.length + "\r\n\r\n").getBytes(StandardCharsets.UTF_8));
                    one.getOutputStream().write(body);
                    one.getOutputStream().flush();
                } catch (Exception closed) {
                    // the next one
                }
            }
        });
        server.setDaemon(true);
        server.start();
    }

    @After
    public void stop() throws Exception {
        outside.close();
    }

    private String attack() {
        return "http://127.0.0.1:" + outside.getLocalPort() + "/attack";
    }

    private interface Check {
        boolean met() throws Exception;
    }

    private void until(String what, Check check) throws Exception {
        long end = System.currentTimeMillis() + WAIT;
        while (!check.met()) {
            assertTrue("Never happened: " + what + ". Asked: " + asked, System.currentTimeMillis() < end);
            Thread.sleep(250);
        }
    }

    private String run(WebView web, String script) throws Exception {
        AtomicReference<String> answer = new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);
        phone.runOnMainSync(() -> web.evaluateJavascript(script, value -> {
            answer.set(value);
            done.countDown();
        }));
        assertTrue("No answer to " + script, done.await(WAIT, TimeUnit.MILLISECONDS));
        return answer.get();
    }

    /** The danger itself: with the interface in the same WebView, a frame of another origin calls the app. */
    @Test
    public void frameInsideAWebViewWithTheInterfaceReachesIt() throws Exception {
        Bridge bridge = new Bridge();
        AtomicReference<WebView> made = new AtomicReference<>();
        phone.runOnMainSync(() -> {
            WebView web = new WebView(app);
            web.getSettings().setJavaScriptEnabled(true);
            web.addJavascriptInterface(bridge, "DeskAndroid");
            web.loadDataWithBaseURL("http://127.0.0.1:1/", "<iframe src='" + attack() + "'></iframe>", "text/html", "utf-8", null);
            made.set(web);
        });
        until("the frame reports", () -> asked.contains("/saw-object"));
        until("the frame's call arrives", () -> bridge.called);
        phone.runOnMainSync(() -> made.get().destroy());
    }

    /** The real screen of the terminal, with its real server and page. */
    @Test
    public void terminalPageLoadsNoOutsideFrame() throws Exception {
        MainActivity screen = (MainActivity) phone.startActivitySync(
                new Intent(app, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        until("the server starts", () -> screen.home != null);
        until("the page is ready", () -> "true".equals(run(screen.web, "typeof prefs === 'object' && document.readyState === 'complete' && typeof DeskAndroid === 'object'")));

        assertTrue(screen.ours(screen.home));
        for (String other : new String[]{"https://s.tradingview.com/widgetembed/", attack(), "http://127.0.0.1/", "https://127.0.0.1:" + screen.home.getPort() + "/",
                "http://localhost:" + screen.home.getPort() + "/", "http://" + screen.home.getAuthority() + "@example.test/", "about:blank", "data:text/html,x"})
            assertFalse(other, screen.ours(Uri.parse(other)));

        int before = app.getSharedPreferences("look", Context.MODE_PRIVATE).getInt("frame", 0);
        // The policy of the page (CSP) and the WebView each refuse: look at both.
        run(screen.web, "window.refusals = []; document.addEventListener('securitypolicyviolation', e => refusals.push(e.effectiveDirective));"
                + "for (const u of ['" + attack() + "', 'https://s.tradingview.com/widgetembed/', 'data:text/html,x']) { const f = document.createElement('iframe'); f.src = u; document.body.append(f); } 0");
        until("the page's policy refuses the three frames", () -> "3".equals(run(screen.web, "refusals.filter(r => r === 'frame-src').length")));
        android.webkit.WebResourceResponse[] answers = new android.webkit.WebResourceResponse[2];
        phone.runOnMainSync(() -> {
            answers[0] = screen.web.getWebViewClient().shouldInterceptRequest(screen.web, new Asked(attack()));
            answers[1] = screen.web.getWebViewClient().shouldInterceptRequest(screen.web, new Asked(screen.home + ""));
            assertTrue(screen.web.getWebViewClient().shouldOverrideUrlLoading(screen.web, new Asked("https://s.tradingview.com/widgetembed/")));
        });
        assertNotNull(answers[0]);
        assertEquals(403, answers[0].getStatusCode());
        assertNull(answers[1]);
        Thread.sleep(3000);
        assertTrue("Reached: " + asked, asked.isEmpty());
        assertEquals(before, app.getSharedPreferences("look", Context.MODE_PRIVATE).getInt("frame", 0));
        phone.runOnMainSync(screen::finish);
    }

    /** The WebView of TradingView's chart: no interface for the page or for a frame in it, and no way to this phone. */
    @Test
    public void chartScreenHasNoInterface() throws Exception {
        ChartActivity screen = (ChartActivity) phone.startActivitySync(
                ChartActivity.of(app, "NASDAQ:TEST", "America/New_York").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        phone.runOnMainSync(() -> screen.web.stopLoading());
        phone.runOnMainSync(() -> screen.web.loadDataWithBaseURL("https://s.tradingview.com/", "<title>made up</title>"
                + "<script>addEventListener('message', e => window.child = e.data)</script>"
                + "<iframe sandbox='allow-scripts' srcdoc=\"<script>parent.postMessage(typeof DeskAndroid, '*')</script>\"></iframe>"
                + "<iframe src='" + attack() + "'></iframe>", "text/html", "utf-8", null));
        until("the frame answers", () -> "\"made up undefined\"".equals(run(screen.web, "document.title + ' ' + window.child")));
        assertEquals("\"undefined\"", run(screen.web, "typeof DeskAndroid"));
        Thread.sleep(3000);
        assertTrue("Reached: " + asked, asked.isEmpty());
        phone.runOnMainSync(screen::finish);
    }

    @Test
    public void chartScreenTakesOnlyPlainRequests() {
        assertNotNull(ChartActivity.of(app, "OMXCOP:NOVO_B", "Europe/Rome"));
        for (String symbol : new String[]{null, "", "NVDA", "NASDAQ:NVDA&x=1", "https://example.test", "NASDAQ:NVDA\n"})
            assertNull(ChartActivity.of(app, symbol, "Europe/Rome"));
        assertNull(ChartActivity.of(app, "NASDAQ:NVDA", "Europe/Rome#x"));
        assertTrue(ChartActivity.allowed(Uri.parse("https://s.tradingview.com/x.js")));
        for (String local : new String[]{"http://127.0.0.1:8765/", "https://127.0.0.1/", "https://localhost/",
                "https://127.1/", "https://s.tradingview.com:8765/", "https://s.tradingview.com.example.test/",
                "https://example.test@s.tradingview.com/", "https://example.test/", "https://[::1]/", "file:///data/x", "content://x/y", "http://example.test/"})
            assertFalse(local, ChartActivity.allowed(Uri.parse(local)));
    }

    /** A request of a frame, as the WebView would describe it. */
    private static class Asked implements android.webkit.WebResourceRequest {
        private final Uri to;

        Asked(String to) {
            this.to = Uri.parse(to);
        }

        @Override public Uri getUrl() { return to; }
        @Override public boolean isForMainFrame() { return false; }
        @Override public boolean isRedirect() { return false; }
        @Override public boolean hasGesture() { return false; }
        @Override public String getMethod() { return "GET"; }
        @Override public java.util.Map<String, String> getRequestHeaders() { return new java.util.HashMap<>(); }
    }
}
