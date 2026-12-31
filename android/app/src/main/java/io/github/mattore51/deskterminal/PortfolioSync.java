package io.github.mattore51.deskterminal;

import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.text.InputType;
import android.view.WindowManager;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Toast;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** A native screen is the only way to enter credentials or approve a replacement. */
final class PortfolioSync {
    private static final ExecutorService WORK = Executors.newSingleThreadExecutor();
    private static final long INTERVAL = 15 * 60 * 1000L;
    private final MainActivity screen;
    private final SharedPreferences prefs;
    private boolean busy;
    private long checked;

    PortfolioSync(MainActivity screen) {
        this.screen = screen;
        prefs = PortfolioAccess.prefs(screen);
    }

    private boolean alive() {
        return !screen.isFinishing() && !screen.isDestroyed();
    }

    private void note(String text) {
        if (alive()) Toast.makeText(screen, text, Toast.LENGTH_LONG).show();
    }

    void open() {
        if (busy) {
            note("Checking the portfolio. Try again shortly.");
        } else if (prefs.contains("record")) {
            new AlertDialog.Builder(screen).setTitle("GitHub sync")
                    .setMessage(prefs.getString("status", "Connected") +
                            "\n\nChecks every 15 minutes while open. Disconnect keeps your portfolio on the phone.")
                    .setPositiveButton("Sync now", (d, i) -> run(null, true))
                    .setNegativeButton("Disconnect", (d, i) -> disconnect())
                    .setNeutralButton("Cancel", null).show();
        } else {
            LinearLayout form = new LinearLayout(screen);
            form.setOrientation(LinearLayout.VERTICAL);
            EditText repo = new EditText(screen), secret = new EditText(screen);
            repo.setHint("owner/repository");
            secret.setHint("Fine-grained token");
            repo.setSingleLine();
            secret.setSingleLine();
            secret.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
            secret.setSaveEnabled(false);
            if (android.os.Build.VERSION.SDK_INT >= 26)
                secret.setImportantForAutofill(android.view.View.IMPORTANT_FOR_AUTOFILL_NO);
            form.addView(repo);
            form.addView(secret);
            AlertDialog dialog = new AlertDialog.Builder(screen).setTitle("Private GitHub portfolio")
                    .setMessage("Use a token for this repository only, with Contents set to Read-only. " +
                            "Desk reads four CSVs from main. New ISINs may be looked up on Yahoo Finance.")
                    .setView(form).setNegativeButton("Cancel", null)
                    .setPositiveButton("Review", (d, i) -> {
                        PortfolioAccess access = new PortfolioAccess(repo.getText().toString().trim(),
                                secret.getText().toString().trim());
                        secret.setText("");
                        run(access, true);
                    }).create();
            dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
            dialog.show();
        }
    }

    void tick() {
        long now = android.os.SystemClock.elapsedRealtime();
        if (!busy && alive() && screen.hasWindowFocus() && prefs.contains("record")
                && (checked == 0 || now - checked >= INTERVAL)) run(null, false);
    }

    private void disconnect() {
        busy = true;
        WORK.execute(() -> {
            try {
                PortfolioAccess.forget(screen);
                finish("Disconnected.", false, true, false);
            } catch (Exception e) {
                finish("Could not clear the connection. Revoke the token on GitHub.", false, true, false);
            }
        });
    }

    private void run(PortfolioAccess setup, boolean manual) {
        if (busy) return;
        busy = true;
        checked = android.os.SystemClock.elapsedRealtime();
        if (manual) note("Checking GitHub...");
        WORK.execute(() -> {
            try {
                PortfolioAccess access = setup != null ? setup : PortfolioAccess.read(screen);
                PyObject proposal = Python.getInstance().getModule("portfolio_sync")
                        .callAttr("preview", access.repo, access.token, access.id, manual);
                if (proposal == null) {
                    finish("Already up to date.", false, manual, true);
                } else if (proposal.get("message") == null) {
                    finish(proposal.toString(), false, true, setup == null);
                } else if (proposal.get("message").toString().isEmpty()) {
                    apply(proposal, access, false);
                } else {
                    screen.runOnUiThread(() -> {
                        if (!alive()) return;
                        new AlertDialog.Builder(screen).setTitle("Review GitHub sync")
                                .setMessage(proposal.get("message").toString())
                                .setPositiveButton("Apply", (d, i) -> WORK.execute(() -> apply(proposal, access, setup != null)))
                                .setNegativeButton("Cancel", (d, i) -> busy = false)
                                .setOnCancelListener(d -> busy = false).show();
                    });
                }
            } catch (Exception e) {
                finish("Could not check the portfolio. Check access or reconnect.", false, true, setup == null);
            }
        });
    }

    private void apply(PyObject proposal, PortfolioAccess access, boolean connect) {
        try {
            if (connect) access.save(screen);
            else if (!PortfolioAccess.read(screen).id.equals(access.id)) throw new IllegalStateException();
            proposal.callAttr("apply");
            finish("Portfolio updated.", true, true, true);
        } catch (Exception e) {
            finish("Sync paused. No portfolio changes were saved. Review again.", false, true, true);
        }
    }

    private void finish(String message, boolean changed, boolean show, boolean remember) {
        screen.runOnUiThread(() -> {
            busy = false;
            if (remember && prefs.contains("record")) prefs.edit().putString("status", message).apply();
            if (!alive()) return;
            if (show) note(message);
            if (changed) {
                screen.web.evaluateJavascript("window.portfolioSynced && window.portfolioSynced()", null);
                Watch.soon(screen);
            }
        });
    }
}
