package io.github.mattore51.deskterminal;

import android.app.job.JobParameters;
import android.app.job.JobService;

/** Android starts this about every 15 minutes, also when the app is closed. */
public class WatchJob extends JobService {
    @Override
    public boolean onStartJob(JobParameters job) {
        new Thread(() -> {
            Watch.check(getApplicationContext());
            jobFinished(job, false);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters job) {
        return false;  // the next look comes anyway
    }
}
