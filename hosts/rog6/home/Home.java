package se.nerg.roghem;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import java.net.Inet4Address;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import org.json.*;
import java.util.*;
import java.util.concurrent.*;

public final class Home extends Activity {
    private static final int WHITE=0xfff0f5ff,
        DIM=0xff9caec6, MINT=0xff62e1b4, BLUE=0xff73bafa, ORANGE=0xffffa781, PURPLE=0xffbd9cff, GOLD=0xffffe541;
    private static final int SIDE=28, GAP=14, BODY=100-SIDE-GAP;
    private static final String[] MAIN={"Jellyfin","Immich","Radarr","Sonarr","Transmission","WD · SMB"};
    private static final int[] ICONS={PURPLE,0xffff8aa7,0xffffcf62,0xff64d4fa,ORANGE,MINT};
    private static final int[] WINDOWS={900,3600,21600,86400};
    private static final Locale SV=Locale.forLanguageTag("sv-SE");
    private final TextView[] tabs=new TextView[4], health=new TextView[6];
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final Handler ui=new Handler(Looper.getMainLooper());
    private TextView cpu,ram,rx,tx,battery,batteryFlow,disk,status,date,more,encode,updated,gpu,ip,uptime,connection;
    private Plot load,memory,network;
    private LinearLayout body;
    private ScrollView scroll;
    private StatusView shared;
    private JSONObject services;
    private Dialog dialog;
    private int range;
    private volatile int generation;
    private boolean stale=true;
    private Backdrop screen;
    private final Rain rain=new Rain(System.nanoTime());
    private LinearLayout side;
    private SeekBar brightness;
    private TextView brightnessMode;
    private int level;
    private Playback full;
    private String previousImage;
    private Bitmap thumbnail;

    private static String elapsed(long seconds) {
        return String.format(Locale.ROOT,"%d:%02d",seconds/60,seconds%60);
    }

    private final class Playback {
        final LinearLayout panel, details;
        final ImageView image;
        final TextView title, position;
        final ProgressBar progress;

        Playback(LinearLayout parent) {
            panel=add(parent,row(true),-1,-2,0);
            panel.setVisibility(View.GONE);
            panel.setPadding(dp(6),dp(6),dp(10),dp(6));
            panel.setBackground(bubble(PURPLE,34));
            image=add(panel,new ImageView(Home.this),56,56,0);
            image.setScaleType(ImageView.ScaleType.CENTER_CROP);
            image.setBackground(bubble(PURPLE,28));
            image.setClipToOutline(true);
            details=add(panel,row(false),0,-2,1);
            title=add(details,label("",13,WHITE,true),-1,-2,0);
            title.setMaxLines(2);
            title.setEllipsize(android.text.TextUtils.TruncateAt.END);
            position=add(details,label("",11,PURPLE,false),-1,-2,0);
            progress=add(details,new ProgressBar(Home.this,null,android.R.attr.progressBarStyleHorizontal),-1,10,0);
            progress.setProgressTintList(android.content.res.ColorStateList.valueOf(PURPLE));
        }

        void show(JSONObject item) {
            panel.setVisibility(item==null?View.GONE:View.VISIBLE);
            image.setImageBitmap(thumbnail);
            if(item==null) return;
            image.setVisibility(thumbnail==null?View.GONE:View.VISIBLE);
            details.setPadding(thumbnail==null?0:dp(9),0,0,0);
            title.setText(item.optString("title"));
            long pos=item.optLong("position"),total=item.optLong("duration");
            position.setText((item.optBoolean("paused")?"Pausad":"Spelas nu")+" · "+elapsed(pos)
                +(total>0?" / "+elapsed(total):""));
            progress.setVisibility(total>0?View.VISIBLE:View.GONE);
            if(total>0) progress.setProgress((int)(pos*100/total));
        }
    }

    private void playback(JSONObject item) {
        String encoded=item==null?null:item.optString("image",null);
        if(!Objects.equals(encoded,previousImage)){
            previousImage=encoded;
            thumbnail=null;
            if(encoded!=null){
                byte[] bytes=android.util.Base64.decode(encoded,android.util.Base64.DEFAULT);
                thumbnail=BitmapFactory.decodeByteArray(bytes,0,bytes.length);
            }
        }
        full.show(item);
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        screen.invalidate();
        if(focused) getWindow().getInsetsController().hide(WindowInsets.Type.statusBars());
    }

