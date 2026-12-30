"""Android gives DeskAndroid to every frame of its WebView: no outside page may load in that WebView.

These checks read the source and ask the real server, with made up data. The behaviour of Android itself is
checked by android/app/src/androidTest, which needs a phone or an emulator.
"""
import asyncio
import importlib.util
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("DESK_DATA", tempfile.mkdtemp())
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server

APP = ROOT / "android/app/src/main"
JAVA = APP / "java/io/github/mattore51/deskterminal"


def policy():
    """The Content-Security-Policy of the page, as the server sends it now."""
    sent, ahead = [], [{"type": "http.request", "body": b"", "more_body": False}]

    async def receive():
        return ahead.pop() if ahead else await asyncio.Event().wait()

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http",
             "path": "/", "raw_path": b"/", "root_path": "", "query_string": b"", "client": ("127.0.0.1", 1),
             "server": ("127.0.0.1", server.PORT), "headers": [(b"host", f"127.0.0.1:{server.PORT}".encode())]}
    asyncio.run(server.app(scope, receive, send))
    headers = dict(sent[0]["headers"])
    return dict(part.strip().split(" ", 1) for part in headers[b"content-security-policy"].decode().split(";"))


class AndroidIsolation(unittest.TestCase):
    def test_computer_may_show_tradingview_and_nothing_else(self):
        self.assertEqual(policy()["frame-src"], "https://s.tradingview.com")

    def test_app_allows_no_frame(self):
        spec = importlib.util.spec_from_file_location("isolation_bridge", APP / "python/desk_android.py")
        bridge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bridge)
        with tempfile.TemporaryDirectory() as folder, patch.object(bridge, "unpack", return_value=ROOT), \
                patch.object(sys, "path", list(sys.path)), patch.dict(os.environ), \
                patch.object(server, "FRAMES", server.FRAMES), patch.object(server, "filing_marks", server.filing_marks), \
                patch.object(server.updater, "available", server.updater.available):
            self.assertIs(bridge.prepare(folder), server)
            self.assertEqual(policy()["frame-src"], "'none'")

    def test_android_server_requires_launch_key_and_local_origin(self):
        spec = importlib.util.spec_from_file_location("guard_bridge", APP / "python/desk_android.py")
        bridge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bridge)

        async def local(scope, receive, send):
            await send({"status": 200})

        async def request(query=b"", **extra):
            sent = []

            async def send(message):
                sent.append(message)

            headers = {"host": "127.0.0.1:12345", **extra}
            scope = {"type": "http", "server": ("127.0.0.1", 12345), "path": "/", "query_string": query,
                     "headers": [(k.encode(), v.encode()) for k, v in headers.items()]}
            await bridge.guard(local)(scope, None, send)
            return sent[0]

        self.assertEqual(asyncio.run(request())["status"], 403)
        self.assertEqual(asyncio.run(request(query=b"key=wrong"))["status"], 403)
        login = asyncio.run(request(query=b"key=" + bridge.token.encode()))
        self.assertEqual(login["status"], 303)
        cookie = dict(login["headers"])[b"set-cookie"]
        self.assertIn(b"HttpOnly; SameSite=Strict", cookie)
        session = cookie.split(b";")[0].decode()
        self.assertEqual(asyncio.run(request(cookie=session, origin="http://127.0.0.1:12345"))["status"], 200)
        for headers in ({"origin": "https://s.tradingview.com"}, {"origin": "null"}, {"host": "localhost:12345"},
                        {"sec-fetch-site": "cross-site"}, {"sec-fetch-site": "same-site"}):
            with self.subTest(headers=headers):
                self.assertEqual(asyncio.run(request(cookie=session, **headers))["status"], 403)

    def test_only_the_terminals_webview_has_a_native_interface(self):
        found = [f.name for f in JAVA.glob("*.java") if re.search(r"\.addJavascriptInterface\(|addWebMessageListener\(", f.read_text("utf-8"))]
        self.assertEqual(found, ["MainActivity.java"])
        self.assertNotIn("tradingview.com", (JAVA / "MainActivity.java").read_text("utf-8"))
        manifest = (APP / "AndroidManifest.xml").read_text("utf-8")
        self.assertRegex(manifest, r'android:name="\.ChartActivity"\s+android:exported="false"')


if __name__ == "__main__":
    unittest.main()
