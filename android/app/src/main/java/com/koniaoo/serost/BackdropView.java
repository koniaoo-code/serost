package com.koniaoo.serost;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.view.View;

public class BackdropView extends View {
    private final Bitmap source;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final RectF dst = new RectF();

    public BackdropView(Context context, Bitmap source) {
        super(context);
        this.source = source;
    }

    @Override
    protected void onDraw(Canvas canvas) {
        float width = getWidth();
        float height = getHeight();
        if (width <= 0f || height <= 0f) {
            return;
        }
        float scale = Math.max(width / source.getWidth(), height / source.getHeight());
        float scaledW = source.getWidth() * scale;
        float scaledH = source.getHeight() * scale;
        float dx = (width - scaledW) / 2f;
        float dy = -(scaledH - height) * 0.2f;
        dst.set(dx, dy, dx + scaledW, dy + scaledH);
        canvas.drawBitmap(source, null, dst, paint);
    }
}
