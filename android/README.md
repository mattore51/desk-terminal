# Desk Terminal for Android

The whole terminal running on the phone, with no computer. It runs the same `server.py` and
`static/` as the Windows app inside an Android package (Chaquopy, Python 3.13) and shows the page
in a WebView. It starts empty; "Import export file" on `PORT` loads a file saved with
"Export portfolio". The two copies do not sync. This integration candidate uses the 2.15.1 desktop baseline; it has not been built into or signed as an APK. See HANDOFF.md for verification and remaining checks.

## How it is put together

- At build time the shared `*.py`, `static/`, `VERSION` and `sectors.json` are packed into `desk.zip`.
- `app/src/main/python/desk.py` unpacks it, starts the server on `127.0.0.1` and returns the page address.
  Other apps can reach a local port, so only the page holding the key of this launch gets in.
- `duckdb.py`, `openbb.py`, `edgar.py` in the same folder stand in for libraries with no Android build:
  SQLite instead of DuckDB, yfinance instead of OpenBB, and no `edgartools`.
- `MainActivity.java` shows the page, opens articles in the browser and handles the file picker and saving.
- `static/phone.js` and `static/phone.css` are the phone layout. They act only inside the app (`window.DeskAndroid`);
  `phone.js` wraps functions of `app.js`, so look at it after renaming any of them.
- `NewsWidget.java`, `NewsService.java` and `OpenLink.java` are the Home screen widget. The list is filled by
  `desk.widget_news`, which loads `server.py` without starting the server. Android calls it about every 30 minutes,
  when the app is closed and from the refresh button.
- `patch_curl.py` lets `curl_cffi` use the older `cffi` available on Android.

A change to the server must keep working with these stand-ins (SQLite, pydantic 1, pandas 2.1).

## Differences from the Windows app

- SEC filings (also as marks on the price chart), insider trades and large holders are not available.
- Price alerts ring only while the app is open (see `ROADMAP.md`).
- Updates arrive as a new package, not from GitHub by themselves.
- No desktop welcome screen.
- A layout of its own, and a Home screen widget with the news.

## Build

JDK 17+, Gradle 8.14, Android SDK 35, Python 3.13 on the PATH:

    ANDROID_HOME=<sdk> gradle -p android assembleRelease

Set `DESK_KEYSTORE` and `DESK_KEYSTORE_PASSWORD` to sign with a private key (alias `desk`).
An update installs over the old app only if it is signed with the same key and `versionCode`
(in `app/build.gradle`) is not lower. Never commit the key.

The package is 64-bit ARM only (`arm64-v8a`), Android 7 or newer.
