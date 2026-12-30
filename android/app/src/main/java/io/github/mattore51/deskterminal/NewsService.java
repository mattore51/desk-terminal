package io.github.mattore51.deskterminal;

import android.appwidget.AppWidgetManager;
import android.content.Context;
import android.content.Intent;
import android.text.format.DateFormat;
import android.util.Log;
import android.widget.RemoteViews;
import android.widget.RemoteViewsService;

import com.chaquo.python.Python;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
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
        private volatile float size = 14;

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
            size = "small".equals(text) ? 13 : "large".equals(text) ? 17 : 14;
            NewsLook.save(context, "amber".equals(news.optString("theme")));
            items = news.getJSONArray("items");
        }

        @Override
        public void onCreate() {
            try {  // the last headlines, until new ones arrive or if none can
                if (saved().exists()) read(LocalText.read(new FileInputStream(saved())));
            } catch (Exception e) {
                Log.w("desk", "saved headlines", e);
            }
        }

        /** Android calls this away from the screen, so it may take its time. */
        @Override
        public void onDataSetChanged() {
            String status;
            try {
                String json = Python.getInstance().getModule("desk_android")
                        .callAttr("widget_news", context.getFilesDir().getAbsolutePath()).toString();
                read(json);
                try (FileOutputStream stream = new FileOutputStream(saved())) {
                    stream.write(json.getBytes(StandardCharsets.UTF_8));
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
            JSONObject news = items.optJSONObject(position);
            if (news == null) return new RemoteViews(context.getPackageName(), R.layout.widget_news_item);
            RemoteViews row = NewsLook.saved(context).row(context, news, position == 0, size);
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
