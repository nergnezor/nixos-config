package se.nerg.roghem;

import android.content.Context;
import android.graphics.*;
import android.view.View;
import org.json.JSONArray;

final class Plot extends View {
    private final int[] columns, colors;
    private final Paint pen = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path line = new Path();
    private JSONArray points = new JSONArray();
    private double end, span, top, gap;

    Plot(Context context, int[] columns, int[] colors) {
        super(context);
        this.columns = columns;
        this.colors = colors;
    }

    void update(JSONArray values, double timestamp, int seconds, double ceiling, int interval) {
        points = values;
        end = timestamp;
        span = seconds;
        gap = interval * 2.5;
        top = Math.max(.1, ceiling);
        invalidate();
    }

    @Override protected void onDraw(Canvas c) {
        float d = getResources().getDisplayMetrics().density;
        float w = getWidth()-9*d, h = getHeight()-10*d;
        c.translate(0, 5*d);
        pen.setStyle(Paint.Style.STROKE);
        pen.setStrokeWidth(d*.6f);
        pen.setColor(0x282f506c);
        for (int i=0; i<=3; i++) c.drawLine(0,h*i/3,w,h*i/3,pen);
        for (int j=0; j<columns.length; j++) {
            double previous = Double.NaN;
            line.reset();
            for (int i=0; i<=points.length(); i++) {
                JSONArray p = points.optJSONArray(i);
                double t = p == null ? Double.NaN : p.optDouble(0);
                double v = p == null ? Double.NaN : p.optDouble(columns[j]);
                if (!Double.isNaN(previous) && (Double.isNaN(v) || t-previous>gap)) {
                    drawSegment(c, colors[j], d);
                    previous = Double.NaN;
                    line.reset();
                }
                if (Double.isNaN(v) || Double.isNaN(t)) continue;
                float x = (float)(w*(1+(t-end)/span));
                float y = (float)(h*(1-Math.max(0, Math.min(1, v/top))));
                if (Double.isNaN(previous)) {
                    line.moveTo(x,y);
                } else line.lineTo(x,y);
                previous = t;
            }
        }
    }

    private void drawSegment(Canvas c, int color, float d) {
        pen.setStyle(Paint.Style.STROKE);
        pen.setStrokeWidth(1.7f*d);
        pen.setStrokeJoin(Paint.Join.ROUND);
        pen.setColor(color);
        c.drawPath(line,pen);
    }
}
