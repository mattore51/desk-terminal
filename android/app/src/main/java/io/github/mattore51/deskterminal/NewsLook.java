package io.github.mattore51.deskterminal;

import android.content.Context;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.format.DateFormat;
import android.text.format.DateUtils;
import android.text.style.ForegroundColorSpan;
import android.text.style.UnderlineSpan;
import android.util.TypedValue;
import android.view.View;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.Date;

/** How the news widget looks: the two colour themes of the app, and one row of the list. */
final class NewsLook {
    private static final int[] TICKERS = {R.id.ticker1, R.id.ticker2, R.id.ticker3};

    final int background, chip, accent, title, text, dim, source, ticker;

    /** Same colours as static/style.css. The tickers stand out against the theme: amber on blue, blue on amber. */
    NewsLook(boolean amber) {
        background = amber ? R.drawable.widget_background_amber : R.drawable.widget_background;
        chip = amber ? R.drawable.ticker_blue : R.drawable.ticker_amber;
        accent = amber ? 0xFFFFA028 : 0xFF5CB3FF;
        title = amber ? 0xFFFFA028 : 0xFF5FD9C5;
        text = amber ? 0xFFF2EFE8 : 0xFFEEF3FB;
        dim = amber ? 0xFF9C988F : 0xFF9FB0C9;
        source = amber ? 0xFFFFC266 : 0xFF8CC8FF;
        ticker = amber ? 0xFF7CC4FF : 0xFFFFC93C;
    }

    static NewsLook saved(Context context) {
        return new NewsLook(context.getSharedPreferences("widget", Context.MODE_PRIVATE).getBoolean("amber", false));
    }

    static void save(Context context, boolean amber) {
        context.getSharedPreferences("widget", Context.MODE_PRIVATE).edit().putBoolean("amber", amber).apply();
    }

    /** The frame: background, name and the line that says when it was updated. */
    void frame(RemoteViews views) {
        views.setInt(android.R.id.background, "setBackgroundResource", background);
        views.setTextColor(R.id.title, title);
        views.setTextColor(R.id.status, dim);
        views.setTextColor(R.id.empty, dim);
        views.setInt(R.id.refresh, "setColorFilter", accent);
    }

    /** One headline, then the shares it names, then who wrote it and when. The newest one is larger. */
    RemoteViews row(Context context, JSONObject news, boolean lead, float size) {
        RemoteViews row = new RemoteViews(context.getPackageName(), R.layout.widget_news_item);
        row.setTextViewText(R.id.headline, news.optString("title"));
        row.setTextColor(R.id.headline, text);
        row.setTextViewTextSize(R.id.headline, TypedValue.COMPLEX_UNIT_SP, lead ? size + 3 : size);

        JSONArray symbols = news.optJSONArray("symbols");
        int letters = 0;
        for (int i = 0; i < TICKERS.length; i++) {
            // Long names leave less room, so that the source and time beside them stay readable.
            boolean there = symbols != null && i < symbols.length();
            if (there) {
                letters += symbols.optString(i).length();
                there = i == 0 || letters <= 14;
            }
            row.setViewVisibility(TICKERS[i], there ? View.VISIBLE : View.GONE);
            if (!there) continue;
            SpannableString name = new SpannableString(symbols.optString(i));
            name.setSpan(new UnderlineSpan(), 0, name.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            row.setTextViewText(TICKERS[i], name);
            row.setTextColor(TICKERS[i], ticker);
            row.setInt(TICKERS[i], "setBackgroundResource", chip);
            row.setTextViewTextSize(TICKERS[i], TypedValue.COMPLEX_UNIT_SP, size - 2);
        }

        long time = (long) (news.optDouble("time") * 1000);
        String when = DateUtils.isToday(time) ? DateFormat.getTimeFormat(context).format(new Date(time))
                : DateUtils.formatDateTime(context, time, DateUtils.FORMAT_SHOW_DATE | DateUtils.FORMAT_ABBREV_MONTH);
        String writer = news.optString("source");
        String from = news.optString("from");
        SpannableString about = new SpannableString(writer + "  \u00b7  " + when + (from.isEmpty() ? "" : "  \u00b7  from " + from));
        about.setSpan(new ForegroundColorSpan(source), 0, writer.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        row.setTextViewText(R.id.about, about);
        row.setTextColor(R.id.about, dim);
        row.setTextViewTextSize(R.id.about, TypedValue.COMPLEX_UNIT_SP, size - 3);
        return row;
    }
}
