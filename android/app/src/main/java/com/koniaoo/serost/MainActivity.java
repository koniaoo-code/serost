package com.koniaoo.serost;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.WallpaperManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.media.MediaPlayer;
import android.os.Build;
import android.os.Bundle;
import android.view.Choreographer;
import android.view.MotionEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.widget.FrameLayout;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

public class MainActivity extends Activity implements Choreographer.FrameCallback {
    private static final int DEFAULT_WINDOWS = 20;
    private static final int MAX_ACTIVE_WINDOWS = 48;
    private static final long CRASH_DELAY_MS = 1300L;
    private static final float GRAVITY_BASE = 237.5f;

    private static final String[] TITLES = {
            "серость",
            "серость.jpg",
            "серость.png",
            "серость — Loupe",
            "серость (копия)",
            "серость_2",
            "серость_финальная.png",
            "СЕРОСТЬ.pdf",
            "серость.exe",
            "серость_важная.png",
            "серость_не_закрывай.jpg",
            "серость_ультра.png",
            "ещё_одна_серость",
            "серость.png (2)",
            "серость_десант.png",
            "серость_навсегда.jpg",
            "пушистая_серость.png",
            "серость_и_точка.png",
            "серость_финал_2.jpg",
            "серость.txt",
    };

    private final List<PrankWindow> windows = new ArrayList<>();
    private final Random spawnRng = new Random();

    private FrameLayout root;
    private FrameLayout windowLayer;
    private CursorView cursor;
    private CrashView crash;
    private Bitmap source;
    private Bitmap icon;
    private MediaPlayer player;

