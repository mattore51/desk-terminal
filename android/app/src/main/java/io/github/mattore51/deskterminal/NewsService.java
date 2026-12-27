package io.github.mattore51.deskterminal;

import android.appwidget.AppWidgetManager;
import android.content.Context;
import android.content.Intent;
import android.text.format.DateFormat;
import android.text.format.DateUtils;
import android.util.Log;
import android.util.TypedValue;
import android.widget.RemoteViews;
import android.widget.RemoteViewsService;

import com.chaquo.python.Python;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.io.ByteArrayOutputStream;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.util.Date;

/** Fills the widget's list. The headlines come from the same code as the NEWS page. */
public class NewsService extends RemoteViewsService {
    @Override
    public RemoteViewsFactory onGetViewFactory(Intent intent) {
        return new Headlines(getApplicationContext(), intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, 0));
    }

    private static final class Headlines implements RemoteViewsFactory {
        private final Context context;
        private final int widget;
        private volatile JSONArray items = new JSONArray();
        private volatile float size = 15;

        Headlines(Context context, int widget) {
            this.context = context;
            this.widget = widget;
        }

        private File saved() {
            return new File(context.getFilesDir(), "widget-news.json");
        }

        private void read(String json) throws Exception {
            JSONObject news = new JSONObject(json);
            String text = news.optString("text");
            size = "small".equals(text) ? 13 : "large".equals(text) ? 18 : 15;
            items = news.getJSONArray("items");
        }

        @Override
        public void onCreate() {
            try {  // the last headlines, until new ones arrive or if none can
                if (saved().exists()) {
                    try (FileInputStream in = new FileInputStream(saved()); ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {
                        byte[] buffer = new byte[4096];
                        int n;
                        while ((n = in.read(buffer)) != -1) bytes.write(buffer, 0, n);
                        read(new String(bytes.toByteArray(), StandardCharsets.UTF_8));
                    }
                }
            } catch (Exception e) {
                Log.w("desk", "saved headlines", e);
            }
        }

        /** Android calls this away from the screen, so it may take its time. */
        @Override
        public void onDataSetChanged() {
            String status;
            try {
                String json = Python.getInstance().getModule("desk")
                        .callAttr("widget_news", context.getFilesDir().getAbsolutePath()).toString();
                read(json);
                try (FileOutputStream out = new FileOutputStream(saved())) {
                    out.write(json.getBytes(StandardCharsets.UTF_8));
                }
                status = "Updated " + DateFormat.getTimeFormat(context).format(new Date());
            } catch (Exception e) {
                Log.w("desk", "headlines", e);
                status = items.length() > 0 ? "Not updated, older news" : "No news. Check the connection";
            }
            NewsWidget.status(context, new int[]{widget}, status);
        }

        @Override
        public RemoteViews getViewAt(int position) {
            RemoteViews row = new RemoteViews(context.getPackageName(), R.layout.widget_news_item);
            JSONObject news = items.optJSONObject(position);
            if (news == null) return row;
            long time = (long) (news.optDouble("time") * 1000);
            String when = DateUtils.isToday(time) ? DateFormat.getTimeFormat(context).format(new Date(time))
                    : DateUtils.formatDateTime(context, time, DateUtils.FORMAT_SHOW_DATE | DateUtils.FORMAT_ABBREV_MONTH);
            StringBuilder about = new StringBuilder();
            JSONArray symbols = news.optJSONArray("symbols");
            for (int i = 0; symbols != null && i < symbols.length(); i++) about.append(symbols.optString(i)).append(' ');
            if (about.length() > 0) about.append(" ");
            about.append(news.optString("source")).append(", ").append(when);
            if (!news.optString("from").isEmpty()) about.append(", from ").append(news.optString("from"));
            row.setTextViewText(R.id.headline, news.optString("title"));
            row.setTextViewTextSize(R.id.headline, TypedValue.COMPLEX_UNIT_SP, size);
            row.setTextViewText(R.id.about, about.toString());
            row.setTextViewTextSize(R.id.about, TypedValue.COMPLEX_UNIT_SP, size - 3);
            row.setOnClickFillInIntent(R.id.row, new Intent().putExtra("url", news.optString("url")));
            return row;
        }

        @Override public int getCount() { return items.length(); }
        @Override public long getItemId(int position) { return position; }
        @Override public boolean hasStableIds() { return false; }
        @Override public int getViewTypeCount() { return 1; }
        @Override public RemoteViews getLoadingView() { return null; }
        @Override public void onDestroy() { }
    }
}
