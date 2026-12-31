package se.nerg.medier;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.*;
import android.os.*;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.Proxy;
import java.util.concurrent.*;
import java.io.*;

public class Main extends Activity {
    static final String TS="com.tailscale.ipn", CONNECT=TS+".CONNECT_VPN";
    static final int BG=0xff101a29, INK=0xffe6edf7;
    final String[] names={"Radarr","Sonarr","Status"};
    final int[] accents={0xffffc46b,0xff5cd6e8,0xff64e6bc};
    final WebView[] views=new WebView[names.length];
    final Button[] tabs=new Button[names.length];
    final Handler timer=new Handler(Looper.getMainLooper());
    final ExecutorService worker=Executors.newSingleThreadExecutor();
    FrameLayout body;
    LinearLayout notice;
    TextView message;
    Button retry,open;
    int selected,generation;
    boolean attempted,failed;

    int dp(int d){return Math.round(d*getResources().getDisplayMetrics().density);}
    Button button(String text,View.OnClickListener action){
        Button b=new Button(this);
        b.setText(text);
        b.setMinWidth(0);
        b.setSingleLine(true);
        b.setPadding(dp(3),0,dp(3),0);
        b.setAllCaps(false);
        b.setTextColor(INK);
        b.setBackgroundColor(0xff1d2b40);
        b.setOnClickListener(action);
        return b;
    }
    public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        LinearLayout bar=new LinearLayout(this);
        for(int i=0;i<names.length;i++){
            int index=i;
            tabs[i]=button(names[i],v->select(index));
            tabs[i].setTypeface(Typeface.DEFAULT_BOLD);
            bar.addView(tabs[i],new LinearLayout.LayoutParams(0,dp(52),1));
        }
        tabs[2].setOnLongClickListener(v -> {
            android.appwidget.AppWidgetManager widgets = getSystemService(android.appwidget.AppWidgetManager.class);
            return widgets.requestPinAppWidget(new android.content.ComponentName(this, Widget.class), null, null);
        });
        Button refresh=button("↻",v->{
            if(selected!=2 && views[selected]!=null)views[selected].clearCache(true);
            connect();
        });
        refresh.setTextSize(24);
        refresh.setContentDescription("Ladda om");
        bar.addView(refresh,dp(48),dp(52));

