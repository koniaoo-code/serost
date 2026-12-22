package com.koniaoo.serost;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Typeface;
import android.view.View;

public class CrashView extends View {
    private static final int BG = 0xFF1B1E24;
    private static final int ICON = 0xFFEEF1F6;
    private static final int HEAD_TEXT = 0xFFF4F5F7;
    private static final int SUB_TEXT = 0xFFB9BFCA;
    private static final String HEADING = "Oh no! Something has gone wrong.";
    private static final String SUBTITLE = "A problem has occurred and the system can\u2019t recover.";

    private final float density;
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint stroke = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint heading = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint sub = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path frown = new Path();

    public CrashView(Context context) {
        super(context);
        density = context.getResources().getDisplayMetrics().density;
        fill.setStyle(Paint.Style.FILL);
        fill.setColor(ICON);
        stroke.setStyle(Paint.Style.STROKE);
        stroke.setStrokeCap(Paint.Cap.ROUND);
        stroke.setStrokeJoin(Paint.Join.ROUND);
        stroke.setColor(ICON);
        heading.setColor(HEAD_TEXT);
        heading.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        heading.setTextAlign(Paint.Align.CENTER);
        sub.setColor(SUB_TEXT);
        sub.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL));
        sub.setTextAlign(Paint.Align.CENTER);
    }

    @Override
    protected void onDraw(Canvas canvas) {
        float width = getWidth() / density;
        float height = getHeight() / density;
        if (width <= 0f || height <= 0f) {
            return;
        }
        canvas.save();
        canvas.scale(density, density);
        canvas.drawColor(BG);

        float headingSize = Math.max(20f, Math.min(38f, width / 42f));
        float subSize = Math.max(12f, headingSize * 0.48f);
        heading.setTextSize(headingSize);
        sub.setTextSize(subSize);
        float maxTextWidth = width * 0.9f;
        float headingWidth = heading.measureText(HEADING);
        if (headingWidth > maxTextWidth) {
            heading.setTextSize(headingSize * maxTextWidth / headingWidth);
        }
        float subWidth = sub.measureText(SUBTITLE);
        if (subWidth > maxTextWidth) {
            sub.setTextSize(subSize * maxTextWidth / subWidth);
        }

        Paint.FontMetrics headingMetrics = heading.getFontMetrics();
        Paint.FontMetrics subMetrics = sub.getFontMetrics();
        float headingHeight = headingMetrics.descent - headingMetrics.ascent;
        float subHeight = subMetrics.descent - subMetrics.ascent;

        float iconWidth = Math.min(width * 0.17f, 230f);
        float iconHeight = iconWidth * 0.70f;
        float strokeWidth = Math.max(3f, iconWidth * 0.024f);
        float standHeight = iconHeight * 0.17f;
        float gapIcon = Math.max(20f, height * 0.05f);
        float gapText = Math.max(8f, height * 0.012f);
        float total = iconHeight + standHeight + gapIcon + headingHeight + gapText + subHeight;
        float top = (height - total) * 0.46f;
        float cx = width / 2f;
        float ix = cx - iconWidth / 2f;
        float iy = top;

        stroke.setStrokeWidth(strokeWidth);
        float radius = iconWidth * 0.09f;
        canvas.drawRoundRect(ix, iy, ix + iconWidth, iy + iconHeight, radius, radius, stroke);

        float eyeRadius = iconWidth * 0.026f;
        float eyeY = iy + iconHeight * 0.40f;
        canvas.drawCircle(cx - iconWidth * 0.17f, eyeY, eyeRadius, fill);
        canvas.drawCircle(cx + iconWidth * 0.17f, eyeY, eyeRadius, fill);

        frown.reset();
        frown.moveTo(cx - iconWidth * 0.15f, iy + iconHeight * 0.72f);
        frown.quadTo(cx, iy + iconHeight * 0.46f, cx + iconWidth * 0.15f, iy + iconHeight * 0.72f);
        canvas.drawPath(frown, stroke);

        float bottom = iy + iconHeight;
        canvas.drawLine(cx, bottom, cx, bottom + standHeight * 0.62f, stroke);
        canvas.drawLine(
                cx - iconWidth * 0.20f,
                bottom + standHeight,
                cx + iconWidth * 0.20f,
                bottom + standHeight,
                stroke);

        float textTop = top + iconHeight + standHeight + gapIcon;
        float headingBaseline = textTop + headingHeight / 2f
                - (headingMetrics.ascent + headingMetrics.descent) / 2f;
        canvas.drawText(HEADING, cx, headingBaseline, heading);

        float subBaseline = textTop + headingHeight + gapText + subHeight / 2f
                - (subMetrics.ascent + subMetrics.descent) / 2f;
        canvas.drawText(SUBTITLE, cx, subBaseline, sub);
        canvas.restore();
    }
}
