#include "Ui.h"
#include "Camera.h"

M5Canvas canvas(&M5.Display);

// 8-bit gray -> RGB565 in panel byte order. The canvas stores pixels exactly as
// they go out to the panel, byte-swapped, so writing these straight into its
// buffer needs no conversion per pixel.
static uint16_t grayPalette[256];

static inline uint16_t swap16(uint16_t v) {
    return (v >> 8) | (v << 8);
}

void uiBegin() {
    for (int i = 0; i < 256; i++) {
        grayPalette[i] = swap16(col::rgb(i, i, i));
    }

    canvas.setColorDepth(16);
    canvas.setPsram(true);
    if (!canvas.createSprite(SCREEN_W, SCREEN_H)) {
        Serial.println("UI: no PSRAM for the screen buffer, trying internal RAM");
        canvas.setPsram(false);
        canvas.createSprite(SCREEN_W, SCREEN_H);
    }
    canvas.fillScreen(col::black);
}

void uiPush() {
    canvas.pushSprite(0, 0);
}

// The panel clips the push, so only the rectangle goes over the bus.
void uiPushRect(int x, int y, int w, int h) {
    M5.Display.setClipRect(x, y, w, h);
    canvas.pushSprite(0, 0);
    M5.Display.clearClipRect();
}

// ============== Text ==============

void uiText(Font font, int x, int y, const char* s, uint16_t color, textdatum_t datum) {
    canvas.setFont(font);
    canvas.setTextColor(color);
    canvas.setTextDatum(datum);
    canvas.drawString(s, x, y);
}

Font uiFit(std::initializer_list<Font> fonts, const char* s, int width) {
    Font last = nullptr;
    for (Font f : fonts) {
        last = f;
        if (canvas.textWidth(s, f) <= width) return f;
    }
    return last;
}

void uiShutterLabel(char* out, size_t size, uint16_t denominator) {
    snprintf(out, size, "1/%u", denominator);
}

// ============== Images ==============

void uiDrawImage(const uint8_t* image, int x, int y, int scale, bool smooth) {
    uint16_t* buf = (uint16_t*)canvas.getBuffer();
    const int n = 30;

    if (smooth) {
        // Bilinear in fixed point: scale is the denominator, so the weights are
        // exact small integers.
        for (int py = 0; py < n * scale; py++) {
            int y0 = py / scale;
            int wy = py % scale;
            int y1 = (y0 < n - 1) ? y0 + 1 : y0;
            uint16_t* dst = buf + (y + py) * SCREEN_W + x;
            for (int px = 0; px < n * scale; px++) {
                int x0 = px / scale;
                int wx = px % scale;
                int x1 = (x0 < n - 1) ? x0 + 1 : x0;
                int top = image[x0 * n + y0] * (scale - wx) + image[x1 * n + y0] * wx;
                int bottom = image[x0 * n + y1] * (scale - wx) + image[x1 * n + y1] * wx;
                dst[px] = grayPalette[(top * (scale - wy) + bottom * wy) / (scale * scale)];
            }
        }
        return;
    }

    // Nearest neighbour: expand one source row, then copy it down the block.
    for (int sy = 0; sy < n; sy++) {
        uint16_t* dst = buf + (y + sy * scale) * SCREEN_W + x;
        for (int sx = 0; sx < n; sx++) {
            uint16_t c = grayPalette[image[sx * n + sy]];
            uint16_t* run = dst + sx * scale;
            for (int i = 0; i < scale; i++) run[i] = c;
        }
        for (int r = 1; r < scale; r++) {
            memcpy(dst + r * SCREEN_W, dst, n * scale * sizeof(uint16_t));
        }
    }
}

void uiDrawColor(const uint8_t* rgb, int x, int y, int scale, bool smooth) {
    uint16_t* buf = (uint16_t*)canvas.getBuffer();
    const int n = 30;
    for (int py = 0; py < n * scale; py++) {
        int y0 = py / scale;
        int wy = smooth ? py % scale : 0;
        int y1 = min(y0 + 1, n - 1);
        uint16_t* dst = buf + (y + py) * SCREEN_W + x;
        for (int px = 0; px < n * scale; px++) {
            int x0 = px / scale;
            int wx = smooth ? px % scale : 0;
            int x1 = min(x0 + 1, n - 1);
            uint8_t c[3];
            for (int k = 0; k < 3; k++) {
                int top = rgb[(y0 * n + x0) * 3 + k] * (scale - wx) + rgb[(y0 * n + x1) * 3 + k] * wx;
                int bottom = rgb[(y1 * n + x0) * 3 + k] * (scale - wx) + rgb[(y1 * n + x1) * 3 + k] * wx;
                c[k] = (top * (scale - wy) + bottom * wy) / (scale * scale);
            }
            dst[px] = swap16(col::rgb(c[0], c[1], c[2]));
        }
    }
}

