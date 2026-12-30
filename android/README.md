# Desk Terminal for Android

The whole terminal running on the phone, with no computer. It runs the same `server.py` and
`static/` as the Windows app inside an Android package (Chaquopy, Python 3.13) and shows the page
in a WebView. It starts empty; "Import export file" on `PORT` loads a file saved with
"Export portfolio". The two copies do not sync.

## How it is put together

- `static/welcome.html` is also copied into the package as the start screen (`MainActivity.welcome`).
- At build time the shared `*.py`, the `desk/` package, `static/` and `VERSION` are packed into `desk.zip`.
- `app/src/main/python/desk_android.py` unpacks it, starts the server on `127.0.0.1` and returns the page address.
  Other apps can reach a local port, so only the page holding the key of this launch gets in.
- `duckdb.py`, `openbb.py`, `edgar.py` in the same folder stand in for libraries with no Android build:
  SQLite instead of DuckDB, yfinance instead of OpenBB, and no `edgartools`.
- `MainActivity.java` shows the page, opens articles in the browser and handles the file picker and saving.
- **Native functions.** The page calls the app through `DeskAndroid`, added with `addJavascriptInterface`. Android gives such an
  object to every frame of its WebView, whatever its origin
  ([Android's own warning](https://developer.android.com/privacy-and-security/risks/insecure-webview-native-bridges)).
  So the WebView of `MainActivity` loads the local server and nothing else, not even in a frame: the page's policy has
  `frame-src 'none'` (`FRAMES`, set in `desk_android.py`) and `shouldInterceptRequest` answers 403 to every other address.
- `ChartActivity.java` shows TradingView's chart in a second WebView. Never add a native interface there.
- The bottom bar follows the `appTabs` preference; the app keeps the last answers in the page's local storage (`kept.*`).
- `static/phone.js` and `static/phone.css` are the phone layout. They act only inside the app (`window.DeskAndroid`);
  `phone.js` wraps functions of `app.js`, so look at it after renaming any of them.
- `NewsWidget.java`, `NewsService.java` and `OpenLink.java` are the Home screen widget. The list is filled by
  `desk_android.widget_news`, which loads `server.py` without starting the server. Android calls it about every 30 minutes,
  when the app is closed and from the refresh button.
- `Watch.java` and `WatchJob.java` post the notifications. What to notify is decided in `desk/notify.py`, called through
  `desk_android.notifications`. A `JobScheduler` job looks about every 15 minutes, only while an alert waits or news
  notifications are on.
- `patch_curl.py` lets `curl_cffi` use the older `cffi` available on Android.

A change to the server must keep working with these stand-ins (SQLite, pydantic 1, pandas 2.1).

## Differences from the Windows app

- SEC filings (also as marks on the price chart), insider trades and large holders are not available.
- Price alerts and news about chosen shares arrive as phone notifications. With the app closed the check runs about every
  15 minutes, so they can come late and a price touched and left in between is missed.
- Updates arrive as a new package, not from GitHub by themselves.
- The start screen is the computer's (`static/welcome.html`), shown while Python starts. It then opens as gold armour
  plates (`static/armor.js`).
- A Home page (`static/home.js`), chosen as the first page on new installations.
- A layout of its own, and a Home screen widget with the news.
- TradingView's chart opens on a screen of its own instead of inside the Chart page.

## Build

JDK 17+, Gradle 8.14, Android SDK 35, Python 3.13 on the PATH:

    ANDROID_HOME=<sdk> gradle -p android assembleRelease

Set `DESK_KEYSTORE` and `DESK_KEYSTORE_PASSWORD` to sign with a private key (alias `desk`).
An update installs over the old app only if it is signed with the same key and `versionCode`
(in `app/build.gradle`) is not lower. Never commit the key.

## Private test build

Use a separate test key with the signing variables above. On Windows set `DESK_BUILD_PYTHON` to the Python 3.13 executable if `python3` is unavailable.

    gradle -p android -PdeskPrivateTest=true assembleRelease
    gradle -p android -PdeskPrivateTest=true testDebugUnitTest assembleDebugAndroidTest

The flag selects `io.github.mattore51.deskterminal.test15` and the launcher name Desk Terminal Test 15. The default application ID stays unchanged. Never use a new key to replace an installed app. Keep the APK, signing file and password private.

Verify the package with `aapt dump badging` and the certificate with `apksigner verify --verbose --print-certs`. Install on an empty test profile with `adb install <apk>` without replacement flags. Stop if Android offers an update. Leave other installations and their data intact.

Run `gradle -p android -PdeskPrivateTest=true connectedDebugAndroidTest` only on a separate disposable device or emulator. Instrumentation may remove its own test installation. For the offline browser tests, install Python Playwright and put Chromium on PATH or set `DESK_TEST_CHROMIUM` to its executable.

The package is 64-bit ARM only (`arm64-v8a`), Android 7 or newer.
