package se.nerg.medier;

import android.app.PendingIntent;
import android.appwidget.*;
import android.content.*;
import android.widget.RemoteViews;
import java.io.*;
import java.net.*;
import java.util.*;
import org.json.*;
import android.webkit.*;
import android.graphics.*;
import android.os.*;
import android.view.View;
import java.util.concurrent.*;


public class Widget extends AppWidgetProvider {
    static final String OPEN = "se.nerg.medier.STATUS";
    private static final String REFRESH = "se.nerg.medier.REFRESH";

    @Override public void onReceive(Context context, Intent intent) {
        if (!AppWidgetManager.ACTION_APPWIDGET_OPTIONS_CHANGED.equals(intent.getAction()) && !Intent.ACTION_MY_PACKAGE_REPLACED.equals(intent.getAction()) && !REFRESH.equals(intent.getAction()) && !AppWidgetManager.ACTION_APPWIDGET_UPDATE.equals(intent.getAction())) {
            super.onReceive(context, intent);
            return;
        }
        Poll.schedule(context);
        PendingResult result = goAsync();
        new Thread(() -> {
            try { update(context); }
            finally { result.finish(); }
        }).start();
    }

    static JSONObject fetch(String path) throws IOException, JSONException {
        HttpURLConnection conn = (HttpURLConnection)new URL(Target.url(2) + path).openConnection();
        conn.setConnectTimeout(2500);
        conn.setReadTimeout(3500);
        conn.setInstanceFollowRedirects(false);
        try (InputStream input = conn.getInputStream();
             ByteArrayOutputStream data = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            for (int n; (n = input.read(buffer)) != -1;) {
                if (data.size() + n > 262144) throw new IOException();
                data.write(buffer, 0, n);
            }
            return new JSONObject(data.toString("UTF-8"));
        } finally {
            conn.disconnect();
        }
    }

    private static String value(double number, String format) {
        return Double.isFinite(number) ? String.format(Locale.getDefault(), format, number) : "–";
    }

    static PendingIntent open(Context context) {
        Intent intent = new Intent(context, Main.class).setAction(OPEN)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return PendingIntent.getActivity(context, 0, intent, PendingIntent.FLAG_IMMUTABLE);
    }

    static void update(Context context) {
        Context app=context.getApplicationContext();
        AppWidgetManager manager=AppWidgetManager.getInstance(app);
        int[] ids=manager.getAppWidgetIds(new ComponentName(app,Widget.class));
        CountDownLatch done=new CountDownLatch(ids.length);
        List<Capture> captures=new ArrayList<>();
        for(int id:ids){
            Capture capture=new Capture(app,manager,id,done);
            captures.add(capture);
            capture.handler.post(capture::start);
        }
        try { done.await(8,TimeUnit.SECONDS); }
        catch(InterruptedException e){Thread.currentThread().interrupt();}
        finally { for(Capture capture:captures) capture.handler.post(capture::close); }
    }

    private static final class Capture {
        static final Map<Integer,Capture> running=new HashMap<>();
        final Handler handler=new Handler(Looper.getMainLooper());
        final CountDownLatch done;
        final Context app;
        final AppWidgetManager manager;
        final int id;
        WebView page;
        int attempts;
        boolean closed;
        Capture(Context app,AppWidgetManager manager,int id,CountDownLatch done){
            this.app=app;this.manager=manager;this.id=id;this.done=done;
        }
        void start(){
            try {
                Capture previous=running.put(id,this);
                if(previous!=null) previous.close();
                page=new WebView(app);
                page.setLayerType(View.LAYER_TYPE_SOFTWARE,null);
                WebSettings settings=page.getSettings();
                settings.setJavaScriptEnabled(true);
                settings.setAllowFileAccess(false);
                settings.setAllowContentAccess(false);
                settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
                float scale=app.getResources().getDisplayMetrics().density;
                Bundle opts=manager.getAppWidgetOptions(id);
                boolean landscape=app.getResources().getConfiguration().orientation==android.content.res.Configuration.ORIENTATION_LANDSCAPE;
                int width=opts.getInt(landscape?AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH:AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH);
                int height=opts.getInt(landscape?AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT:AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT);
                float ratio=width>0 && height>0 ? (float)height/width : 270f/520;
                float cssWidth=ratio>1 ? Math.max(360,480/ratio) : Math.max(480,270/ratio);
                int w=Math.round(cssWidth*scale), h=Math.round(w*ratio);
                android.util.Log.i("MedierWidget","Widget dp "+width+" x "+height);
                page.measure(View.MeasureSpec.makeMeasureSpec(w,View.MeasureSpec.EXACTLY),
                             View.MeasureSpec.makeMeasureSpec(h,View.MeasureSpec.EXACTLY));
                page.layout(0,0,w,h);
                page.setWebViewClient(new WebViewClient(){
                    @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return true;}
                    @Override public void onPageFinished(WebView v,String url){
                        if(page!=null && attempts==0) check();
                    }
                });
                page.loadUrl(Target.url(2)+"#widget");
            } catch(RuntimeException e){close();}
        }
        void check(){
            attempts++;
            page.evaluateJavascript("document.querySelectorAll('#charts article').length===4 && (document.querySelector('#list time')!=null || "+attempts+">15)",ready->{
                if(page==null)return;
                if("true".equals(ready))handler.postDelayed(this::draw,250);
                else handler.postDelayed(this::check,200);
            });
        }
        void draw(){
            try {
                float factor=Math.min(1f,(float)Math.sqrt(230000.0/page.getWidth()/page.getHeight()));
                int bw=Math.round(page.getWidth()*factor), bh=Math.round(page.getHeight()*factor);
                Bitmap bmp=Bitmap.createBitmap(bw,bh,Bitmap.Config.ARGB_8888);
                Canvas canvas=new Canvas(bmp);
                canvas.scale(factor,factor);
                page.draw(canvas);
                int bright=0;
                for(int y=0;y<bh;y+=3)for(int x=0;x<bw;x+=3)
                    if(Color.green(bmp.getPixel(x,y))>120)bright++;
                if(bright<40)return;
                RemoteViews view=new RemoteViews(app.getPackageName(),R.layout.widget);
                view.setImageViewBitmap(R.id.page,bmp);
                view.setOnClickPendingIntent(R.id.panel,open(app));
                Intent refresh=new Intent(app,Widget.class).setAction(REFRESH);
                view.setOnClickPendingIntent(R.id.refresh,PendingIntent.getBroadcast(app,0,refresh,PendingIntent.FLAG_IMMUTABLE));
                manager.updateAppWidget(id,view);
                android.util.Log.i("MedierWidget","Status rendered");
            } catch(RuntimeException e){android.util.Log.w("MedierWidget",e.getClass().getSimpleName());}
            finally { close(); }
        }
        void close(){
            if(closed)return;
            closed=true;
            handler.removeCallbacksAndMessages(null);
            if(page!=null){page.destroy();page=null;}
            running.remove(id,this);
            done.countDown();
            android.util.Log.i("MedierWidget","Finished checks "+attempts);
        }
    }
}