void uiDarken(int x, int y, int w, int h, uint8_t amount) {
    uint16_t* buf = (uint16_t*)canvas.getBuffer();
    for (int yy = max(0, y); yy < min(SCREEN_H, y + h); yy++) {
        for (int xx = max(0, x); xx < min(SCREEN_W, x + w); xx++) {
            uint16_t v = swap16(buf[yy * SCREEN_W + xx]);
            uint16_t r = (((v >> 11) & 0x1F) * amount) >> 8;
            uint16_t g = (((v >> 5) & 0x3F) * amount) >> 8;
            uint16_t b = ((v & 0x1F) * amount) >> 8;
            buf[yy * SCREEN_W + xx] = swap16((r << 11) | (g << 5) | b);
        }
    }
}

// ============== Pieces ==============

void uiTile(const Rect& r, const char* label, const char* value, uint16_t labelColor,
            std::initializer_list<Font> fonts, bool selected, uint16_t valueColor) {
    canvas.fillRoundRect(r.x, r.y, r.w, r.h, 5, col::tile);
    if (selected) {
        canvas.drawRoundRect(r.x, r.y, r.w, r.h, 5, col::orange);
        canvas.drawRoundRect(r.x + 1, r.y + 1, r.w - 2, r.h - 2, 4, col::orange);
    }
    uiText(FONT_SMALL, r.x + 6, r.y + 9, label, labelColor);
    Font f = uiFit(fonts, value, r.w - 6);
    uiText(f, r.x + r.w / 2, r.y + 14 + (r.h - 14) / 2, value, valueColor, textdatum_t::middle_center);
}

void uiBattery(int x, int y) {
    int level = constrain(M5.Power.getBatteryLevel(), 0, 100);
    bool charging = M5.Power.isCharging() == m5::Power_Class::is_charging;
    canvas.drawRect(x, y, 20, 10, col::text);
    canvas.fillRect(x + 20, y + 3, 2, 4, col::text);
    uint16_t c = charging ? col::yellow : (level > 25 ? col::green : col::redHi);
    int bars = (level * 4 + 50) / 100;
    for (int i = 0; i < bars; i++) {
        canvas.fillRect(x + 2 + i * 4, y + 2, 3, 6, c);
    }
}

// LovyanGFX measures arc angles from 3 o'clock and sweeps clockwise, so 225 to
// 315 degrees is the upward fan.
void uiWifi(int cx, int cy, uint16_t color) {
    for (int r : {3, 7, 11}) {
        canvas.fillArc(cx, cy, r, r - 2, 225, 315, color);
    }
    canvas.fillRect(cx - 1, cy - 1, 3, 3, color);
}

void uiSdCard(int x, int y, uint16_t color) {
    canvas.fillRect(x, y + 3, 10, 10, color);
    canvas.fillRect(x + 3, y, 7, 3, color);
    canvas.fillTriangle(x, y + 3, x + 3, y, x + 3, y + 3, color);
    for (int i = 0; i < 3; i++) {
        canvas.fillRect(x + 4 + i * 2, y + 1, 1, 3, col::panel);
    }
}

void uiCameraIcon(int x, int y, uint16_t color) {
    canvas.fillRect(x, y + 3, 14, 9, color);
    canvas.fillRect(x + 4, y + 1, 6, 2, color);
    canvas.fillCircle(x + 7, y + 7, 3, col::black);
    canvas.fillCircle(x + 7, y + 7, 1, color);
}

void uiPlayIcon(int x, int y, int size, uint16_t color) {
    canvas.fillTriangle(x, y, x + size * 85 / 100, y + size / 2, x, y + size, color);
}

void uiWrenchIcon(int x, int y, uint16_t color) {
    // Ring with the jaw open away from the handle, at the upper right.
    canvas.drawWideLine(x + 2, y + 12, x + 9, y + 5, 1.5f, color);
    canvas.fillArc(x + 11, y + 3, 5, 3, 0, 285, color);
    canvas.fillArc(x + 11, y + 3, 5, 3, 345, 360, color);
}