    private int dp(int value) {return Math.round(value*getResources().getDisplayMetrics().density);}
    private LinearLayout row(boolean horizontal) {
        LinearLayout l=new LinearLayout(this);
        l.setOrientation(horizontal ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }
    private <T extends View> T add(LinearLayout parent,T child,int w,int h,float weight) {
        parent.addView(child,new LinearLayout.LayoutParams(w>0?dp(w):w,h>0?dp(h):h,weight));
        return child;
    }
    private void space(LinearLayout l,int size) {add(l,new Space(this),size,size,0);}
    private void expand(LinearLayout l) {add(l,new Space(this),0,1,1);}
    private String glassSource;

    private GradientDrawable bubble(int tint,int radius) {
        if(glassSource==null){
            try(java.io.InputStream in=getAssets().open("glass.agsl")){
                glassSource=new String(in.readAllBytes(),java.nio.charset.StandardCharsets.UTF_8);
            } catch(java.io.IOException e) {
                throw new IllegalStateException(e);
            }
        }
        RuntimeShader shader=new RuntimeShader(glassSource);
        Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
        paint.setShader(shader);
        shader.setFloatUniform("radius",dp(radius));
        shader.setFloatUniform("tint",Color.red(tint)/255f,Color.green(tint)/255f,Color.blue(tint)/255f);
        GradientDrawable g=new GradientDrawable(){
            @Override protected void onBoundsChange(Rect bounds) {
                super.onBoundsChange(bounds);
                shader.setFloatUniform("size",Math.max(1,bounds.width()),Math.max(1,bounds.height()));
            }

            @Override public void draw(Canvas c) {
                if(!c.isHardwareAccelerated()){
                    super.draw(c);
                    return;
                }
                Rect b=getBounds();
                paint.setAlpha(getAlpha());
                c.save();
                c.translate(b.left,b.top);
                c.drawRect(0,0,b.width(),b.height(),paint);
                c.restore();
            }
        };
        g.setColor((tint&0x00ffffff)|0x33000000);
        g.setCornerRadius(dp(radius));
        return g;
    }

    private void orb(LinearLayout parent,String name,int tint,int size) {
        FrameLayout orb=add(parent,new FrameLayout(this),size,size,0);
        orb.setBackground(bubble(tint,size/2));
        int icon=dp(size*3/5);
        orb.addView(new Mark(this,name,tint),new FrameLayout.LayoutParams(icon,icon,Gravity.CENTER));
    }
    private TextView label(String s,int size,int color,boolean bold) {
        TextView t=new TextView(this);
        t.setText(s);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setTypeface(Typeface.create(bold?"sans-serif-medium":"sans-serif",0));
        t.setGravity(Gravity.CENTER_VERTICAL);
        t.setIncludeFontPadding(false);
        return t;
    }
    private LinearLayout card(LinearLayout parent,int tint) {
        LinearLayout l=add(parent,row(false),-1,-2,0);
        l.setPadding(dp(18),dp(12),dp(18),dp(14));
        l.setBackground(bubble(tint,36));
        return l;
    }
    private TextView metric(LinearLayout parent,String name,int col,int color) {
        LinearLayout l=card(parent,color);
        LinearLayout title=add(l,row(true),-1,-2,0);
        title.addView(label(name,13,col==1?color:DIM,true));
        expand(title);
        title.addView(label(col==1?"GPU":"GiB",13,col==1?GOLD:DIM,true));
        LinearLayout values=add(l,row(true),-1,36,0);
        TextView value=add(values,label("–",22,color,true),0,-1,1);
        if(col==1){
            gpu=add(values,label("–",22,GOLD,true),-2,-1,0);
            load=add(l,new Plot(this,new int[]{1,6},new int[]{color,GOLD}),-1,64,0);
        } else {
            memory=add(l,new Plot(this,new int[]{col},new int[]{color}),-1,64,0);
        }
        return value;
    }
    private static final float GREEN_LINE=.301f, WHITE_LINE=.381f;

    private final class Backdrop extends FrameLayout {
        private long previous;
        private final Paint bead=new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path stream=new Path();
        private final int[] colors=new int[Rain.CHANNELS];
        private final Shader[] liquids=new Shader[Rain.CHANNELS];

        private void tint(int slot,int color) {
            if(colors[slot]==color)return;
            colors[slot]=color;
            liquids[slot]=new RadialGradient(-.35f,-.35f,1.42f,
                new int[]{0xeaffffff,color & 0xdfffffff,color & 0x68ffffff,color,color & 0x96ffffff},
                new float[]{0,.32f,.62f,.9f,1},Shader.TileMode.CLAMP);
        }

        void activity(JSONObject last,boolean ok,boolean playing,boolean encoding) {
            int neutral=0xff87a8ba;
            if(stale || last==null){
                for(int i=0;i<colors.length;i++)tint(i,0xffffb536);
                return;
            }
            tint(0,levelColor(0xff18ff92,last.optDouble("system")/100,neutral));
            tint(1,levelColor(0xff448aff,last.optDouble("used")/last.optDouble("ram"),neutral));
            double rate=last.optDouble("rx",0)+last.optDouble("tx",0);
            tint(2,rate>.1?levelColor(0xff00edff,Math.log1p(rate)/Math.log(101),neutral):neutral);
            tint(3,!ok?0xffff3048:encoding?0xffff48bc:playing?0xffba70ff:neutral);
            tint(4,levelColor(GOLD,last.optDouble("gpu")/100,neutral));
        }

        private int levelColor(int color,double level,int fallback) {
            if(!Double.isFinite(level)||level<0)return fallback;
            double factor=.58+.42*Math.min(1,level);
            return Color.rgb((int)(Color.red(color)*factor),(int)(Color.green(color)*factor),(int)(Color.blue(color)*factor));
        }

        private final Paint shine=new Paint(Paint.DITHER_FLAG);
        private final Paint glass=new Paint(Paint.DITHER_FLAG);
        private final Shader tube=new LinearGradient(0,0,1,0,
            new int[]{Color.WHITE,Color.WHITE,0xff72ffb4,0xff238457,0xff092c20,Color.BLACK,
                      Color.BLACK,0xff1d262b,0xff73878e,0xffdce9ec,Color.WHITE,Color.WHITE},
            new float[]{0,.026f,.055f,.10f,.15f,.21f,.73f,.78f,.84f,.90f,.94f,1},Shader.TileMode.MIRROR);

        Backdrop() {
            super(Home.this);
            setBackgroundColor(Color.BLACK);
            setWillNotDraw(false);
            glass.setShader(tube);
            activity(null,false,false,false);
            shine.setShader(new RadialGradient(0,0,1,0xc0ffffff,0x00ffffff,Shader.TileMode.CLAMP));
        }

        private void flow(Canvas c,long now) {
            float width=getWidth()*(WHITE_LINE-GREEN_LINE);
            rain.advance(Math.min(.15f,(now-previous)/1000f),getHeight()/width);
            previous=now;
            for(Rain.Drop d:rain.drops){
                int slot=d.channel;
                if(!d.active)continue;
                float facing=(float)Math.cos(2*d.x);
                float visibility=Math.min(1,1+facing*2);
                if(visibility<=0)continue;
                float r=Math.min(d.r,.42f)*width;
                float x=.5f+(.5f+.45f*r/width)*(float)Math.sin(2*d.x);
                float speed=(float)Math.hypot(d.vx,d.vy);
                float stretch=Math.max(-.25f,Math.min(1,d.stretch));
                c.save();
                c.translate(getWidth()*GREEN_LINE+x*width,d.y*width);
                float angle=speed>.05f?(float)Math.toDegrees(Math.atan2(-d.vx*facing,d.vy)):0;
                c.rotate(angle);
                c.scale(r*(.64f+.36f*Math.max(0,facing))*visibility/(1+.38f*stretch),r*visibility);
                float tail=1+1.6f*stretch;
                stream.rewind();
                stream.moveTo(0,-tail);
                stream.cubicTo(.58f/tail,-tail,1,-.82f,1,0);
                stream.cubicTo(1,1.35f,-1,1.35f,-1,0);
                stream.cubicTo(-1,-.82f,-.58f/tail,-tail,0,-tail);
                stream.close();
                bead.setStyle(Paint.Style.FILL);
                if(speed>1){
                    bead.setColor(colors[slot] & 0x36ffffff);
                    bead.setStrokeWidth(.12f);
                    bead.setStrokeCap(Paint.Cap.ROUND);
                    bead.setStyle(Paint.Style.STROKE);
                    bead.setShader(null);
                    c.drawLine(0,-tail,0,-tail-.3f*speed,bead);
                    bead.setStyle(Paint.Style.FILL);
                }
                bead.setAlpha(255);
                bead.setShader(liquids[slot]);
                c.drawPath(stream,bead);
                bead.setShader(null);
                bead.setStyle(Paint.Style.STROKE);
                bead.setStrokeWidth(.065f);
                bead.setColor(colors[slot]);
                c.drawPath(stream,bead);
                bead.setStyle(Paint.Style.FILL);
                c.clipPath(stream);
                float edge=x<.5f?-x:1-x;
                float reflection=-edge/d.r*.55f;
                bead.setColor(x<.5f?0xa4a2ffdd:0xbceafaff);
                c.drawOval(reflection-.13f,-1.1f,reflection+.13f,.64f,bead);
                bead.setColor(0xefffffff);
                c.drawOval(-.56f,-.72f,-.22f,-.12f,bead);
                bead.setColor(0x99a6faff);
                c.drawCircle(.35f,.48f,.15f,bead);
                c.restore();
            }
        }

        @Override protected void onDraw(Canvas c) {
            c.save();
            c.translate(getWidth()*GREEN_LINE,0);
            c.scale(getWidth()*(WHITE_LINE-GREEN_LINE),1);
            c.drawRect(-.27f,0,1.27f,getHeight(),glass);
            c.restore();
            boolean flowing=hasWindowFocus() && android.animation.ValueAnimator.areAnimatorsEnabled();
            if(flowing){
                long now=SystemClock.uptimeMillis();
                float phase=(now%26000L)/26000f;
                c.save();
                c.translate(getWidth()*GREEN_LINE,0);
                c.scale(getWidth()*(WHITE_LINE-GREEN_LINE),1);
                c.translate(.12f,getHeight()*(1.6f*phase-.25f));
                c.scale(.088f,getHeight()*.25f);
                c.drawRect(-1,-1,1,1,shine);
                c.translate(.76f/.088f,-.36f);
                c.drawRect(-1,-1,1,1,shine);
                c.restore();
                flow(c,now);
                postInvalidateDelayed(40);
            }
        }
    }

    private void sidebar() {
        side.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout time=add(side,row(false),-1,86,0);
        time.setGravity(Gravity.CENTER);
        time.setBackground(bubble(BLUE,43));
        TextClock clock=add(time,new TextClock(this),-1,-2,0);
        clock.setFormat12Hour("HH:mm");
        clock.setFormat24Hour("HH:mm");
        clock.setTextSize(28);
        clock.setGravity(Gravity.CENTER);
        clock.setLetterSpacing(-.04f);
        clock.setTextColor(WHITE);
        clock.setIncludeFontPadding(false);
        clock.setOnClickListener(v->refresh());
        date=add(time,label("",11,DIM,false),-2,21,0);
        space(side,9);
        add(side,label("Tjänster",14,WHITE,true),-2,-2,0);
        for(int i=0;i<MAIN.length;i++){
            LinearLayout tile=add(side,row(false),-1,78,0);
            tile.setGravity(Gravity.CENTER);
            orb(tile,MAIN[i],ICONS[i],38);
            space(tile,4);
            add(tile,label(MAIN[i],12,WHITE,true),-2,-2,0);
            health[i]=add(tile,label("–",11,DIM,false),-2,-2,0);
            tile.setOnClickListener(v->serviceList());
        }
        more=add(side,label("",12,BLUE,true),-2,36,0);
        more.setPadding(dp(7),0,dp(7),0);
        more.setBackground(bubble(BLUE,18));
        more.setOnClickListener(v->serviceList());
        space(side,8);
        LinearLayout info=add(side,row(false),-1,-2,0);
        info.setPadding(0,dp(12),0,dp(10));
        info.setGravity(Gravity.CENTER_HORIZONTAL);
        info.setBackground(bubble(BLUE,36));
        connection=add(info,label("Lokalt IP",11,DIM,false),-2,-2,0);
        ip=add(info,label("–",12,WHITE,true),-2,28,0);
        ip.setOnClickListener(v->launch(new Intent(Settings.ACTION_WIFI_SETTINGS)));
        space(info,6);
        add(info,label("Drifttid",11,DIM,false),-2,-2,0);
        uptime=add(info,label("–",11,WHITE,true),-2,28,0);
    }

    private void applyBrightness() {
        WindowManager.LayoutParams params=getWindow().getAttributes();
        params.screenBrightness=level==0?WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE:level/100f;
        getWindow().setAttributes(params);
        brightnessMode.setText(level==0?"Auto":level+" %");
    }

    private void followSystem() {
        int value=Settings.System.getInt(getContentResolver(),Settings.System.SCREEN_BRIGHTNESS,128);
        brightness.setProgress(Math.round(value*100f/255));
    }

    private void brightnessControl() {
        LinearLayout line=add(body,row(true),-1,42,0);
        orb(line,"sun",0xffffcf62,28);
        brightness=add(line,new SeekBar(this),0,42,1);
        brightness.setContentDescription("Ljusstyrka på hemskärmen");
        brightness.setMin(1);
        brightness.setMax(100);
        brightness.setProgressTintList(android.content.res.ColorStateList.valueOf(MINT));
        GradientDrawable thumb=bubble(MINT,11);
        thumb.setSize(dp(22),dp(22));
        brightness.setThumb(thumb);
        brightness.setThumbOffset(dp(11));
        brightnessMode=add(line,label("",12,BLUE,true),48,42,0);
        brightnessMode.setBackground(bubble(BLUE,24));
        brightnessMode.setGravity(Gravity.CENTER);
        brightnessMode.setContentDescription("Använd systemets ljusstyrka");
        brightnessMode.setOnClickListener(v->{
            level=0;
            getPreferences(0).edit().remove("brightness").apply();
            followSystem();
            applyBrightness();
        });
        level=getPreferences(0).getInt("brightness",0);
        if(level==0) followSystem();
        else brightness.setProgress(level);
        brightness.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
            public void onStartTrackingTouch(SeekBar bar) {}
            public void onStopTrackingTouch(SeekBar bar) {}
            public void onProgressChanged(SeekBar bar,int value,boolean user) {
                if(!user) return;
                level=value;
                applyBrightness();
                getPreferences(0).edit().putInt("brightness",level).apply();
            }
        });
        applyBrightness();
    }

    private void dashboard() {
        LinearLayout identity=add(body,row(true),-1,42,0);
        orb(identity,"server",MINT,30);
        space(identity,6);
        identity.addView(label("ROG 6",18,WHITE,true));
        expand(identity);
        status=add(identity,label("Ansluter…",12,MINT,true),-2,28,0);
        status.setPadding(dp(8),0,dp(8),0);
        identity.setOnClickListener(v->refresh());
        battery=add(body,label("",13,WHITE,false),-1,22,0);
        batteryFlow=add(body,label("",12,MINT,true),-1,21,0);
        disk=add(body,label("",12,DIM,false),-1,21,0);
        brightnessControl();
        full=new Playback(body);
        encode=add(body,label("",12,PURPLE,true),-1,-2,0);
        encode.setVisibility(View.GONE);
        space(body,12);
        LinearLayout times=add(body,row(true),-1,36,0);
        String[] names={"15 min","1 h","6 h","24 h"};
        for(int i=0;i<names.length;i++){
            int n=i;
            TextView t=tabs[i]=add(times,label(names[i],12,DIM,true),0,34,1);
            ((LinearLayout.LayoutParams)t.getLayoutParams()).setMargins(dp(1),0,dp(1),0);
            t.setGravity(Gravity.CENTER);
            t.setOnClickListener(v->{
                range=n;
                getPreferences(0).edit().putInt("range",n).apply();
                refresh();
            });
        }
        space(body,8);
        cpu=metric(body,"CPU",1,MINT);
        space(body,10);
        ram=metric(body,"RAM",2,BLUE);
        space(body,10);
        LinearLayout net=card(body,PURPLE);
        net.addView(label("Nätverk  ·  Mbit/s",13,DIM,true));
        LinearLayout rates=add(net,row(true),-1,36,0);
        rx=add(rates,label("↓ –",15,MINT,true),-2,-2,0);
        expand(rates);
        tx=add(rates,label("↑ –",15,BLUE,true),-2,-2,0);
        network=add(net,new Plot(this,new int[]{4,5},new int[]{MINT,BLUE}),-1,71,0);
        updated=add(body,label("",12,DIM,false),-1,36,0);
        updated.setOnClickListener(v->refresh());
    }

    private void dock(LinearLayout root) {
        LinearLayout nav=add(root,row(true),-1,-2,0);
        nav.setPadding(dp(6),dp(9),dp(6),dp(9));
        String[] names={"Terminal","Tailscale","System","Appar"};
        for(String name:names){
            if(name.equals("Tailscale")) add(nav,new Space(this),0,1,GAP);
            LinearLayout button=add(nav,row(false),0,-2,name.equals("Terminal")?SIDE:BODY/3f);
            button.setGravity(Gravity.CENTER);
            orb(button,name,BLUE,40);
            space(button,5);
            add(button,label(name,12,DIM,true),-2,-2,0);
            button.setOnClickListener(v->{
                if(name.equals("Appar")) apps();
                else if(name.equals("System")) launch(new Intent(Settings.ACTION_SETTINGS));
                else launch(getPackageManager().getLaunchIntentForPackage(name.equals("Terminal")?"com.termux.nix":"com.tailscale.ipn"));
            });
        }
    }
    private void launch(Intent intent) {
        try {
            if(intent!=null) {
                startActivity(intent);
                return;
            }
        } catch (ActivityNotFoundException | SecurityException ignored) {}
        Toast.makeText(this,"Kunde inte öppna appen",Toast.LENGTH_SHORT).show();
    }

    private void apps() {
        PackageManager pm=getPackageManager();
        Intent query=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> apps=new ArrayList<>(pm.queryIntentActivities(query,0));
        apps.sort(new ResolveInfo.DisplayNameComparator(pm));
        String[] names=new String[apps.size()];
        for (int i=0;i<names.length;i++) names[i]=apps.get(i).loadLabel(pm).toString();
        dialog=new AlertDialog.Builder(this).setTitle("Alla appar").setItems(names,(d,i)->{
            ActivityInfo info=apps.get(i).activityInfo;
            launch(Intent.makeMainActivity(new ComponentName(info.packageName,info.name)));
        }).setNeutralButton("Välj hemapp",(d,i)->launch(new Intent(Settings.ACTION_HOME_SETTINGS))).show();
    }

    private String response(String name) {
        if(stale || services==null) return "Ej aktuellt";
        if(services.isNull(name)) return "Inget svar";
        if("process".equals(services.optString(name))) return "Körs";
        int ms=services.optInt(name);
        return ms>=1000?fmt(ms/1000.0,1)+" s":ms==0?"<1 ms":ms+" ms";
    }
    private int color(String name) {
        return stale ? DIM : services.isNull(name) ? ORANGE:MINT;
    }
    private void serviceList() {
        if(services==null) { refresh(); return; }
        ScrollView view=new ScrollView(this);
        LinearLayout list=row(false);
        view.addView(list);
        list.setPadding(dp(21),dp(12),dp(21),dp(8));
        List<String> names=new ArrayList<>();
        services.keys().forEachRemaining(names::add);
        names.sort(Comparator.comparing(n->!services.isNull(n)));
        for(String name:names){
            LinearLayout line=add(list,row(true),-1,-2,0);
            add(line,label(name,15,WHITE,false),0,42,1);
            line.addView(label(response(name),14,color(name),true));
        }
        dialog=new AlertDialog.Builder(this).setTitle("Alla tjänster").setView(view)
            .setPositiveButton("Stäng",null).show();
    }

    private static String fmt(double v,int places) {
        return Double.isFinite(v) ? String.format(SV,"%."+places+"f",v) : "–";
    }
    private void draw(JSONObject data) {
        JSONObject last=data==null?null:data.optJSONObject("last");
        long time=last==null?0:last.optLong("t");
        stale=time==0 || Math.abs(System.currentTimeMillis()/1000-time)>120;
        services=last==null?null:last.optJSONObject("services");
        if(services==null) stale=true;
        int up=0;
        for(int i=0;i<MAIN.length;i++){
            String name=MAIN[i];
            if(!stale && !services.isNull(name)) up++;
            health[i].setText(response(name));
            health[i].setTextColor(color(name));
        }
        boolean ok=!stale && up==MAIN.length;
        status.setText(stale ? "●  Ej aktuellt" : "●  "+up+" av 6 aktiva");
        status.setTextColor(ok?MINT:ORANGE);
        if(!Objects.equals(status.getTag(),ok)){
            status.setBackground(bubble(ok?MINT:ORANGE,14));
            status.setTag(ok);
        }

        more.setText(services==null?"Försök igen":"Visa alla "+services.length()+"  ›");
        updated.setText(time==0?"Status saknas · Tryck för att försöka igen":
            (stale?"Senast ":"Uppdaterad ")+new java.text.SimpleDateFormat(stale?"d MMM HH:mm":"HH:mm:ss",SV).format(new Date(time*1000)));
        if(last==null) last=new JSONObject();
        disk.setText(fmt(last.optDouble("free"),0)+" GiB ledigt");
        cpu.setText(fmt(last.optDouble("system"),1)+" %");
        gpu.setText(last.isNull("gpu")?"–":fmt(last.optDouble("gpu"),1)+" %");
        ram.setText(fmt(last.optDouble("used"),1)+" / "+fmt(last.optDouble("ram"),1));
        rx.setText("↓ "+fmt(last.optDouble("rx"),2));
        tx.setText("↑ "+fmt(last.optDouble("tx"),2));
        JSONObject playing=data==null?null:data.optJSONObject("playing");
        playback(playing);
        JSONArray values=data==null?null:data.optJSONArray("points");
        if(values==null) values=new JSONArray();
        int seconds=WINDOWS[range], interval=data==null?30:data.optInt("step",30);
        double peak=.1;
        for(int i=0;i<values.length();i++){
            JSONArray p=values.optJSONArray(i);
            if(p!=null) peak=Math.max(peak,Math.max(p.optDouble(4,0),p.optDouble(5,0)));
        }
        load.update(values,time,seconds,100,interval);
        memory.update(values,time,seconds,last.optDouble("ram",16),interval);
        network.update(values,time,seconds,peak*1.1,interval);
        JSONArray sessions=data==null?null:data.optJSONArray("encoding");
        StringBuilder text=new StringBuilder();
        boolean encoding=false;
        if(sessions!=null) for(int i=0;i<sessions.length();i++){
            JSONObject s=sessions.optJSONObject(i);
            if(s==null) continue;
            if(!s.optBoolean("paused"))encoding=true;
            if(text.length()>0) text.append("\n");
            text.append("Jellyfin · ").append(s.optBoolean("paused")?"Pausad":"Transkodar");
            if(!s.isNull("video")) text.append(" · ").append(s.optString("video").toUpperCase(Locale.ROOT));
            if(!s.isNull("height")) text.append(" · ").append(s.optInt("height")).append("p");
            if(s.optBoolean("mediaCodec")) text.append(" · HW");
            if(!s.isNull("percent")) text.append(" · ").append(fmt(s.optDouble("percent"),0)).append(" %");
        }
        screen.activity(last,ok,playing!=null && !playing.optBoolean("paused"),encoding);
        encode.setText(text);
        encode.setVisibility(text.length()==0?View.GONE:View.VISIBLE);
    }

    private void updateNetwork() {
        ConnectivityManager manager=getSystemService(ConnectivityManager.class);
        for(Network n:manager.getAllNetworks()){
            NetworkCapabilities caps=manager.getNetworkCapabilities(n);
            if(caps==null || !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)) continue;
            if(!caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                    && !caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)) continue;
            LinkProperties props=manager.getLinkProperties(n);
            if(props==null) continue;
            for(LinkAddress a:props.getLinkAddresses()) {
                if(!(a.getAddress() instanceof Inet4Address)) continue;
                ip.setText(a.getAddress().getHostAddress());
                if(caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)){
                    connection.setText("Ethernet");
                } else {
                    int dbm=caps.getSignalStrength();
                    connection.setText(dbm>=-126 && dbm<0?"Wi-Fi  "+dbm+" dBm":"Wi-Fi");
                }
                return;
            }
        }
        connection.setText("Lokalt IP");
        ip.setText("Frånkopplad");
    }

    private void refresh() {
        int request=++generation, period=range;
        ui.removeCallbacksAndMessages(null);
        for(int i=0;i<tabs.length;i++){
            if(!Objects.equals(tabs[i].getTag(),i==range)){
                tabs[i].setBackground(bubble(i==range?MINT:0xff506785,17));
                tabs[i].setTag(i==range);
            }
            tabs[i].setTextColor(i==range?MINT:DIM);
        }
        if(level==0) followSystem();
        updateNetwork();
        long min=SystemClock.elapsedRealtime()/60000;
        uptime.setText((min>=1440 ? min/1440+" d ":"")+(min/60)%24+" h "+min%60+" min");
        String day=new java.text.SimpleDateFormat("EEE d MMM",SV).format(new Date());
        date.setText(Character.toUpperCase(day.charAt(0))+day.substring(1));
        Intent b=registerReceiver(null,new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        boolean powered=b!=null && b.getIntExtra(BatteryManager.EXTRA_PLUGGED,0)!=0;
        if(b!=null){
            int state=b.getIntExtra(BatteryManager.EXTRA_STATUS,BatteryManager.BATTERY_STATUS_UNKNOWN);
            String power=state==BatteryManager.BATTERY_STATUS_CHARGING?"Laddar":powered?"Ansluten":"Batteri";
            int ua=getSystemService(BatteryManager.class).getIntProperty(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW);
            int mv=b.getIntExtra(BatteryManager.EXTRA_VOLTAGE,0);
            String flow="Batterieffekt –";
            if(ua!=Integer.MIN_VALUE && mv>0){
                double ma=Math.abs(ua)/1000.0;
                String direction=ua>0?"Till batteriet":ua<0?"Från batteriet":"Batterinetto";
                flow=direction+"  "+fmt(ma*mv/1e6,2)+" W · "+fmt(ma,0)+" mA";
            }
            batteryFlow.setText(flow);
            battery.setText(power+"  "+b.getIntExtra("level",0)+" %   ·   "+fmt(b.getIntExtra("temperature",0)/10.0,1)+" °C");
        }
        String key=getSharedPreferences("local",0).getString("key",null);
        worker.execute(()->{
            if(request!=generation) return;
            JSONObject result;
            try {result=Stats.read(key,period);}
            catch(Exception e) {result=null;}
            JSONObject data=result;
            ui.post(()->{
                if(request!=generation) return;
                draw(data);
                ui.postDelayed(this::refresh,10000);
            });
        });
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(Color.BLACK);
        getWindow().setNavigationBarColor(Color.BLACK);
        range=getPreferences(0).getInt("range",0);
        screen=new Backdrop();
        LinearLayout root=row(false);
        screen.addView(root);
        String key=getSharedPreferences("local",0).getString("key","");
        if(key.matches("[a-fA-F0-9]{64}")){
            byte[] secret=new byte[32];
            for(int i=0;i<32;i++) secret[i]=(byte)Integer.parseInt(key.substring(i*2,i*2+2),16);
            shared=new StatusView(this,secret);
            add(root,shared,-1,0,1);
        } else {
            scroll=add(root,new ScrollView(this),-1,0,1);
            LinearLayout columns=row(true);
            columns.setGravity(Gravity.TOP);
            columns.setPadding(0,dp(32),0,dp(28));
            scroll.addView(columns);
            side=add(columns,row(false),0,-2,SIDE);
            side.setPadding(dp(6),0,dp(4),0);
            add(columns,new Space(this),0,1,GAP);
            body=add(columns,row(false),0,-2,BODY);
            body.setPadding(dp(4),0,dp(13),0);
            sidebar();
            dashboard();
        }
        dock(root);
        setContentView(screen);
        getWindow().getInsetsController().setSystemBarsBehavior(
            WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0,this::top);
    }
    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if(dialog!=null) dialog.dismiss();
        top();
    }
    private void top(){
        if(shared!=null) shared.scrollTo(0,0); else scroll.scrollTo(0,0);
    }
    @Override protected void onResume() {super.onResume();if(shared!=null) shared.onResume(); else refresh();}
    @Override protected void onPause() {
        generation++;
        ui.removeCallbacksAndMessages(null);
        if(shared!=null) shared.onPause();
        super.onPause();
    }
    @Override protected void onDestroy() {if(shared!=null){((android.view.ViewGroup)shared.getParent()).removeView(shared); shared.destroy();} worker.shutdownNow();super.onDestroy();}
}
