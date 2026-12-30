package io.github.mattore51.deskterminal;

import android.content.pm.PackageInfo;
import android.content.pm.Signature;
import android.content.pm.SigningInfo;
import android.net.Uri;
import androidx.core.content.FileProvider;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.io.File;
import java.net.URL;
import java.nio.file.Files;
import java.security.MessageDigest;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(application = android.app.Application.class, sdk = 35)
public class AndroidReleaseTest {
    private static String hash(byte[] bytes) throws Exception {
        return AndroidRelease.hex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    private JSONObject release(int code) throws Exception {
        JSONObject asset = new JSONObject().put("name", "DeskTerminal-android-" + code + "-arm64.apk")
                .put("state", "uploaded").put("digest", "sha256:" + hash(new byte[]{1, 2, 3})).put("size", 3);
        return new JSONObject().put("tag_name", "android-stable-" + code).put("draft", false)
                .put("prerelease", false).put("assets", new JSONArray().put(asset));
    }

    @Test
    public void highestStableOnlyAndNoDowngrade() throws Exception {
        JSONArray releases = new JSONArray().put(release(18)).put(release(17))
                .put(release(21).put("draft", true)).put(release(20).put("prerelease", true))
                .put(release(22).put("tag_name", "v2.30.0")).put(release(19).put("tag_name", "android-v2-preview"));
        AndroidRelease candidate = AndroidRelease.select(releases, 16);
        assertEquals(18, candidate.code);
        assertEquals("https://github.com/mattore51/desk-terminal/releases/download/android-stable-18/DeskTerminal-android-18-arm64.apk",
                candidate.asset());
        assertNull(AndroidRelease.select(releases, 18));
        assertNull(AndroidRelease.select(releases, 23));
        assertFalse(AndroidUpdates.enabled()); // Debug builds cannot start a real update.
    }

    @Test
    public void rejectsUnknownHostsAndMalformedMetadata() throws Exception {
        assertTrue(AndroidRelease.trusted(new URL("https://release-assets.githubusercontent.com/value")));
        for (String url : new String[]{"http://github.com", "https://github.com.invalid",
                "https://127.0.0.1:8765/", "https://localhost/", "https://x@github.com/"})
            assertFalse(AndroidRelease.trusted(new URL(url)));
        JSONObject r = release(17);
        JSONObject asset = r.getJSONArray("assets").getJSONObject(0);
        asset.put("size", Long.MAX_VALUE);
        assertThrows(java.io.IOException.class, () -> AndroidRelease.select(new JSONArray().put(r), 16));
        asset.put("size", 3).put("digest", "sha256:wrong");
        assertThrows(java.io.IOException.class, () -> AndroidRelease.select(new JSONArray().put(r), 16));
    }

    @Test
    public void wrongPackageVersionOrSignerStopsInstallation() throws Exception {
        byte[] cert = new byte[]{9, 3, 5};
        PackageInfo info = new PackageInfo();
        info.packageName = AndroidRelease.APP;
        info.setLongVersionCode(17);
        info.signingInfo = new SigningInfo();
        shadowOf(info.signingInfo).setSignatures(new Signature[]{new Signature(cert)});
        assertTrue(AndroidRelease.identity(info, 17, hash(cert)));
        assertFalse(AndroidRelease.identity(info, 16, hash(cert)));
        assertFalse(AndroidRelease.identity(info, 17, BuildConfig.STABLE_CERT));
        info.packageName += ".preview";
        assertFalse(AndroidRelease.identity(info, 17, hash(cert)));
        info.packageName = AndroidRelease.APP;
        shadowOf(info.signingInfo).setSignatures(new Signature[]{new Signature(cert), new Signature(cert)});
        assertFalse(AndroidRelease.identity(info, 17, hash(cert)));
        info.signingInfo = null;
        assertFalse(AndroidRelease.identity(info, 17, hash(cert)));
    }

    @Test
    public void cacheDetectsTruncationAndChanges() throws Exception {
        android.app.Application app = RuntimeEnvironment.getApplication();
        File file = new File(app.getCacheDir(), "updates/desk.apk");
        file.getParentFile().mkdirs();
        AndroidRelease candidate = AndroidRelease.select(new JSONArray().put(release(17)), 16);
        Files.write(file.toPath(), new byte[]{1, 2, 3});
        assertTrue(candidate.matches(file));
        Files.write(file.toPath(), new byte[]{3, 2, 1});
        assertFalse(candidate.matches(file));
        Files.write(file.toPath(), new byte[]{1, 2});
        assertFalse(candidate.matches(file));
    }

    @Test
    public void onlyApkCacheCanBeShared() {
        // AndroidX compares canonical paths with a literal slash, even in a Windows host JVM.
        org.junit.Assume.assumeTrue(File.separatorChar == '/');
        android.app.Application app = RuntimeEnvironment.getApplication();
        File file = new File(app.getCacheDir(), "updates/desk.apk");
        String authority = app.getPackageName() + ".updates";
        Uri uri = FileProvider.getUriForFile(app, authority, file);
        assertEquals("content", uri.getScheme());
        assertThrows(IllegalArgumentException.class, () -> FileProvider.getUriForFile(app, authority,
                new File(app.getFilesDir(), "update-backups/desk.json")));
    }

    @Test
    public void dailyChecksHandleClockChanges() {
        assertTrue(AndroidUpdates.due(123, 0));
        assertFalse(AndroidUpdates.due(86400000, 1));
        assertTrue(AndroidUpdates.due(86400001, 1));
        assertTrue(AndroidUpdates.due(100, 101));
    }
}
