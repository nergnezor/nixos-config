package se.nerg.roghem;

import java.util.Random;

final class Rain {
    static final int CHANNELS=5;
    static final float CIRCUMFERENCE=(float)Math.PI;

    // All distances use the width of the tube as one unit.
    static final class Drop {
        boolean active;
        // x measures arc length from the front of the cylinder.
        float x,y,r,vx,vy,stretch,spring,held;
        int channel;
        float volume() { return r*r*r; }
    }

    final Drop[] drops=new Drop[32];
    private final Random random;
    private int nextChannel;
    private float next,remaining;
    private boolean started;

    Rain(long seed) {
        random=new Random(seed);
        for(int i=0;i<drops.length;i++) drops[i]=new Drop();
    }

    private void spawn(Drop d,float y,float radius) {
        d.active=true;
        d.channel=nextChannel;
        nextChannel=(nextChannel+1)%CHANNELS;
        d.x=(random.nextFloat()-.5f)*CIRCUMFERENCE*.62f;
        d.held=0;
        d.y=y;
        d.r=radius;
        d.vx=d.vy=d.stretch=d.spring=0;
    }

    void advance(float seconds,float height) {
        if(!started){
            for(int i=0;i<17;i++) spawn(drops[i],(i+.5f)*height/17,.09f+.2f*random.nextFloat());
            started=true;
        }
        remaining+=seconds*.48f;
        final float dt=1f/120;
        while(remaining>=dt){
            step(dt,height);
            remaining-=dt;
        }
    }

    private void slide(Drop d,float dt) {
        float speed=(float)Math.hypot(d.vx,d.vy);
        // The contact line resists motion in proportion to radius, weight to volume.
        float surface=1+.32f*(float)Math.sin(7*d.y+6*d.x)+.18f*(float)Math.sin(19*d.y-8*d.x);
        float pin=.034f*surface/(d.r*d.r);
        if(d.held>=.65f)pin=Math.min(pin,.82f);
        if(speed<.04f && pin>=1){
            d.held+=dt;
            d.vx=d.vy=0;
        } else {
            float drag=.17f/(d.r*d.r)+.55f*speed;
            float steer=.12f*(float)Math.sin(1.7*d.y+.6*Math.cos(6*d.x))+.08f*(float)Math.sin(4.3*d.y-.6*Math.cos(10*d.x));
            d.vx+=dt*(steer*d.vy*7-drag*d.vx);
            d.vy+=dt*(34-drag*d.vy);
            float scale=Math.max(0,1-dt*34*.62f*pin/Math.max(.0001f,(float)Math.hypot(d.vx,d.vy)));
            d.vx*=scale;
            d.vy*=scale;
            d.x+=d.vx*dt;
            d.y+=d.vy*dt;
        }
        d.spring+=(125*(.115f*speed-d.stretch)-14*d.spring)*dt;
        d.stretch+=d.spring*dt;
    }

    private void step(float dt,float height) {
        next-=dt;
        for(Drop d:drops){
            if(!d.active){
                if(next>0)continue;
                spawn(d,-.38f,.20f+.095f*random.nextFloat());
                next=.54f+random.nextFloat()*.52f;
            }
            if(d.y<0)d.vy=Math.max(1,d.vy);
            slide(d,dt);
            if(d.y>height+1.6f)d.active=false;
        }
        for(int i=0;i<drops.length;i++){
            Drop a=drops[i];
            if(!a.active || a.y<0 || a.y>height)continue;
            for(int j=i+1;j<drops.length;j++){
                Drop b=drops[j];
                if(!b.active || b.y<0 || b.y>height)continue;
                float dx=b.x-a.x,dy=b.y-a.y,reach=(a.r+b.r)*.94f;
                dx-=Math.round(dx/CIRCUMFERENCE)*CIRCUMFERENCE;
                if(dx*dx+dy*dy>reach*reach)continue;
                float volume=a.volume()+b.volume(),weight=b.volume()/volume;
                a.x+=dx*weight;
                a.y+=dy*weight;
                a.vx+=(b.vx-a.vx)*weight;
                a.vy+=(b.vy-a.vy)*weight;
                if(weight>.5f)a.channel=b.channel;
                a.r=(float)Math.cbrt(volume);
                a.spring-=18*weight*(1-weight);
                b.active=false;
            }
        }
    }
}
