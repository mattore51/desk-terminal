package io.github.mattore51.deskterminal;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.util.Log;

import com.chaquo.python.Python;

import org.json.JSONArray;
import org.json.JSONObject;

/** Posts the notifications for price alerts and news, and keeps Android looking while the app is closed. */
final class Watch {
    private static final int JOB = 1;
    private static final long EVERY = 15 * 60 * 1000;  // the shortest Android allows

    /** Look once. Takes a while (it asks for prices and news), so never call it on the screen's thread. */
    static synchronized void check(Context context) {
        try {
            NotificationManager manager = context.getSystemService(NotificationManager.class);
            channels(manager);
            String json = Python.getInstance().getModule("desk_android")
                    .callAttr("notifications", context.getFilesDir().getAbsolutePath(), manager.areNotificationsEnabled()).toString();
            JSONObject found = new JSONObject(json);
            JSONArray notes = found.getJSONArray("notes");
            for (int i = 0; i < notes.length(); i++) post(context, manager, notes.getJSONObject(i));
            schedule(context, found.getBoolean("watching"));
        } catch (Exception e) {
            Log.w("desk", "notifications", e);
        }
    }

    /** The same, from a screen: in the background. */
    static void soon(Context context) {
        Context app = context.getApplicationContext();
        new Thread(() -> check(app)).start();
    }

    /** A look about every 15 minutes, only while there is an alert waiting or the news are wanted. */
    private static void schedule(Context context, boolean wanted) {
        JobScheduler jobs = context.getSystemService(JobScheduler.class);
        if (!wanted) {
            jobs.cancel(JOB);
        } else if (jobs.getPendingJob(JOB) == null) {
            jobs.schedule(new JobInfo.Builder(JOB, new ComponentName(context, WatchJob.class))
                    .setPeriodic(EVERY)
                    .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                    .setPersisted(true)  // also after the phone restarts
                    .build());
        }
    }

    /** One kind for prices and one for news, so that either can be silenced in Android's settings. */
    static void channels(NotificationManager manager) {
        if (Build.VERSION.SDK_INT < 26) return;
        manager.createNotificationChannel(new NotificationChannel("prices", "Price alerts", NotificationManager.IMPORTANCE_HIGH));
        manager.createNotificationChannel(new NotificationChannel("news", "News about your shares", NotificationManager.IMPORTANCE_DEFAULT));
    }

    @SuppressWarnings("deprecation")
    private static void post(Context context, NotificationManager manager, JSONObject note) {
        String channel = note.optString("channel"), key = note.optString("key"), url = note.optString("url");
        Intent open = url.isEmpty()
                ? new Intent(context, MainActivity.class).putExtra("open", note.optString("open"))
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP)
                : new Intent(context, OpenLink.class).putExtra("url", url);
        open.setData(Uri.parse("desk://note/" + Uri.encode(channel + key)));  // one of its own for each notification
        Notification.Builder builder = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(context, channel)
                : new Notification.Builder(context).setDefaults(Notification.DEFAULT_ALL);
        builder.setSmallIcon(R.drawable.ic_notify)
                .setColor(0xFF5CB3FF)
                .setContentTitle(note.optString("title"))
                .setContentText(note.optString("text"))
                .setStyle(new Notification.BigTextStyle().bigText(note.optString("text")))
                .setAutoCancel(true)
                .setContentIntent(PendingIntent.getActivity(context, 0, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        manager.notify(channel + key, 0, builder.build());
    }
}
