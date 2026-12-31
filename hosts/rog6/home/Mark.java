package se.nerg.roghem;

import android.content.Context;
import android.graphics.*;
import android.view.View;

final class Mark extends View {
    private final String icon;
    private final Paint pen = new Paint(Paint.ANTI_ALIAS_FLAG);

    Mark(Context context, String icon, int color) {
        super(context);
        this.icon = icon;
        pen.setColor(color);
        pen.setStrokeWidth(1.85f);
        pen.setStrokeCap(Paint.Cap.ROUND);
        pen.setStrokeJoin(Paint.Join.ROUND);
    }

    private void lines(Canvas c, float... xy) {
        Path p = new Path();
        p.moveTo(xy[0],xy[1]);
        for (int i=2;i<xy.length;i+=2) p.lineTo(xy[i],xy[i+1]);
        c.drawPath(p,pen);
    }

    @Override protected void onDraw(Canvas c) {
        c.scale(getWidth()/24f,getHeight()/24f);
        pen.setStyle(Paint.Style.STROKE);
        switch (icon) {
            case "sun":
                c.drawCircle(12,12,5,pen);
                for(int i=0;i<8;i++){
                    c.drawLine(12,1,12,3,pen);
                    c.rotate(45,12,12);
                }
                break;
            case "Terminal":
                c.drawRoundRect(2,4,22,20,4,4,pen);
                lines(c,6,9,9,12,6,15);
                c.drawLine(12,15,17,15,pen);
                break;
            case "Tailscale":
                pen.setStyle(Paint.Style.FILL);
                for (int y=5;y<21;y+=7) for (int x=5;x<21;x+=7) {
                    pen.setAlpha(y==12 || (x==12 && y==5) ? 255:90);
                    c.drawCircle(x,y,2.55f,pen);
                }
                pen.setAlpha(255);
                break;
            case "System":
                c.drawCircle(12,12,7,pen);
                c.drawCircle(12,12,2.7f,pen);
                pen.setStrokeWidth(3.2f);
                for (int i=0;i<8;i++) {
                    c.drawLine(12,4,12,2.7f,pen);
                    c.rotate(45,12,12);
                }
                pen.setStrokeWidth(1.85f);
                break;
            case "Appar":
                for (int y=3;y<=14;y+=11) for (int x=3;x<=14;x+=11)
                    c.drawRoundRect(x,y,x+7,y+7,2,2,pen);
                break;
            case "Jellyfin":
                lines(c,12,2,22,20,2,20,12,2);
                pen.setStyle(Paint.Style.FILL);
                lines(c,12,10,15,16,9,16,12,10);
                break;
            case "Immich":
                pen.setStyle(Paint.Style.FILL);
                for (int i=0;i<5;i++) {
                    c.drawOval(10,1,16,11,pen);
                    c.rotate(72,12,12);
                }
                break;
            case "Radarr":
                c.drawCircle(12,12,9,pen);
                lines(c,10,7,15,12,10,17);
                break;
            case "Sonarr":
                c.drawCircle(12,12,8.5f,pen);
                lines(c,12,2,12,7); lines(c,12,17,12,22);
                lines(c,2,12,7,12); lines(c,17,12,22,12);
                c.drawCircle(12,12,1,pen);
                break;
            case "Transmission":
                lines(c,12,2,12,15); lines(c,6,9,12,15,18,9);
                lines(c,3,15,3,20,21,20,21,15);
                break;
            default:
                for (int y=3;y<=13;y+=10) {
                    c.drawRoundRect(2,y,22,y+8,2,2,pen);
                    c.drawPoint(6,y+4,pen);
                    c.drawLine(13,y+4,18,y+4,pen);
                }
        }
    }
}
