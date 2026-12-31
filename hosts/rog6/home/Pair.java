package se.nerg.roghem;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

public final class Pair extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        String key = intent.getStringExtra("key");
        if (key != null && key.matches("[0-9a-f]{64}")) {
            context.getSharedPreferences("local", 0).edit().putString("key", key).apply();
        }
    }
}
