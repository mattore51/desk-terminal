package io.github.mattore51.deskterminal;

import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URL;
import java.security.MessageDigest;
import java.util.Locale;

import javax.net.ssl.HttpsURLConnection;

/** Only public, stable ARM64 releases from this repository can become update candidates. */
final class AndroidRelease {
    static final String APP = "io.github.mattore51.deskterminal.stable";
    private static final String REPO = "mattore51/desk-terminal";
    private static final String FEED = "https://api.github.com/repos/" + REPO + "/releases?per_page=50";
    private static final int LIMIT = 200 * 1024 * 1024;
    final int code;
    final long bytes;
    final String hash;

    AndroidRelease(int code, long bytes, String hash) {
        this.code = code;
        this.bytes = bytes;
        this.hash = hash;
    }

    String asset() {
        return "https://github.com/" + REPO + "/releases/download/android-stable-" + code
                + "/DeskTerminal-android-" + code + "-arm64.apk";
    }

    static AndroidRelease select(JSONArray releases, int installed) throws Exception {
        AndroidRelease best = null;
        for (int i = 0; i < releases.length(); i++) {
            JSONObject release = releases.getJSONObject(i);
            String tag = release.optString("tag_name");
            if (release.optBoolean("draft", true) || release.optBoolean("prerelease", true)
                    || !tag.matches("android-stable-[1-9][0-9]{0,8}")) continue;
            int code = Integer.parseInt(tag.substring("android-stable-".length()));
            if (code <= installed || (best != null && code <= best.code)) continue;
            JSONArray assets = release.getJSONArray("assets");
            for (int j = 0; j < assets.length(); j++) {
                JSONObject asset = assets.getJSONObject(j);
                if (!("DeskTerminal-android-" + code + "-arm64.apk").equals(asset.optString("name"))) continue;
                long bytes = asset.getLong("size");
                String digest = asset.getString("digest");
                if (!"uploaded".equals(asset.optString("state")) || bytes < 1 || bytes > LIMIT
                        || !digest.matches("sha256:[a-f0-9]{64}")) throw new IOException("Invalid asset");
                best = new AndroidRelease(code, bytes, digest.substring(7));
            }
        }
        return best;
    }

    static boolean trusted(URL url) {
        String host = url.getHost();
        return "https".equals(url.getProtocol()) && url.getUserInfo() == null && url.getPort() == -1
                && ("github.com".equals(host) || "api.github.com".equals(host)
                || "release-assets.githubusercontent.com".equals(host) || "objects.githubusercontent.com".equals(host));
    }

    private static void fetch(String address, OutputStream out, long limit) throws IOException {
        URL url = new URL(address);
        for (int hops = 0; hops < 5 && trusted(url); hops++) {
            HttpsURLConnection http = (HttpsURLConnection) url.openConnection();
            try {
                http.setInstanceFollowRedirects(false);
                http.setConnectTimeout(12000);
                http.setReadTimeout(30000);
                http.setRequestProperty("User-Agent", "DeskTerminal-Android");
                http.setRequestProperty("Accept-Encoding", "identity");
                int status = http.getResponseCode();
                if (status == 301 || status == 302 || status == 303 || status == 307 || status == 308) {
                    url = new URL(url, http.getHeaderField("Location"));
                    continue;
                }
                if (status != 200 || http.getContentLengthLong() > limit) throw new IOException("Update unavailable");
                try (InputStream in = http.getInputStream()) {
                    byte[] buffer = new byte[65536];
                    for (int n; (n = in.read(buffer)) != -1; ) {
                        limit -= n;
                        if (limit < 0) throw new IOException("Oversized download");
                        out.write(buffer, 0, n);
                    }
                }
                return;
            } finally {
                http.disconnect();
            }
        }
        throw new IOException("Untrusted redirect");
    }

    static AndroidRelease latest() throws Exception {
        ByteArrayOutputStream body = new ByteArrayOutputStream();
        fetch(FEED, body, 4 * 1024 * 1024);
        return select(new JSONArray(body.toString("UTF-8")), BuildConfig.VERSION_CODE);
    }

    static String hex(byte[] digest) {
        StringBuilder text = new StringBuilder();
        for (byte b : digest) text.append(String.format(Locale.ROOT, "%02x", b & 255));
        return text.toString();
    }

    boolean matches(File file) throws Exception {
        if (!file.isFile() || file.length() != bytes) return false;
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        try (FileInputStream in = new FileInputStream(file)) {
            byte[] buf = new byte[65536];
            for (int n; (n = in.read(buf)) != -1; ) sha.update(buf, 0, n);
        }
        return hash.equals(hex(sha.digest()));
    }

    @SuppressWarnings("deprecation")
    static boolean identity(PackageInfo info, int expected, String pin) throws Exception {
        if (info == null || !APP.equals(info.packageName)) return false;
        long version = Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode;
        if (version != expected) return false;
        Signature[] signatures = Build.VERSION.SDK_INT >= 28
                ? (info.signingInfo == null ? null : info.signingInfo.getApkContentsSigners()) : info.signatures;
        return signatures != null && signatures.length == 1
                && pin.equals(hex(MessageDigest.getInstance("SHA-256").digest(signatures[0].toByteArray())));
    }

    @SuppressWarnings("deprecation")
    void verify(File file, PackageManager pm) throws Exception {
        int flags = Build.VERSION.SDK_INT >= 28 ? PackageManager.GET_SIGNING_CERTIFICATES : PackageManager.GET_SIGNATURES;
        if (code <= BuildConfig.VERSION_CODE || !matches(file)
                || !identity(pm.getPackageInfo(APP, flags), BuildConfig.VERSION_CODE, BuildConfig.STABLE_CERT)
                || !identity(pm.getPackageArchiveInfo(file.getPath(), flags), code, BuildConfig.STABLE_CERT))
            throw new IOException("Update verification failed");
    }

    File stage(File cache, PackageManager pm) throws Exception {
        File dir = new File(cache, "updates");
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("Cannot create update cache");
        File apk = new File(dir, "desk.apk");
        if (!matches(apk)) {
            File partial = new File(dir, "pending.apk");
            try {
                try (FileOutputStream stream = new FileOutputStream(partial)) {
                    fetch(asset(), stream, bytes);
                    stream.getFD().sync();
                }
                verify(partial, pm);
                if (!partial.renameTo(apk)) throw new IOException("Cannot stage update");
            } finally {
                partial.delete();
            }
        } else {
            verify(apk, pm);
        }
        return apk;
    }
}
