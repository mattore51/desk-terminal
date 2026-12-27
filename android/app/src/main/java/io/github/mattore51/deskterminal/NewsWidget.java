package io.github.mattore51.deskterminal;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.widget.RemoteViews;

/** The Home screen widget with the headlines. It can be stretched to the whole screen and scrolls. */
public class NewsWidget extends AppWidgetProvider {
    private static final String REFRESH = "io.github.mattore51.deskterminal.REFRESH_NEWS";

    @Override
    @SuppressWarnings("deprecation")
    public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        for (int id : ids) {
            RemoteViews views = new RemoteViews(context.getPackageName(), R.layout.widget_news);
            Intent list = new Intent(context, NewsService.class).putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id);
            list.setData(Uri.parse(list.toUri(Intent.URI_INTENT_SCHEME)));  // one list for each widget
            views.setRemoteAdapter(R.id.list, list);
            views.setEmptyView(R.id.list, R.id.empty);
            int mutable = Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0;  // each row adds its address
            views.setPendingIntentTemplate(R.id.list, PendingIntent.getActivity(context, 0,
                    new Intent(context, OpenLink.class), PendingIntent.FLAG_UPDATE_CURRENT | mutable));
            views.setOnClickPendingIntent(R.id.refresh, PendingIntent.getBroadcast(context, 0,
                    new Intent(context, NewsWidget.class).setAction(REFRESH), PendingIntent.FLAG_IMMUTABLE));
            views.setOnClickPendingIntent(R.id.title, PendingIntent.getActivity(context, 0,
                    new Intent(context, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE));
            NewsLook.saved(context).frame(views);
            manager.updateAppWidget(id, views);
        }
        manager.notifyAppWidgetViewDataChanged(ids, R.id.list);
    }

    @Override
    public void onReceive(Context context, Intent intent) {
        if (REFRESH.equals(intent.getAction())) refresh(context);
        else super.onReceive(context, intent);
    }

    /** Reload the headlines of every widget on the Home screen. */
    @SuppressWarnings("deprecation")
    static void refresh(Context context) {
        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        int[] ids = manager.getAppWidgetIds(new ComponentName(context, NewsWidget.class));
        if (ids.length == 0) return;
        status(context, ids, "Updating");
        manager.notifyAppWidgetViewDataChanged(ids, R.id.list);
    }

    static void status(Context context, int[] ids, String text) {
        RemoteViews views = new RemoteViews(context.getPackageName(), R.layout.widget_news);
        views.setTextViewText(R.id.status, text);
        NewsLook.saved(context).frame(views);
        AppWidgetManager.getInstance(context).partiallyUpdateAppWidget(ids, views);
    }
}
