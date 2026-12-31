package se.nerg.medier;

import android.app.*;
import android.app.job.*;
import android.content.*;
import java.io.IOException;
import java.util.Date;
import org.json.*;

public class Poll extends JobService {
    private static final String CHANNEL = "denials";
    private static final int JOB = 612;

    static void schedule(Context context) {
        JobScheduler scheduler = context.getSystemService(JobScheduler.class);
        if (scheduler.getPendingJob(JOB) == null) {
            scheduler.schedule(new JobInfo.Builder(JOB, new ComponentName(context, Poll.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(900000).setPersisted(true).build());
        }
    }

    private void alerts() throws IOException, JSONException {
        NotificationManager manager = getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL,
            "Nekade inloggningar", NotificationManager.IMPORTANCE_HIGH));
        if (!manager.areNotificationsEnabled() ||
            manager.getNotificationChannel(CHANNEL).getImportance() == NotificationManager.IMPORTANCE_NONE) return;
        SharedPreferences prefs = getSharedPreferences(CHANNEL, MODE_PRIVATE);
        String since = prefs.getString("since", "0");
        JSONObject events = Widget.fetch("alerts/" + since);
        double latest = Double.parseDouble(since);
        for (String service : new String[]{"Immich", "Jellyfin"}) {
            if (!events.has(service)) continue;
            JSONArray pair = events.getJSONArray(service);
            double stamp = pair.getDouble(0);
            int count = pair.getInt(1);
            String text = count == 1 ? "En nekad inloggning" : count + " nekade inloggningar";
            manager.notify(service, JOB, new Notification.Builder(this, CHANNEL)
                .setSmallIcon(android.R.drawable.stat_notify_error)
                .setContentTitle(service + " på ROG 6")
                .setContentText(text + " · " + android.text.format.DateFormat.format("dd/MM HH:mm", new Date((long)(stamp * 1000))))
                .setContentIntent(Widget.open(this)).setAutoCancel(true).build());
            latest = Math.max(latest, stamp);
        }
        prefs.edit().putString("since", Double.toString(latest)).apply();
    }

    private static final String HEALTH = "health";
    private void notice(NotificationManager manager,String key,String text) {
        manager.notify("health:"+key,JOB,new Notification.Builder(this,HEALTH)
            .setSmallIcon(android.R.drawable.stat_notify_error)
            .setContentTitle("ROG 6 · Status").setContentText(text)
            .setStyle(new Notification.BigTextStyle().bigText(text))
            .setContentIntent(Widget.open(this)).setAutoCancel(true).build());
    }

    private void health(){
        NotificationManager manager=getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(HEALTH,
            "Driftavvikelser",NotificationManager.IMPORTANCE_HIGH));
        if(!manager.areNotificationsEnabled() ||
            manager.getNotificationChannel(HEALTH).getImportance()==NotificationManager.IMPORTANCE_NONE)return;
        SharedPreferences prefs=getSharedPreferences(HEALTH,MODE_PRIVATE);
        java.util.Set<String> old=prefs.getStringSet("active",java.util.Collections.emptySet());
        java.util.Set<String> current=new java.util.HashSet<>();
        long since=prefs.getLong("last",0);
        try {
            JSONObject data=Widget.fetch("data/3600");
            JSONArray issues=data.getJSONArray("incidents");
            JSONArray events=data.getJSONArray("changes");
            long stamp=data.getJSONObject("last").getLong("t");
            for(int i=0;i<issues.length();i++){
                JSONObject issue=issues.getJSONObject(i);
                String id=issue.getString("id");
                current.add(id);
                if(!old.contains(id))notice(manager,id,issue.getString("text"));
            }
            for(String id:old)if(!current.contains(id))manager.cancel("health:"+id,JOB);
            for(int i=events.length()-1;i>=0 && since>0;i--){
                JSONObject event=events.getJSONObject(i);
                String id=event.getString("id");
                if(event.getBoolean("ended") && event.getLong("t")>since && !current.contains(id))
                    notice(manager,id,"Återställt · "+event.getString("text"));
            }
            manager.cancel("health:offline",JOB);
            prefs.edit().putStringSet("active",current).putLong("last",stamp).remove("failed").apply();
            android.util.Log.i("MedierHealth","Kontroll klar: "+current.size());
        } catch(IOException|JSONException e){
            int failed=prefs.getInt("failed",0)+1;
            prefs.edit().putInt("failed",failed).apply();
            if(failed==2)notice(manager,"offline","Två kontroller misslyckades. Kontrollera ROG och Tailscale.");
        }
    }

    @Override public boolean onStartJob(JobParameters params) {
        new Thread(() -> {
            try { health(); alerts(); }
            catch (IOException | JSONException ignored) {
                // A later poll fetches missed events when Tailscale reconnects.
            } finally {
                Widget.update(this);
                jobFinished(params, false);
            }
        }).start();
        return true;
    }

    @Override public boolean onStopJob(JobParameters params) { return false; }
}