        body=new FrameLayout(this);
        root.addView(body,new LinearLayout.LayoutParams(-1,0,1));
        root.addView(bar);
        notice=new LinearLayout(this);
        notice.setOrientation(LinearLayout.VERTICAL);
        notice.setGravity(Gravity.CENTER);
        notice.setBackgroundColor(BG);
        notice.setPadding(dp(24),0,dp(24),0);
        message=new TextView(this);
        message.setGravity(Gravity.CENTER);
        message.setTextColor(INK);
        message.setTextSize(18);
        message.setPadding(0,0,0,dp(24));
        notice.addView(message);
        retry=button("Försök igen",v->{attempted=false;connect();});
        open=button("Öppna Tailscale",v->{
            Intent i=getPackageManager().getLaunchIntentForPackage(TS);
            if(i==null)i=new Intent(Intent.ACTION_VIEW,Uri.parse("https://play.google.com/store/apps/details?id="+TS));
            try{startActivity(i);}catch(Exception e){message.setText("Installera Tailscale från Google Play.");}
        });
        notice.addView(retry,dp(220),dp(52));
        notice.addView(new Space(this),1,dp(10));
        notice.addView(open,dp(220),dp(52));
        body.addView(notice);
        setContentView(root);
        Poll.schedule(this);
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != 0
                && !getPreferences(0).getBoolean("asked", false)) {
            getPreferences(0).edit().putBoolean("asked", true).apply();
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 1);
        }
        select(Widget.OPEN.equals(getIntent().getAction()) ? 2 : getPreferences(0).getInt("tab",0));
    }
    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (Widget.OPEN.equals(intent.getAction())) select(2);
    }
    void select(int i){
        if(i!=selected){
            getSystemService(android.view.inputmethod.InputMethodManager.class)
                .hideSoftInputFromWindow(body.getWindowToken(),0);
        }
        generation++;
        selected=i;
        getPreferences(0).edit().putInt("tab",i).apply();
        for(int j=0;j<names.length;j++){
            tabs[j].setBackgroundColor(i==j?accents[j]:BG);
            tabs[j].setTextColor(i==j?BG:INK);
            if(views[j]!=null)views[j].setVisibility(i==j?View.VISIBLE:View.GONE);
        }
        if(views[i]==null||views[i].getTag()==null||!vpn())connect();
        else {failed=false;notice.setVisibility(View.GONE);}
    }
    boolean vpn(){
        ConnectivityManager cm=getSystemService(ConnectivityManager.class);
        NetworkCapabilities caps=cm.getNetworkCapabilities(cm.getActiveNetwork());
        return caps!=null && caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN);
    }
    void status(String text,boolean error){
        failed=error;
        notice.setVisibility(View.VISIBLE);
        message.setText(text);
        retry.setVisibility(error?View.VISIBLE:View.GONE);
        open.setVisibility(error?View.VISIBLE:View.GONE);
    }
    void connect(){
        int ticket=++generation;
        status("Ansluter till "+names[selected]+" på ROG 6…",false);
        if(!vpn()&&!attempted){
            attempted=true;
            try{
                Intent i=new Intent(CONNECT).setPackage(TS);
                if(i.resolveActivity(getPackageManager())!=null)startActivity(i);
                else sendBroadcast(i.setClassName(TS,TS+".IPNReceiver"));
            }catch(RuntimeException ignored){}
        }
        check(ticket,selected,SystemClock.elapsedRealtime()+20000);
    }
    void check(int ticket,int tab,long deadline){
        if(ticket!=generation)return;
        worker.execute(()->{
            boolean ok=false;
            if(vpn()){
                try{
                    HttpURLConnection c=(HttpURLConnection)new URL(Target.url(tab)+"ping").openConnection(Proxy.NO_PROXY);
                    c.setUseCaches(false);
                    c.setInstanceFollowRedirects(false);
                    c.setConnectTimeout(3000);
                    c.setReadTimeout(3000);
                    try{ok=c.getResponseCode()==200;}finally{c.disconnect();}
                }catch(IOException ignored){}
            }
            boolean ready=ok;
            timer.post(()->{
                if(ticket!=generation)return;
                if(ready)show(tab);
                else if(SystemClock.elapsedRealtime()<deadline)
                    timer.postDelayed(()->check(ticket,tab,deadline),900);
                else status("Kan inte nå "+names[tab]+". Kontrollera att Tailscale är anslutet och att ROG 6 är igång.",true);
            });
        });
    }
    String recoveryScript(){
        try(BufferedReader in=new BufferedReader(new InputStreamReader(getAssets().open("recover.js"),"UTF-8"))){
            StringBuilder script=new StringBuilder();
            String line;
            while((line=in.readLine())!=null)script.append(line).append((char)10);
            return script.toString();
        }catch(IOException e){return "";}
    }
    void show(int i){
        if(views[i]==null){
            WebView web=new WebView(this);
            views[i]=web;
            if(!getPreferences(0).getBoolean("cacheV3",false)){
                web.clearCache(true);
                getPreferences(0).edit().putBoolean("cacheV3",true).apply();
            }
            body.addView(web,0);
            web.setBackgroundColor(BG);
            WebSettings settings=web.getSettings();
            settings.setJavaScriptEnabled(true);
            settings.setDomStorageEnabled(true);
            settings.setAllowFileAccess(false);
            settings.setAllowContentAccess(false);
            web.setWebChromeClient(new WebChromeClient());
            web.setWebViewClient(new WebViewClient(){
                public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){
                    return !Target.allowed(i,r.getUrl().toString());
                }
                public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest r){
                    if(Target.allowed(i,r.getUrl().toString()))return null;
                    return new WebResourceResponse("text/plain","utf-8",new ByteArrayInputStream(new byte[0]));
                }
                public void onPageFinished(WebView w,String url){
                    if(i==0 && Target.allowed(i,url))w.evaluateJavascript(recoveryScript(),null);
                }
                public boolean onRenderProcessGone(WebView w,RenderProcessGoneDetail detail){
                    body.removeView(w);
                    if(views[i]==w)views[i]=null;
                    w.destroy();
                    if(selected==i)status(names[i]+" stängdes av Android. Ladda om sidan.",true);
                    return true;
                }
                public void onReceivedHttpError(WebView w,WebResourceRequest r,WebResourceResponse response){
                    if(!r.isForMainFrame())return;
                    w.setTag(null);
                    if(selected==i)status(names[i]+" svarade med HTTP "+response.getStatusCode()+".",true);
                }
                public void onReceivedError(WebView w,WebResourceRequest r,WebResourceError e){
                    if(!r.isForMainFrame())return;
                    w.setTag(null);
                    if(selected==i)status("Anslutningen till "+names[i]+" bröts.",true);
                }
            });
        }
        notice.setVisibility(View.GONE);
        views[i].setTag(Boolean.TRUE);
        views[i].setVisibility(View.VISIBLE);
        views[i].loadUrl(Target.url(i));
    }
    public void onResume(){
        super.onResume();
        if(failed&&vpn())connect();
    }
    public void onBackPressed(){
        WebView w=views[selected];
        if(notice.getVisibility()!=View.VISIBLE&&w!=null&&w.canGoBack())w.goBack();
        else super.onBackPressed();
    }
    public void onDestroy(){
        generation++;
        timer.removeCallbacksAndMessages(null);
        worker.shutdownNow();
        for(WebView w:views)if(w!=null){body.removeView(w);w.destroy();}
        super.onDestroy();
    }
}
