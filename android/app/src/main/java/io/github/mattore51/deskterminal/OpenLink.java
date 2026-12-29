package io.github.mattore51.deskterminal;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;

/** A tap on a headline of the widget: open the article in the phone's browser. It shows nothing itself. */
public class OpenLink extends Activity {
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        String url = getIntent().getStringExtra("url");
        Uri to = url == null ? null : Uri.parse(url);
        if (to != null && ("https".equals(to.getScheme()) || "http".equals(to.getScheme()))) {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, to).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (ActivityNotFoundException e) {
                Toast.makeText(this, "No browser found", Toast.LENGTH_LONG).show();
            }
        }
        finish();
    }
}
