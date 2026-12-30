package io.github.mattore51.deskterminal;

import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.widget.Toast;

import androidx.core.content.FileProvider;

import com.chaquo.python.Python;

import java.io.File;
import java.io.FileInputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Foreground update checks. Only the native confirmation dialog can start installation. */
final class AndroidUpdates {
    static final int SETTINGS = 81;
    private static final long DAY = 86400000L;
    private static final ExecutorService WORK = Executors.newSingleThreadExecutor();
    private final MainActivity screen;
    private final SharedPreferences prefs;
    private AndroidRelease pending;
    private boolean busy;

    AndroidUpdates(MainActivity screen) {
        this.screen = screen;
        prefs = screen.getSharedPreferences("updates", 0);
    }

    static boolean enabled() {
        return BuildConfig.STABLE_UPDATES && !BuildConfig.DEBUG && AndroidRelease.APP.equals(BuildConfig.APPLICATION_ID);
    }

    private boolean visible() {
        return !screen.isFinishing() && !screen.isDestroyed() && screen.hasWindowFocus();
    }

    private void note(String message) {
        if (!screen.isDestroyed()) Toast.makeText(screen, message, Toast.LENGTH_LONG).show();
    }

    static boolean due(long now, long last) {
        return last <= 0 || last > now || now - last >= DAY;
    }

    void check(boolean manual) {
        if (!enabled() || !visible()) return;
        if (busy) {
            if (manual) note("An update check is already running.");
            return;
        }
        if (!manual && !due(System.currentTimeMillis(), prefs.getLong("checked", 0))) return;
        busy = true;
        if (manual) note("Checking for Android updates...");
        WORK.execute(() -> {
            try {
                AndroidRelease next = AndroidRelease.latest();
                boolean downloaded = next != null && !screen.getSystemService(ConnectivityManager.class).isActiveNetworkMetered();
                if (downloaded) next.stage(screen.getCacheDir(), screen.getPackageManager());
                screen.runOnUiThread(() -> {
                    busy = false;
                    if (!visible()) return;
                    prefs.edit().putLong("checked", System.currentTimeMillis()).apply();
                    if (next == null) {
                        if (manual) note("No newer stable Android build is available.");
                        return;
                    }
                    String action = downloaded ? "Install" : "Download and install";
                    String message = (downloaded ? "The verified update is ready." :
                            "Download " + ((next.bytes + 999999) / 1000000) + " MB on this network?")
                            + " Desk will save a private portfolio backup before Android asks you to update.";
                    new AlertDialog.Builder(screen).setTitle("Desk Terminal build " + next.code)
                            .setMessage(message).setNegativeButton("Later", null)
                            .setPositiveButton(action, (dialog, which) -> requestInstall(next)).show();
                });
            } catch (Exception failure) {
                screen.runOnUiThread(() -> {
                    busy = false;
                    if (manual) note("Could not check or verify the update. Try again later.");
                });
            }
        });
    }

    private boolean canInstall() {
        return Build.VERSION.SDK_INT < 26 || screen.getPackageManager().canRequestPackageInstalls();
    }

    private void requestInstall(AndroidRelease release) {
        if (!canInstall()) {
            pending = release;
            try {
                screen.startActivityForResult(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:" + screen.getPackageName())), SETTINGS);
            } catch (RuntimeException unavailable) {
                pending = null;
                note("Allow installs from Desk Terminal in Android Settings, then check again.");
            }
        } else {
            install(release);
        }
    }

    void returnedFromSettings() {
        AndroidRelease release = pending;
        pending = null;
        if (release == null) return;
        if (canInstall()) install(release);
        else note("Update cancelled. Your current version is unchanged.");
    }

    private void install(AndroidRelease release) {
        if (busy || !enabled()) return;
        busy = true;
        note("Verifying the update and saving your backup...");
        WORK.execute(() -> {
            try {
                File apk = release.stage(screen.getCacheDir(), screen.getPackageManager());
                Python.getInstance().getModule("desk_android").callAttr("update_backup",
                        screen.getFilesDir().getAbsolutePath(), BuildConfig.VERSION_CODE, release.code);
                screen.runOnUiThread(() -> {
                    busy = false;
                    if (!visible()) {
                        note("Return to Customize and check again to install.");
                        return;
                    }
                    try {
                        Uri uri = FileProvider.getUriForFile(screen, screen.getPackageName() + ".updates", apk);
                        screen.startActivity(new Intent(Intent.ACTION_VIEW)
                                .setDataAndType(uri, "application/vnd.android.package-archive")
                                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
                    } catch (RuntimeException unavailable) {
                        note("Android could not open the installer. Your backup is safe.");
                    }
                });
            } catch (Exception failure) {
                screen.runOnUiThread(() -> {
                    busy = false;
                    note("Update stopped. Verification or backup failed. Your current app is unchanged.");
                });
            }
        });
    }

    File[] backups() {
        return new File(screen.getFilesDir(), "update-backups").listFiles(
                (dir, name) -> name.matches("desk-[0-9]+-to-[0-9]+-[0-9]+[.]json"));
    }

    void exportBackup() {
        File[] files = backups();
        if (files == null || files.length == 0) {
            note("No update backups yet. Use Export on Portfolio for a new copy.");
            return;
        }
        java.util.Arrays.sort(files, (a, b) -> Long.compare(b.lastModified(), a.lastModified()));
        String[] names = new String[files.length];
        for (int i = 0; i < names.length; i++) {
            names[i] = files[i].getName().split("-")[1] + " to " + files[i].getName().split("-")[3]
                    + "   " + java.text.DateFormat.getDateTimeInstance().format(new java.util.Date(files[i].lastModified()));
        }
        new AlertDialog.Builder(screen).setTitle("Save a copy of an update backup")
                .setItems(names, (dialog, which) -> WORK.execute(() -> {
                    try {
                        String body = LocalText.read(new FileInputStream(files[which]));
                        screen.runOnUiThread(() -> screen.save(files[which].getName(), body));
                    } catch (Exception failure) {
                        screen.runOnUiThread(() -> note("Could not read the backup."));
                    }
                })).setNegativeButton("Cancel", null).show();
    }
}
