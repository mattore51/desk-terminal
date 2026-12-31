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
- Stable Android builds check GitHub for a signed APK. Windows and Android have independent update paths.
- The start screen is the computer's (`static/welcome.html`), shown while Python starts. It then opens as gold armour
  plates (`static/armor.js`).
- A Home page (`static/home.js`), chosen as the first page on new installations.
- A layout of its own, and a Home screen widget with the news.
- TradingView's chart opens on a screen of its own instead of inside the Chart page.

## Private portfolio sync on Android

Open PORT, GitHub sync and enter the private repository as `owner/name`. Create a [fine-grained token](https://github.com/settings/personal-access-tokens/new?name=Desk%20Terminal&contents=read) on GitHub. Under Repository access choose Only select repositories and select just that repository. Give Contents read-only access. Keep the token out of chat, screenshots and files. Paste it into the native password field. Review the brokers and counts and choose Apply. On expiry or revocation, disconnect and reconnect with a new token. Disconnect removes the local connection and keeps your portfolio. Revoke the old token on GitHub too.

The phone reads from GitHub. Local edits never go back to the repository. Checks run on opening the terminal and about every 15 minutes while in the foreground. Use Sync now to check immediately. GitHub must already contain the updated CSVs. Desk does not connect to your broker.

Each accepted update saves a full safety copy and replaces positions, trades, cash and closed results for the named brokers. Review the names carefully on first connection. Other brokers, other holding types, dividend start dates, watchlists, alerts, preferences and drawings remain local. Missing brokers, edits to managed rows, a new broker list or closing all positions require review. Decline to keep local data. The usual Portfolio restore swaps the entire safety copy, including the alert and watchlist state at the time it was saved. Check any later changes before restoring. A disconnected phone or a rejected snapshot keeps its last portfolio.

### Repository format

Use a private repository with a `main` branch. Put the following UTF-8 CSVs under `data/`. Amounts are EUR with a decimal point. Dates use YYYY-MM-DD. Each file has a header. Additional columns are allowed.

| File | Required columns |
| --- | --- |
| positions.csv | broker, name, isin, category, quantity, invested_eur, last_price_eur, price_date, quantity_checked_on |
| transactions.csv | broker, name, isin, date, side, type, quantity, total_eur |
| closed_positions.csv | broker, name, isin, sold_on, quantity, result_eur |
| summary.csv | broker, invested_eur, cash_eur, closed_pnl_eur |

Record buys and sells as `Buy` and `Sell` with positive quantities. Supply costs including fees and net sale proceeds. Only `Buy` with type `Opening balance` can omit the date. Undated balances contribute to current quantities and cost without adding fictitious trades. Sales use weighted average cost. Supply a closed result for each sale or group of sales, with matching total quantity per broker and instrument. A result-only row has no matching sale and no paid or received amounts. Include a summary row per broker and a `Total` row. Totals use full precision before rounding to cents.

Reuse saved ISIN matches, or optionally give positions a Yahoo `symbol` column. Otherwise the app can search Yahoo by ISIN using the broker import rules. Review the resulting listings. An unmatched ISIN uses its dated CSV price until a later snapshot resolves it. Crypto without an ISIN needs a recognized coin name, ticker or explicit symbol. Use stable broker names and consistent ISINs throughout. Without an ISIN the exact name identifies the instrument.

All four reads use the same commit. A response over 2 MB, a redirected request, rewritten history, inconsistent ledger or invalid data stops the update. A rewritten branch requires review and reconnection. The native screen encrypts the connection with an Android Keystore key. Credentials stay out of the web page, local HTTP API, exports and repository. Only the GitHub API receives the token. Market data providers may receive instrument identifiers as in ordinary portfolio use.

## Stable Android updates

Install the stable ARM64 APK once. Android identifies it as `io.github.mattore51.deskterminal.stable`. The original, Preview and Test 15 apps have separate data. To migrate, use Portfolio, Export in the old app. Open the empty stable app, use Portfolio, Import and review the result. Import replaces the target portfolio. Keep the original app and export until you have checked your positions, watchlist, alerts, preferences and drawings.

Desk checks for updates on launch and daily while in use. On an unmetered connection it can download the APK automatically. On a metered connection it asks first. Choose Later to keep the current version or Install to continue. Android may ask you to allow installs from Desk Terminal and confirm Update. No additional application is required. Use Customize, General, Version, Check for updates to check manually.

Before opening the installer, Desk verifies the APK again and saves a validated portfolio export in private storage. A failed check or backup stops installation. This does not reset the database or import anything. To recover, use Save update backup under Version, save the selected export outside the app, then use Portfolio, Import. If the server cannot start, the app offers the backup picker. These copies cannot survive deleting app storage or losing the phone. Keep a separate export in a safe location.

### Build and distribution for maintainers

Increase Android versionCode for each published build. Leave the Windows VERSION alone for Android changes. The following commands build an unsigned stable APK and run local tests. The debug test app has a different ID.

    gradle -p android -PdeskStable=true testDebugUnitTest assembleDebugAndroidTest assembleRelease

Run `android/sign-stable.ps1` on the trusted signing machine with Android build tools and the JDK on PATH. It reads a Windows protected password and a PKCS12 keystore outside the checkout, checks the certificate against `stable.sha256`, signs and verifies the APK, and writes the APK and checksum under the build directory. It will not replace an existing output. Keep an encrypted key backup and an independent recovery credential. Never send the key to a pull request runner. The Android workflow tests the unsigned build only.

After explicit release approval, publish a regular GitHub release with tag `android-stable-N` and asset `DeskTerminal-android-N-arm64.apk`, where N is the decimal Android versionCode. Attach the checksum too. Publish the release only once all assets have uploaded. The app scans the 50 most recent releases, ignores drafts and previews, and uses GitHub's SHA256 asset digest, the installed and candidate signing certificates, the stable ID and a strictly increasing versionCode. No Windows release or branch can trigger installation. A fix for a faulty release needs a new, higher Android code.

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
