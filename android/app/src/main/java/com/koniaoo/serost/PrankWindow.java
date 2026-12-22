package com.koniaoo.serost;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.text.TextPaint;
import android.text.TextUtils;
import android.view.MotionEvent;
import android.view.View;
import android.widget.FrameLayout;

import java.util.Random;

public class PrankWindow extends View {
    public interface CloseListener {
        void onClosed(PrankWindow window);
    }

    public static final float TITLE_HEIGHT_DP = 28f;

    private static final float CORNER_RADIUS_DP = 10f;
    private static final float BUTTON_DIAMETER_DP = 20f;
    private static final float BUTTON_GAP_DP = 4f;
    private static final float BUTTON_MARGIN_RIGHT_DP = 8f;
    private static final float TITLE_LEFT_DP = 8f;
    public static final float APP_ICON_SIZE_DP = 13f;
    private static final float APP_ICON_GAP_DP = 6f;
    private static final float TITLE_TEXT_SIZE_DP = 11f;
    private static final float CLOSE_HIT_HALF_WIDTH_DP = 14f;
    private static final float SQUASH_TIME_S = 0.16f;

    private static final int WINDOW_BG = 0xFF1B1E24;
    private static final int TITLE_BG = 0xFF2B303B;
    private static final int BORDER = 0x96000000;
    private static final int SEPARATOR = 0xFF14171C;
    private static final int TITLE_TEXT = 0xFFEEF1F6;
    private static final int BUTTON_GLYPH = 0xFFD5DAE3;
    private static final int CLOSE_ACTIVE = 0xFFC42B1C;

    public final float winWidthDp;
    public final float winHeightDp;
    public final float contentHeightDp;

    public float x;
    public float y;

    private final float density;
    private final float gravity;
    private final float minBounce;
    private final float unit;
    private final Random rng;
    private final String title;
    private final CloseListener listener;
    private final Bitmap scaled;
    private final Bitmap icon;

    private float vx;
    private float vy;
    private float jumpIn;
    private float squash;

    private final float titleHeightPx;
    private final float cornerRadiusPx;
    private final float buttonDiameterPx;
    private final float titleLeftPx;
    private final float appIconSizePx;
    private final float appIconGapPx;
    private final float closeCx;
    private final float maxCx;
    private final float minCx;
    private final RectF closeHit;