    private float density;
    private float screenW;
    private float screenH;
    private float unit;
    private float gravity;
    private int titleIndex;
    private long lastFrameNanos;
    private boolean running;
    private boolean launched;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Window window = getWindow();
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            WindowManager.LayoutParams attrs = window.getAttributes();
            attrs.layoutInDisplayCutoutMode =
                    WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            window.setAttributes(attrs);
        }

        density = getResources().getDisplayMetrics().density;
        source = BitmapFactory.decodeResource(getResources(), R.drawable.kot);
        if (source == null) {
            finish();
            return;
        }
        int iconPx = Math.max(1, Math.round(PrankWindow.APP_ICON_SIZE_DP * density));
        icon = Bitmap.createScaledBitmap(source, iconPx, iconPx, true);

        root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        setContentView(root);
        applyImmersive();

        crash = new CrashView(this);
        root.addView(crash, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT));

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT,
                    () -> {
                    });
        }

        root.postDelayed(this::launchShow, CRASH_DELAY_MS);
    }

    private void launchShow() {
        if (launched || isFinishing() || isDestroyed()) {
            return;
        }
        if (root.getWidth() == 0 || root.getHeight() == 0) {
            root.postDelayed(this::launchShow, 50L);
            return;
        }
        launched = true;
        if (crash != null) {
            root.removeView(crash);
            crash = null;
        }

        screenW = root.getWidth() / density;
        screenH = root.getHeight() / density;
        unit = Math.max(0.6f, screenH / 800f);
        gravity = GRAVITY_BASE * unit;

        BackdropView backdrop = new BackdropView(this, source);
        root.addView(backdrop, 0, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT));

        windowLayer = new FrameLayout(this);
        root.addView(windowLayer, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT));

        startAudio();
        applyWallpaper();

        cursor = new CursorView(this, source, screenW, screenH);
        int cursorPx = Math.max(1, Math.round(CursorView.SIZE_DP * density));
        root.addView(cursor, new FrameLayout.LayoutParams(cursorPx, cursorPx));

        createInitialWindows();
        running = true;
        lastFrameNanos = 0L;
        Choreographer.getInstance().postFrameCallback(this);
    }

    private void createInitialWindows() {
        int count = DEFAULT_WINDOWS;
        int cols = Math.max(1, (int) Math.ceil(Math.sqrt(count * screenW / screenH)));
        int rows = Math.max(1, (int) Math.ceil(count / (float) cols));
        List<int[]> cells = new ArrayList<>();
        for (int row = 0; row < rows; row++) {
            for (int col = 0; col < cols; col++) {
                cells.add(new int[]{col, row});
            }
        }
        Collections.shuffle(cells, spawnRng);

        for (int i = 0; i < count; i++) {
            float winW = pickWidth(spawnRng);
            float winH = PrankWindow.heightFor(winW, source);
            int[] cell = cells.get(i);
            float fracX = cols > 1 ? cell[0] / (float) (cols - 1) : 0.5f;
            float fracY = rows > 1 ? cell[1] / (float) (rows - 1) : 0.5f;
            float maxX = Math.max(0f, screenW - winW);
            float maxY = Math.max(0f, screenH - winH);
            float jitter = 18f;
            float x = clamp((spawnRng.nextFloat() * 2f - 1f) * jitter + fracX * maxX, 0f, maxX);
            float y = clamp((spawnRng.nextFloat() * 2f - 1f) * jitter + fracY * maxY, 0f, maxY);
            createWindow(x, y, winW, spawnRng);
        }
    }

    private float pickWidth(Random rng) {
        float maxW = Math.max(72f, Math.min(screenW * 0.34f, screenH - PrankWindow.TITLE_HEIGHT_DP));
        float minW = Math.min(maxW, Math.max(72f, screenW * 0.22f));
        return minW + rng.nextFloat() * (maxW - minW);
    }

    private PrankWindow createWindow(float px, float py, float winW, Random rng) {
        float maxW = Math.max(72f, Math.min(screenW * 0.34f, screenH - PrankWindow.TITLE_HEIGHT_DP));
        winW = clamp(winW, Math.min(72f, maxW), maxW);
        float winH = PrankWindow.heightFor(winW, source);
        float x = clamp(px, 0f, Math.max(0f, screenW - winW));
        float y = clamp(py, 0f, Math.max(0f, screenH - winH));

        float hop = (260f + rng.nextFloat() * 220f) * unit;
        float vy = (float) (-Math.sqrt(2f * gravity * hop) * (1.0f + rng.nextFloat() * 0.15f));
        float vx = (145f + rng.nextFloat() * 185f) * unit * (rng.nextBoolean() ? 1f : -1f);
        float minHop = (90f + rng.nextFloat() * 130f) * unit;
        float minBounce = (float) Math.sqrt(2f * gravity * minHop);

        PrankWindow window = new PrankWindow(
                this,
                source,
                icon,
                pickTitle(titleIndex++),
                winW,
                density,
                gravity,
                minBounce,
                unit,
                x,
                y,
                vx,
                vy,
                new Random(rng.nextLong()),
                this::onWindowClosed);
        windowLayer.addView(window);
        windows.add(window);
        return window;
    }

    private void onWindowClosed(PrankWindow window) {
        windows.remove(window);
        if (windowLayer != null) {
            windowLayer.removeView(window);
        }
        if (!running) {
            return;
        }
        float cx = window.x + window.winWidthDp / 2f;
        float cy = window.y + window.winHeightDp / 2f;
        spawnReplacements(cx, cy, 2);
    }

    private void spawnReplacements(float cx, float cy, int count) {
        if (!launched || source == null) {
            return;
        }
        int room = MAX_ACTIVE_WINDOWS - windows.size();
        int spawnCount = Math.min(count, Math.max(0, room));
        for (int i = 0; i < spawnCount; i++) {
            float winW = pickWidth(spawnRng);
            float winH = PrankWindow.heightFor(winW, source);
            float x = cx + (spawnRng.nextFloat() * 2f - 1f) * 67f - winW / 2f;
            float y = cy + (spawnRng.nextFloat() * 2f - 1f) * 60f - winH / 2f;
            createWindow(x, y, winW, spawnRng);
        }
    }

    private static String pickTitle(int index) {
        String title = TITLES[index % TITLES.length];
        if (index >= TITLES.length) {
            title = title + " (" + (index / TITLES.length + 1) + ")";
        }
        return title;
    }

    @Override
    public void doFrame(long frameTimeNanos) {
        if (!running) {
            return;
        }
        float dt = lastFrameNanos == 0L
                ? 0.016f
                : (frameTimeNanos - lastFrameNanos) / 1_000_000_000f;
        lastFrameNanos = frameTimeNanos;
        if (dt <= 0f) {
            dt = 0.016f;
        }
        if (dt > 0.05f) {
            dt = 0.05f;
        }
        for (int i = 0; i < windows.size(); i++) {
            windows.get(i).step(dt, screenW, screenH);
        }
        if (cursor != null) {
            cursor.step(dt);
        }
        Choreographer.getInstance().postFrameCallback(this);
    }

    @Override
    public boolean dispatchTouchEvent(MotionEvent event) {
        int action = event.getActionMasked();
        if (cursor != null
                && (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_MOVE)) {
            cursor.trackTouch(event.getX(), event.getY());
        }
        return super.dispatchTouchEvent(event);
    }

    private void applyWallpaper() {
        final Bitmap bitmap = source;
        if (bitmap == null) {
            return;
        }
        Thread thread = new Thread(() -> {
            try {
                WallpaperManager manager = WallpaperManager.getInstance(getApplicationContext());
                manager.setBitmap(bitmap, null, true, WallpaperManager.FLAG_SYSTEM);
            } catch (Exception ignored) {
                // Wallpaper change is best-effort and may be restricted by the device.
            }
        }, "serost-wallpaper");
        thread.start();
    }

    private void startAudio() {
        try {
            player = MediaPlayer.create(this, R.raw.muz);
            if (player != null) {
                player.setLooping(true);
                player.setVolume(1f, 1f);
                player.start();
            }
        } catch (Exception ignored) {
            player = null;
        }
    }

    @Override
    @SuppressLint("GestureBackNavigation")
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        // The prank does not exit on Back; close it from Recents.
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            applyImmersive();
        }
    }

    @SuppressWarnings("deprecation")
    private void applyImmersive() {
        Window window = getWindow();
        window.getDecorView();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            window.setDecorFitsSystemWindows(false);
            WindowInsetsController controller = window.getInsetsController();
            if (controller != null) {
                controller.hide(WindowInsets.Type.systemBars());
                controller.setSystemBarsBehavior(
                        WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            window.getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                            | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                            | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_FULLSCREEN);
        }
    }

    @Override
    protected void onDestroy() {
        running = false;
        Choreographer.getInstance().removeFrameCallback(this);
        if (player != null) {
            try {
                player.stop();
            } catch (Exception ignored) {
                // Player may already be stopped.
            }
            try {
                player.release();
            } catch (Exception ignored) {
                // Nothing left to release.
            }
            player = null;
        }
        super.onDestroy();
    }

    private static float clamp(float value, float min, float max) {
        return Math.max(min, Math.min(max, value));
    }
}
