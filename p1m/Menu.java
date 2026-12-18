package org.uoad.p1m;

import android.app.Activity;
import android.content.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import java.io.*;
import java.util.*;

public final class Menu extends Activity {
    private Panel panel;
    private int page, charge = -1;
    private boolean clock = true, animations = true;
    private final BroadcastReceiver status = new BroadcastReceiver() {
        @Override public void onReceive(Context ctx, Intent i) {
            if (Intent.ACTION_BATTERY_CHANGED.equals(i.getAction())) {
                int scale = i.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                int level = i.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                charge = level >= 0 && scale > 0 ? 100 * level / scale : -1;
            }
            panel.invalidate();
        }
    };

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        panel = new Panel();
        setContentView(panel);
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) panel.setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY |
            View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_FULLSCREEN);
    }

    @Override protected void onStart() {
        super.onStart();
        IntentFilter filter = new IntentFilter(Intent.ACTION_BATTERY_CHANGED);
        filter.addAction(Intent.ACTION_TIME_TICK);
        filter.addAction(Intent.ACTION_TIME_CHANGED);
        registerReceiver(status, filter);
    }

    @Override protected void onStop() {
        unregisterReceiver(status);
        super.onStop();
    }

    private void show(int target) {
        page = target;
        panel.invalidate();
        if (animations) {
            panel.setAlpha(.45f);
            panel.animate().alpha(1).setDuration(160).start();
        }
    }

    @Override public void onBackPressed() {
        if (page == 0) finish(); else show(0);
    }

    private void tap(float x, float y) {
        if (x < 28 || x > 452) return;
        if (page == 0) {
            for (int i = 0; i < 4; i++) {
                float local = y - 350 - 94*i;
                if (local >= 0 && local < 80) {
                    if (i == 0) finish(); else show(i);
                    return;
                }
            }
        } else if (y >= 632 && y < 712) {
            show(0);
        } else if (page == 1) {
            if (y >= 306 && y < 386) animations = !animations;
            if (y >= 400 && y < 480) clock = !clock;
            panel.invalidate();
        } else if (page == 3 && y >= 538 && y < 618) {
            clock = animations = true;
            show(0);
        }
    }

    private final class Panel extends View {
        final Bitmap[] frames = new Bitmap[4];
        final Paint brush = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        final RectF canvasArea = new RectF(0, 0, 480, 856);
        final String[][] info = {
            {"Модель", Build.MODEL}, {"Плата", Build.BOARD},
            {"Android", Build.VERSION.RELEASE}, {"ABI Android", Build.SUPPORTED_ABIS[0]},
            {"Загрузчик", Build.BOOTLOADER}
        };
        final java.text.SimpleDateFormat time = new java.text.SimpleDateFormat("HH:mm", Locale.ROOT);

        Panel() {
            super(Menu.this);
            for (int i=0; i<frames.length; i++) {
                try (InputStream stream = getAssets().open(i+".png")) {
                    frames[i] = BitmapFactory.decodeStream(stream);
                } catch (IOException e) {
                    throw new IllegalStateException(e);
                }
            }
        }

        @Override public boolean onTouchEvent(MotionEvent event) {
            if (event.getActionMasked() == MotionEvent.ACTION_UP)
                tap(event.getX()*480/getWidth(), event.getY()*856/getHeight());
            return true;
        }

        void toggle(Canvas c, float y, boolean on) {
            brush.setColor(on ? 0xff4de8d6 : 0xff48637f);
            c.drawRoundRect(377,y-13,425,y+13,13,13,brush);
            brush.setColor(on ? 0xff092239 : Color.WHITE);
            c.drawCircle(on ? 412:390,y,10,brush);
        }

        @Override protected void onDraw(Canvas c) {
            c.scale(getWidth()/480f, getHeight()/856f);
            c.drawBitmap(frames[page], null, canvasArea, brush);
            brush.setTextSize(17);
            brush.setColor(Color.WHITE);
            brush.setTextAlign(Paint.Align.LEFT);
            if (clock) c.drawText(time.format(new Date()),32,35,brush);
            brush.setTextAlign(Paint.Align.RIGHT);
            c.drawText(charge < 0 ? "—" : charge+"%",409,35,brush);
            brush.setColor(0xff48637f);
            c.drawRoundRect(417,22,445,36,4,4,brush);
            brush.setColor(0xff4de8d6);
            if (charge > 0) c.drawRoundRect(419,24,419+24*charge/100f,34,2,2,brush);
            if (page == 1) {
                toggle(c,346,animations);
                toggle(c,440,clock);
            } else if (page == 2) {
                int y = 298;
                for (String[] row : info) {
                    brush.setTextAlign(Paint.Align.LEFT);
                    brush.setColor(0xff9eb5cf);
                    c.drawText(row[0],38,y,brush);
                    brush.setTextAlign(Paint.Align.RIGHT);
                    brush.setColor(Color.WHITE);
                    int n = brush.breakText(row[1],true,275,null);
                    c.drawText(row[1],0,n,442,y,brush);
                    y += 61;
                }
            }
        }
    }
}
