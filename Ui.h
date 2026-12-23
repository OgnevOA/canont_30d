/*
 * Ui.h - drawing kit and input for the Canon't EOS interface
 *
 * Everything is drawn into one full-screen canvas in PSRAM and pushed to the
 * panel afterwards, so a screen never shows half-drawn. Screens that change
 * only one region push just that rectangle: the live view pushes the 240x240
 * viewfinder every frame and the sidebar only when it changes.
 */

#ifndef UI_H
#define UI_H

#include <M5Unified.h>
#include <initializer_list>

#define SCREEN_W 320
#define SCREEN_H 240

// Viewfinder: the 30x30 image at 8x fills the screen height.
#define VIEW_SCALE 8
#define VIEW_SIZE  (30 * VIEW_SCALE)

// ============== Theme ==============

namespace col {
    constexpr uint16_t rgb(uint8_t r, uint8_t g, uint8_t b) {
        return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3);
    }
    constexpr uint16_t black   = rgb(0, 0, 0);
    constexpr uint16_t panel   = rgb(14, 14, 18);
    constexpr uint16_t divider = rgb(36, 36, 44);
    constexpr uint16_t tile    = rgb(30, 30, 36);
    constexpr uint16_t tileHi  = rgb(44, 44, 52);
    constexpr uint16_t edge    = rgb(62, 62, 72);
    constexpr uint16_t text    = rgb(238, 238, 238);
    constexpr uint16_t dim     = rgb(140, 140, 152);
    constexpr uint16_t faint   = rgb(80, 80, 90);
    constexpr uint16_t red     = rgb(204, 0, 0);       // Canon red
    constexpr uint16_t redHi   = rgb(255, 40, 40);
    constexpr uint16_t orange  = rgb(255, 150, 0);     // selection frame
    constexpr uint16_t green   = rgb(60, 210, 90);
    constexpr uint16_t saveBg  = rgb(20, 70, 36);
    constexpr uint16_t blue    = rgb(40, 100, 220);    // playback
    constexpr uint16_t yellow  = rgb(240, 200, 0);     // setup
    constexpr uint16_t star    = rgb(60, 180, 80);     // My Menu
}

using Font = const lgfx::IFont*;
#define FONT_SMALL (&fonts::DejaVu9)
#define FONT_BODY  (&fonts::FreeSans9pt7b)
#define FONT_LABEL (&fonts::FreeSansBold9pt7b)
#define FONT_VALUE (&fonts::FreeSansBold12pt7b)
#define FONT_BIG   (&fonts::FreeSansBold18pt7b)

extern M5Canvas canvas;

void uiBegin();
void uiPush();
void uiPushRect(int x, int y, int w, int h);

// ============== Text ==============

// Datum as in LovyanGFX: middle_left, middle_center, middle_right, ...
void uiText(Font font, int x, int y, const char* s, uint16_t color,
            textdatum_t datum = textdatum_t::middle_left);
// The first font in the list that fits, else the last.
Font uiFit(std::initializer_list<Font> fonts, const char* s, int width);

// ============== Pieces ==============

struct Rect {
    int16_t x, y, w, h;
    bool contains(int px, int py) const {
        return px >= x && px < x + w && py >= y && py < y + h;
    }
};

// 8-bit gray, column-major, scaled into the canvas.
void uiDrawImage(const uint8_t* image, int x, int y, int scale, bool smooth);
// The same for 8-bit RGB, row by row from the top.
void uiDrawColor(const uint8_t* rgb, int x, int y, int scale, bool smooth);
// Scale a canvas region's brightness to amount/256, for overlays on images.
void uiDarken(int x, int y, int w, int h, uint8_t amount);

// Rounded tile with a small label and a value fitted from the given fonts.
void uiTile(const Rect& r, const char* label, const char* value, uint16_t labelColor,
            std::initializer_list<Font> fonts, bool selected = false, uint16_t valueColor = col::text);

void uiBattery(int x, int y);
void uiWifi(int cx, int cy, uint16_t color);
void uiSdCard(int x, int y, uint16_t color);
void uiCameraIcon(int x, int y, uint16_t color);
void uiPlayIcon(int x, int y, int size, uint16_t color);
void uiWrenchIcon(int x, int y, uint16_t color);
void uiStarIcon(int cx, int cy, int r, uint16_t color);
void uiTrashIcon(int cx, int cy, uint16_t color);
void uiCheckIcon(int cx, int cy, uint16_t color);
void uiGridIcon(int x, int y, uint16_t color);
void uiAfPoint(int cx, int cy, int size, uint16_t color);
void uiHistogram(const uint8_t* image, int x, int y, int w, int h);
// Canon's -2..+2 exposure level indicator, ticks every third of a stop.
void uiExposureScale(int x, int y, int w, float ev);
// Battery and Wi-Fi in the top-right corner of a 80px sidebar.
void uiStatusRow(int y);

// "1/1500"
void uiShutterLabel(char* out, size_t size, uint16_t denominator);

// ============== Input ==============

enum Flick : char { FLICK_NONE = 0, FLICK_LEFT = 'L', FLICK_RIGHT = 'R', FLICK_UP = 'U', FLICK_DOWN = 'D' };

struct Input {
    bool tap;           // tap on the screen, at x/y
    Flick flick;        // swipe, starting at x/y
    int16_t x, y;
    bool shutter;       // A
    bool play;          // B
    bool quick;         // C click
    bool menu;          // C hold
    bool calibrate;     // calibrate the lens, from the console only
    const uint8_t* picture;     // 30x30 RGB sent over the console, or null
};

// Poll once per loop, after M5.update(). Also reads the development console on
// USB serial, which can inject keys, taps and swipes and dump the screen.
Input uiReadInput();

#endif // UI_H
