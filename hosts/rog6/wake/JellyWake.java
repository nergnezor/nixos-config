import android.content.Context;
import android.os.FileObserver;
import android.os.Handler;
import android.os.Looper;
import android.os.HandlerThread;
import android.os.PowerManager;
import android.os.SystemClock;
import java.io.*;
import java.net.*;
import org.json.*;

public final class JellyWake {
    private static Handler handler;
    private static PowerManager.WakeLock lock;
    private static long grace, offset;
    private static FileObserver observer;
    private static final File log = new File("jf.log");

    private static void event(String msg) {
        System.out.println(System.currentTimeMillis() + " " + msg);
    }

    private static void hold() {
        boolean fresh = !lock.isHeld();
        lock.acquire(45000);
        if (fresh) event("held");
    }

    private static void release() {
        if (lock.isHeld()) {
            lock.release();
            event("released");
        }
    }

    private static int playback() throws Exception {
        String token;
        try (BufferedReader r = new BufferedReader(new FileReader("arr/jf.key"))) {
            token = r.readLine().trim();
        }
        HttpURLConnection c = (HttpURLConnection)new URL("http://127.0.0.1:8096/Sessions").openConnection(Proxy.NO_PROXY);
        c.setInstanceFollowRedirects(false);
        c.setConnectTimeout(2000);
        c.setReadTimeout(3000);
        c.setRequestProperty("Authorization", "MediaBrowser Client=\"Status\", Device=\"ROG\", DeviceId=\"rog-local-status\", Version=\"1.0\", Token=\"" + token + "\"");
        try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(),"UTF-8"))) {
            StringBuilder b = new StringBuilder();
            String line;
            while ((line=r.readLine()) != null) b.append(line);
            return state(new JSONArray(b.toString()));
        } finally { c.disconnect(); }
    }

    // -1 idle, 0 paused, 1 playing. A paused session can resume silently.
    static int state(JSONArray sessions) throws JSONException {
            int result = -1;
            for (int i=0; i<sessions.length(); i++) {
                JSONObject s = sessions.getJSONObject(i);
                JSONObject state = s.optJSONObject("PlayState");
                if (s.optJSONObject("NowPlayingItem") == null || state == null) continue;
                if (!state.optBoolean("IsPaused",false)) return 1;
                result = 0;
            }
            return result;
    }

    private static final Runnable check = new Runnable() {
        public void run() {
            int active;
            try { active = playback(); }
            catch (Exception e) {
                event("session-check-failed " + e.getClass().getSimpleName());
                if (lock.isHeld()) handler.postDelayed(this,10000);
                return; // A failed check must never extend the timeout.
            }
            if (active == 1 || active == -1 && SystemClock.elapsedRealtime() < grace) {
                hold();
                handler.postDelayed(this,10000);
            } else {
                release();
                if (active == 0) handler.postDelayed(this,10000);
            }
        }
    };

    private static void readEvents() {
        try (RandomAccessFile f=new RandomAccessFile(log,"r")) {
            long end=f.length();
            if (offset>end) offset=0;
            f.seek(Math.max(offset,end-65536));
            byte[] buf = new byte[(int)(end-f.getFilePointer())];
            f.readFully(buf);
            String text=new String(buf,"ISO-8859-1");
            int last=text.lastIndexOf('\n');
            offset=last<0 ? end-buf.length : end-buf.length+last+1;
            for (String line:text.substring(0,last+1).split("\n")) {
                if (line.contains("WebSocketManager: WS ") && line.contains("request")
                        || line.contains("MediaInfoHelper: User policy")
                        || line.contains("SessionManager: User ") && line.contains("started playback")) {
                    grace=SystemClock.elapsedRealtime()+30000;
                    hold();
                    handler.removeCallbacks(check);
                    handler.postDelayed(check,5000);
                } else if (line.contains("SessionManager: User ") && line.contains("stopped playback")) {
                    grace=0;
                    handler.removeCallbacks(check);
                    handler.postDelayed(check,1000);
                }
            }
        } catch (IOException e) { event("log-read-failed"); }
    }

    public static void main(String[] args) throws Exception {
        if (Looper.getMainLooper()==null) Looper.prepareMainLooper();
        HandlerThread worker = new HandlerThread("JellyWake-check");
        worker.start();
        handler=new Handler(worker.getLooper());
        Class<?> at=Class.forName("android.app.ActivityThread");
        Object thread=at.getMethod("systemMain").invoke(null);
        Context system=(Context)at.getMethod("getSystemContext").invoke(thread);
        Context app=system.createPackageContext("com.termux.nix",0);
        PowerManager pm=(PowerManager)app.getSystemService(Context.POWER_SERVICE);
        lock=pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"ROG6:Jellyfin");
        lock.setReferenceCounted(false);
        offset=log.length();
        observer=new FileObserver(".",FileObserver.MODIFY|FileObserver.CREATE|FileObserver.MOVED_TO) {
            public void onEvent(int mask,String path) {
                if ("jf.log".equals(path)) handler.post(JellyWake::readEvents);
            }
        };
        observer.startWatching();
        event("ready");
        hold();
        handler.postDelayed(check,1500);
        Looper.loop();
    }
}
