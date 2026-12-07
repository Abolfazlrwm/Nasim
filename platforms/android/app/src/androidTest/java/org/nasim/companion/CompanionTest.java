package org.nasim.companion;

import android.view.ViewGroup;
import android.webkit.WebView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.assertEquals;

@RunWith(AndroidJUnit4.class)
public final class CompanionTest {
    private String evaluate(ActivityScenario<MainActivity> app, String script) throws Exception {
        LinkedBlockingQueue<String> result = new LinkedBlockingQueue<>();
        app.onActivity(activity -> {
            ViewGroup content = activity.findViewById(android.R.id.content);
            ((WebView) content.getChildAt(0)).evaluateJavascript(script, result::offer);
        });
        return result.poll(5, TimeUnit.SECONDS);
    }
    @Test public void offlineCatalogAndReadingWorkInAndroidWebView() throws Exception {
        try (ActivityScenario<MainActivity> app = ActivityScenario.launch(MainActivity.class)) {
            long deadline = android.os.SystemClock.elapsedRealtime() + 30000;
            String ready = "false";
            while (!"true".equals(ready) && android.os.SystemClock.elapsedRealtime() < deadline) {
                ready = evaluate(app, "Boolean(document.querySelector('#verses span'))");
                if (!"true".equals(ready)) Thread.sleep(250);
            }
            assertEquals("true", ready);
            assertEquals("495", evaluate(app, "window.NasimCatalog.poems.length"));
            assertEquals("true", evaluate(app, "document.getElementById('poemNumber').value='1';"
                    + "document.getElementById('readPoem').click();"
                    + "document.getElementById('verses').textContent.includes('الا یا ایها الساقی')"));
        }
    }
}
