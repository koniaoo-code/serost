package com.koniaoo.serost;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.view.View;

import java.util.Random;

public class CursorView extends View {
    public static final float SIZE_DP = 32f;
    private static final float GAP_DP = 18f;
    private static final float WANDER_SPEED_DP = 90f;
    private static final float TOUCH_HOLD_S = 1.2f;

    private final float density;
    private final float boundsW;
    private final float boundsH;
    private final Bitmap bitmap;
    private final Random rng = new Random();
    private final Paint border = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final float cornerRadiusPx;

    private float x;
    private float y;
    private float targetX;
    private float targetY;
    private float touchedFor;
    private boolean wandering;

    public CursorView(Context context, Bitmap source, float boundsW, float boundsH) {
        super(context);
        density = context.getResources().getDisplayMetrics().density;
        this.boundsW = boundsW;
        this.boundsH = boundsH;
        cornerRadiusPx = 9f * density;

        int sizePx = Math.max(1, Math.round(SIZE_DP * density));
        bitmap = makeRoundedBitmap(source, sizePx);
        border.setStyle(Paint.Style.STROKE);
        border.setStrokeWidth(1.5f * density);
        border.setColor(Color.argb(210, 255, 255, 255));

        x = clamp(boundsW * 0.65f, 0f, maxX());
        y = clamp(boundsH * 0.55f, 0f, maxY());
        pickWanderTarget();
        setX(x * density);
        setY(y * density);
    }

    private Bitmap makeRoundedBitmap(Bitmap source, int sizePx) {
        Bitmap out = Bitmap.createBitmap(sizePx, sizePx, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(out);
        Path clip = new Path();
        clip.addRoundRect(0f, 0f, sizePx, sizePx, cornerRadiusPx, cornerRadiusPx, Path.Direction.CW);
        canvas.clipPath(clip);
        float scale = Math.max(sizePx / (float) source.getWidth(), sizePx / (float) source.getHeight());
        float scaledW = source.getWidth() * scale;
        float scaledH = source.getHeight() * scale;
        RectF dst = new RectF(
                (sizePx - scaledW) / 2f,
                (sizePx - scaledH) / 2f,
                (sizePx + scaledW) / 2f,
                (sizePx + scaledH) / 2f);
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        canvas.drawBitmap(source, null, dst, paint);
        return out;
    }

    private float maxX() {
        return Math.max(0f, boundsW - SIZE_DP);
    }

    private float maxY() {
        return Math.max(0f, boundsH - SIZE_DP);
    }

    private static float clamp(float value, float min, float max) {
        return Math.max(min, Math.min(max, value));
    }

    private void pickWanderTarget() {
        targetX = rng.nextFloat() * maxX();
        targetY = rng.nextFloat() * maxY();
        wandering = true;
    }

    public void trackTouch(float px, float py) {
        targetX = clamp(px / density + GAP_DP, 0f, maxX());
        targetY = clamp(py / density + GAP_DP, 0f, maxY());
        touchedFor = 0f;
        wandering = false;
    }

    public void step(float dt) {
        if (!wandering) {
            touchedFor += dt;
            float k = Math.min(1f, dt * 22f);
            x += (targetX - x) * k;
            y += (targetY - y) * k;
            if (touchedFor >= TOUCH_HOLD_S) {
                pickWanderTarget();
            }
        } else {
            float dx = targetX - x;
            float dy = targetY - y;
            float distance = (float) Math.sqrt(dx * dx + dy * dy);
            if (distance < 3f) {
                pickWanderTarget();
            } else {
                float step = Math.min(distance, WANDER_SPEED_DP * dt);
                x += dx / distance * step;
                y += dy / distance * step;
            }
        }
        x = clamp(x, 0f, maxX());
        y = clamp(y, 0f, maxY());
        setX(x * density);
        setY(y * density);
    }

    @Override
    protected void onDraw(Canvas canvas) {
        canvas.drawBitmap(bitmap, 0f, 0f, null);
        float inset = 1f * density;
        canvas.drawRoundRect(
                inset,
                inset,
                getWidth() - inset,
                getHeight() - inset,
                Math.max(0f, cornerRadiusPx - inset),
                Math.max(0f, cornerRadiusPx - inset),
                border);
    }
}
