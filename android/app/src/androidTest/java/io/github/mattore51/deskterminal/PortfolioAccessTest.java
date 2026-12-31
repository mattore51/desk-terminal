package io.github.mattore51.deskterminal;

import android.content.Context;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;

import static org.junit.Assert.*;
import static org.junit.Assume.assumeTrue;

@RunWith(AndroidJUnit4.class)
public class PortfolioAccessTest {
    @Test
    public void protectsAndForgetsSyntheticCredentials() throws Exception {
        Context app = InstrumentationRegistry.getInstrumentation().getTargetContext();
        assumeTrue(BuildConfig.DEBUG && PortfolioAccess.prefs(app).getAll().isEmpty());
        PortfolioAccess sample = new PortfolioAccess("example/demo", "synthetic-value");
        try {
            sample.save(app);
            String stored = PortfolioAccess.prefs(app).getAll().toString();
            assertFalse(stored.contains(sample.token));
            assertFalse(stored.contains(sample.repo));
            PortfolioAccess result = PortfolioAccess.read(app);
            assertEquals(sample.id, result.id);
            assertEquals(sample.repo, result.repo);
            assertEquals(sample.token, result.token);
        } finally {
            PortfolioAccess.forget(app);
        }
        assertTrue(PortfolioAccess.prefs(app).getAll().isEmpty());
    }
}
