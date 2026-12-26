# Android trial

A first test of Desk Terminal running on an Android phone by itself, with no computer.
It shows live prices for a few symbols and a list of checks. It is not the full terminal
and it does not read or write any Windows data. The Windows app does not use this folder.

- `app/src/main/python/trial.py`: local server and SQLite list; the price stream is the shared `live.py`.
- `MainActivity.java`: starts Python and shows the page.
- `patch_curl.py`: lets `curl_cffi` use the older `cffi` available on Android (checked on Linux only).

Build (JDK 17+, Gradle 8.14, Android SDK 35, Python 3.13 on the PATH):

    ANDROID_HOME=<sdk> gradle -p android assembleRelease

Set `DESK_KEYSTORE` and `DESK_KEYSTORE_PASSWORD` to sign with a private key (alias `desk`).
An update installs over the old app only if it is signed with the same key. Never commit the key.

The package is 64-bit ARM only (`arm64-v8a`), Android 7 or newer.