void uiStarIcon(int cx, int cy, int r, uint16_t color) {
    int px[10], py[10];
    for (int i = 0; i < 10; i++) {
        float a = -PI / 2 + i * PI / 5;
        float rr = (i % 2 == 0) ? r : r * 0.45f;
        px[i] = cx + lroundf(rr * cosf(a));
        py[i] = cy + lroundf(rr * sinf(a));
    }
    for (int i = 0; i < 10; i++) {
        int j = (i + 1) % 10;
        canvas.fillTriangle(cx, cy, px[i], py[i], px[j], py[j], color);
    }
}

void uiTrashIcon(int cx, int cy, uint16_t color) {
    canvas.fillRect(cx - 7, cy - 8, 14, 2, color);
    canvas.fillRect(cx - 3, cy - 10, 6, 2, color);
    canvas.fillTriangle(cx - 6, cy - 5, cx + 6, cy - 5, cx - 5, cy + 9, color);
    canvas.fillTriangle(cx + 6, cy - 5, cx + 5, cy + 9, cx - 5, cy + 9, color);
    for (int dx : {-3, 0, 3}) {
        canvas.fillRect(cx + dx, cy - 3, 1, 10, col::black);
    }
}

void uiCheckIcon(int cx, int cy, uint16_t color) {
    canvas.drawWideLine(cx - 9, cy, cx - 3, cy + 6, 2.0f, color);
    canvas.drawWideLine(cx - 3, cy + 6, cx + 9, cy - 7, 2.0f, color);
}

void uiGridIcon(int x, int y, uint16_t color) {
    for (int gy = 0; gy < 2; gy++) {
        for (int gx = 0; gx < 2; gx++) {
            canvas.fillRect(x + gx * 8, y + gy * 8, 6, 6, color);
        }
    }
}

void uiAfPoint(int cx, int cy, int size, uint16_t color) {
    int h = size / 2;
    int k = size / 4;
    for (int sx : {-1, 1}) {
        for (int sy : {-1, 1}) {
            int x0 = cx + sx * h;
            int y0 = cy + sy * h;
            canvas.fillRect(min(x0, x0 - sx * k), y0 - (sy > 0 ? 1 : 0), k + 1, 2, color);
            canvas.fillRect(x0 - (sx > 0 ? 1 : 0), min(y0, y0 - sy * k), 2, k + 1, color);
        }
    }
}

void uiHistogram(const uint8_t* image, int x, int y, int w, int h) {
    canvas.fillRect(x, y, w, h, col::black);
    canvas.drawRect(x - 1, y - 1, w + 2, h + 2, col::edge);
    uint16_t bins[128] = {0};
    w = min(w, 128);
    for (int i = 0; i < 900; i++) {
        bins[image[i] * (w - 1) / 255]++;
    }
    uint16_t peak = 1;
    for (int i = 0; i < w; i++) peak = max(peak, bins[i]);
    for (int i = 0; i < w; i++) {
        int bh = (bins[i] * (h - 2) + peak / 2) / peak;
        if (bh) canvas.fillRect(x + i, y + h - bh, 1, bh, col::rgb(220, 220, 220));
    }
}

void uiExposureScale(int x, int y, int w, float ev) {
    int cx = x + w / 2;
    float step = (w - 16) / 12.0f;
    for (int i = -6; i <= 6; i++) {
        int tx = cx + lroundf(i * step);
        if (i % 3 == 0) canvas.fillRect(tx, y + 9, 1, 4, col::text);
        else            canvas.fillRect(tx, y + 11, 1, 2, col::dim);
    }
    const char* labels[] = {"-2", "1", "0", "1", "+2"};
    for (int i = 0; i < 5; i++) {
        uiText(FONT_SMALL, cx + lroundf((i - 2) * 3 * step), y + 3, labels[i], col::text,
               textdatum_t::middle_center);
    }
    ev = constrain(ev, -2.0f, 2.0f);
    int mx = cx + lroundf(ev * 3 * step);
    canvas.fillTriangle(mx - 3, y + 19, mx + 3, y + 19, mx, y + 14, col::orange);
}