    private final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint glyphPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint borderPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint bitmapPaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final TextPaint textPaint = new TextPaint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG);
    private final Path clipPath = new Path();
    private final RectF dstRect = new RectF();

    private boolean closeActive;
    private boolean closed;

    public static float heightFor(float widthDp, Bitmap source) {
        return TITLE_HEIGHT_DP + widthDp * source.getHeight() / (float) source.getWidth();
    }

    public PrankWindow(
            Context context,
            Bitmap source,
            Bitmap icon,
            String title,
            float widthDp,
            float density,
            float gravity,
            float minBounce,
            float unit,
            float x,
            float y,
            float vx,
            float vy,
            Random rng,
            CloseListener listener) {
        super(context);
        this.title = title;
        this.density = density;
        this.gravity = gravity;
        this.minBounce = minBounce;
        this.unit = unit;
        this.x = x;
        this.y = y;
        this.vx = vx;
        this.vy = vy;
        this.rng = rng;
        this.listener = listener;
        this.icon = icon;
        this.jumpIn = rand(0.05f, 0.3f);

        winWidthDp = widthDp;
        contentHeightDp = widthDp * source.getHeight() / (float) source.getWidth();
        winHeightDp = TITLE_HEIGHT_DP + contentHeightDp;

        int widthPx = Math.max(1, Math.round(widthDp * density));
        int contentPx = Math.max(1, Math.round(contentHeightDp * density));
        scaled = Bitmap.createScaledBitmap(source, widthPx, contentPx, true);

        titleHeightPx = TITLE_HEIGHT_DP * density;
        cornerRadiusPx = CORNER_RADIUS_DP * density;
        buttonDiameterPx = BUTTON_DIAMETER_DP * density;
        titleLeftPx = TITLE_LEFT_DP * density;
        appIconSizePx = APP_ICON_SIZE_DP * density;
        appIconGapPx = APP_ICON_GAP_DP * density;
        float buttonGapPx = BUTTON_GAP_DP * density;
        float marginRightPx = BUTTON_MARGIN_RIGHT_DP * density;
        closeCx = widthPx - marginRightPx - buttonDiameterPx / 2f;
        maxCx = closeCx - (buttonDiameterPx + buttonGapPx);
        minCx = maxCx - (buttonDiameterPx + buttonGapPx);
        closeHit = new RectF(
                closeCx - CLOSE_HIT_HALF_WIDTH_DP * density,
                0f,
                closeCx + CLOSE_HIT_HALF_WIDTH_DP * density,
                titleHeightPx);

        fillPaint.setStyle(Paint.Style.FILL);
        borderPaint.setStyle(Paint.Style.STROKE);
        borderPaint.setStrokeWidth(density);
        borderPaint.setColor(BORDER);
        glyphPaint.setStyle(Paint.Style.STROKE);
        glyphPaint.setStrokeCap(Paint.Cap.ROUND);
        glyphPaint.setStrokeJoin(Paint.Join.ROUND);

        textPaint.setColor(TITLE_TEXT);
        textPaint.setTextSize(TITLE_TEXT_SIZE_DP * density);
        textPaint.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));

        setLayoutParams(new FrameLayout.LayoutParams(
                widthPx,
                Math.max(1, Math.round(winHeightDp * density))));
        setX(x * density);
        setY(y * density);
    }

    private float rand(float min, float max) {
        return min + rng.nextFloat() * (max - min);
    }

    private void hardJump() {
        x += rand(-40f, 40f) * unit;
        if (rng.nextBoolean()) {
            y += rand(-70f, -10f) * unit;
            vy = -rand(700f, 1250f) * unit;
        } else {
            y += rand(10f, 70f) * unit;
            vy = rand(650f, 1150f) * unit;
        }
        vx = rand(520f, 1150f) * unit * (rng.nextBoolean() ? 1f : -1f);
        squash = 1f;
        jumpIn = rand(0.12f, 0.45f);
        invalidate();
    }

    public void step(float dt, float boundsW, float boundsH) {
        float maxX = Math.max(0f, boundsW - winWidthDp);
        float maxY = Math.max(0f, boundsH - winHeightDp);

        jumpIn -= dt;
        if (jumpIn <= 0f) {
            hardJump();
        }

        x += vx * dt;
        if (x <= 0f) {
            x = 0f;
            vx = Math.abs(vx) * rand(0.95f, 1.35f);
            vy += rand(-180f, 180f) * unit;
        } else if (x >= maxX) {
            x = maxX;
            vx = -Math.abs(vx) * rand(0.95f, 1.35f);
            vy += rand(-180f, 180f) * unit;
        }

        vy += gravity * dt;
        y += vy * dt;

        if (y <= 0f) {
            y = 0f;
            if (vy < 0f) {
                vy = -vy * rand(0.8f, 1.05f);
            }
        } else if (y >= maxY) {
            y = maxY;
            if (vy > 0f) {
                vy = -Math.max(Math.abs(vy) * rand(0.98f, 1.22f), minBounce);
                vx += rand(-420f, 420f) * unit;
                squash = 1f;
                invalidate();
            }
        }

        if (squash > 0f) {
            squash = Math.max(0f, squash - dt / SQUASH_TIME_S);
            invalidate();
        }
        setX(x * density);
        setY(y * density);
    }

    @Override
    protected void onDraw(Canvas canvas) {
        float width = getWidth();
        float height = getHeight();
        if (width <= 0f || height <= 0f) {
            return;
        }

        clipPath.reset();
        clipPath.addRoundRect(0f, 0f, width, height, cornerRadiusPx, cornerRadiusPx, Path.Direction.CW);
        canvas.save();
        canvas.clipPath(clipPath);

        fillPaint.setColor(WINDOW_BG);
        canvas.drawRect(0f, 0f, width, height, fillPaint);
        fillPaint.setColor(TITLE_BG);
        canvas.drawRect(0f, 0f, width, titleHeightPx, fillPaint);

        float contentPx = height - titleHeightPx;
        if (squash > 0f) {
            float targetW = width * (1f + 0.03f * squash);
            float targetH = contentPx * (1f - 0.065f * squash);
            dstRect.set(
                    (width - targetW) / 2f,
                    titleHeightPx + contentPx - targetH,
                    (width + targetW) / 2f,
                    titleHeightPx + contentPx);
        } else {
            dstRect.set(0f, titleHeightPx, width, height);
        }
        canvas.drawBitmap(scaled, null, dstRect, bitmapPaint);

        glyphPaint.setStrokeWidth(1f * density);
        glyphPaint.setColor(SEPARATOR);
        canvas.drawLine(0f, titleHeightPx - 0.5f * density, width, titleHeightPx - 0.5f * density, glyphPaint);

        canvas.drawBitmap(
                icon,
                titleLeftPx,
                (titleHeightPx - appIconSizePx) / 2f,
                bitmapPaint);

        float textLeft = titleLeftPx + appIconSizePx + appIconGapPx;
        float textRight = (minCx - buttonDiameterPx / 2f) - 8f * density;
        float textWidth = Math.max(0f, textRight - textLeft);
        CharSequence elided = TextUtils.ellipsize(title, textPaint, textWidth, TextUtils.TruncateAt.END);
        Paint.FontMetrics metrics = textPaint.getFontMetrics();
        float baseline = titleHeightPx / 2f - (metrics.ascent + metrics.descent) / 2f;
        canvas.drawText(elided.toString(), textLeft, baseline, textPaint);

        drawButtons(canvas);
        canvas.restore();

        canvas.drawRoundRect(
                0.5f * density,
                0.5f * density,
                width - 0.5f * density,
                height - 0.5f * density,
                Math.max(0f, cornerRadiusPx - 0.5f * density),
                Math.max(0f, cornerRadiusPx - 0.5f * density),
                borderPaint);
    }

    private void drawButtons(Canvas canvas) {
        float cy = titleHeightPx / 2f;
        if (closeActive) {
            fillPaint.setColor(CLOSE_ACTIVE);
            canvas.drawCircle(closeCx, cy, buttonDiameterPx / 2f, fillPaint);
        }

        glyphPaint.setStyle(Paint.Style.STROKE);
        glyphPaint.setStrokeWidth(1.3f * density);
        glyphPaint.setStrokeCap(Paint.Cap.ROUND);
        glyphPaint.setStrokeJoin(Paint.Join.ROUND);
        glyphPaint.setColor(closeActive ? Color.WHITE : BUTTON_GLYPH);

        float half = 4.5f * density;
        canvas.drawLine(minCx - half, cy, minCx + half, cy, glyphPaint);

        float square = 4f * density;
        canvas.drawRoundRect(
                maxCx - square,
                cy - square,
                maxCx + square,
                cy + square,
                1f * density,
                1f * density,
                glyphPaint);

        canvas.drawLine(closeCx - half, cy - half, closeCx + half, cy + half, glyphPaint);
        canvas.drawLine(closeCx - half, cy + half, closeCx + half, cy - half, glyphPaint);
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        if (closed) {
            return false;
        }
        float px = event.getX();
        float py = event.getY();
        int action = event.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN) {
            if (closeHit.contains(px, py)) {
                closeActive = true;
                invalidate();
                return true;
            }
            return false;
        }
        if (action == MotionEvent.ACTION_MOVE) {
            boolean inside = closeHit.contains(px, py);
            if (inside != closeActive) {
                closeActive = inside;
                invalidate();
            }
            return true;
        }
        if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
            boolean fire = action == MotionEvent.ACTION_UP && closeActive && closeHit.contains(px, py);
            if (closeActive) {
                closeActive = false;
                invalidate();
            }
            if (fire) {
                performClick();
                closed = true;
                if (listener != null) {
                    listener.onClosed(this);
                }
            }
            return true;
        }
        return true;
    }

    @Override
    public boolean performClick() {
        return super.performClick();
    }
}