void uiStatusRow(int y) {
    uiBattery(246, y);
    // No % sign: at 100 it would run into the Wi-Fi icon.
    char pct[8];
    snprintf(pct, sizeof(pct), "%d", constrain(M5.Power.getBatteryLevel(), 0, 100));
    uiText(FONT_SMALL, 270, y + 5, pct, col::text);
    uiWifi(306, y + 11, col::dim);
}

// ============== Input ==============

// The canvas as run-length pairs of little-endian uint16: count, then the
// pixel exactly as stored (RGB565, byte-swapped). Mostly flat screens and 8x8
// viewfinder blocks compress well enough to fit through 115200 baud quickly.
static void dumpScreen() {
    const uint16_t* buf = (const uint16_t*)canvas.getBuffer();
    const size_t total = SCREEN_W * SCREEN_H;
    Serial.printf("\nSHOT %d %d\n", SCREEN_W, SCREEN_H);
    for (size_t i = 0; i < total;) {
        uint16_t v = buf[i];
        uint16_t run = 1;
        while (i + run < total && buf[i + run] == v && run < 0xFFFF) run++;
        uint8_t pair[4] = {(uint8_t)(run & 0xFF), (uint8_t)(run >> 8), (uint8_t)(v & 0xFF), (uint8_t)(v >> 8)};
        Serial.write(pair, sizeof(pair));
        i += run;
    }
    Serial.print("\nEND\n");
}

// Development console over USB serial, one command per line, so the interface
// can be driven and checked from a computer:
//   A / B / C / M     shutter, play, Q, menu (C held)
//   T x y             tap
//   F L|R|U|D         swipe
//   K                 calibrate the lens, in live view with white paper over it
//   L                 the lens calibration (see cameraSendLens)
//   P                 save a picture to the card: 30x30 RGB bytes follow, once
//                     the camera has answered READY
//   R speed frames    raw sensor frames at that shutter (see cameraSendRaw)
//   S                 screenshot (see dumpScreen)
static void serialConsole(Input& in) {
    static char line[24];
    static int len = 0;
    while (Serial.available()) {
        char c = Serial.read();
        if (c != '\n' && c != '\r') {
            if (len < (int)sizeof(line) - 1) line[len++] = c;
            continue;
        }
        line[len] = '\0';
        len = 0;
        switch (line[0]) {
            case 'A': in.shutter = true; break;
            case 'B': in.play = true; break;
            case 'C': in.quick = true; break;
            case 'M': in.menu = true; break;
            case 'T': in.tap = sscanf(line + 1, "%hd %hd", &in.x, &in.y) == 2; break;
            case 'F': in.flick = (Flick)line[2]; in.x = SCREEN_W / 2; in.y = 200; break;
            case 'K': in.calibrate = true; break;
            case 'L': cameraSendLens(); break;
            case 'P': {
                static uint8_t picture[30 * 30 * 3];
                Serial.println("READY");
                if (Serial.readBytes(picture, sizeof(picture)) == sizeof(picture)) in.picture = picture;
                break;
            }
            case 'R': {
                int speed = 0, frames = 1;
                sscanf(line + 1, "%d %d", &speed, &frames);
                cameraSendRaw(speed, frames);
                break;
            }
            case 'S': dumpScreen(); break;
        }
    }
}

Input uiReadInput() {
    Input in = {};
    in.shutter = M5.BtnA.wasPressed();
    in.play = M5.BtnB.wasClicked();
    // wasHold() fires once when the hold threshold is crossed and suppresses
    // the click, so a long press opens the menu without also toggling Q.
    in.menu = M5.BtnC.wasHold();
    in.quick = M5.BtnC.wasClicked();

    if (M5.Touch.isEnabled()) {
        auto t = M5.Touch.getDetail();
        // The Core2's A/B/C keys are touch zones below the LCD; touches there
        // arrive as buttons, not as screen taps.
        if (t.base_y < SCREEN_H) {
            if (t.wasClicked()) {
                in.tap = true;
                in.x = t.x;
                in.y = t.y;
            } else if (t.wasFlicked()) {
                int dx = t.distanceX();
                int dy = t.distanceY();
                in.flick = abs(dx) > abs(dy) ? (dx < 0 ? FLICK_LEFT : FLICK_RIGHT)
                                             : (dy < 0 ? FLICK_UP : FLICK_DOWN);
                in.x = t.base_x;
                in.y = t.base_y;
            }
        }
    }
    serialConsole(in);
    return in;
}
