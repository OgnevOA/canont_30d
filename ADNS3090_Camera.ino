/*
 * Canon't EOS 30x30D
 *
 * A 0.0009 megapixel camera: the 30x30, 6-bit image sensor of an ADNS-3080
 * optical mouse chip, on an M5Stack Core2.
 *
 * Controls (see Screens.h for the detail):
 *   A  shutter            B  playback            C  Quick Control, hold for MENU
 *   Tap the picture to take it, a sidebar tile to change it, the Wi-Fi icon to
 *   share the card: the camera raises an access point, shows a QR code to join
 *   it, and serves the captures from a captive portal at http://192.168.4.1
 *
 * Code map:
 *   Camera     sensor, shutter speeds, stacking, auto levels, light meter
 *   Storage    IMG_0001.BMP files on the SD card
 *   Settings   preferences in NVS
 *   Ui         screen buffer, theme, icons, touch and keys
 *   Screens*   live view, Quick Control, review, playback, index, menu, Wi-Fi
 *
 * WIRING DIAGRAM (M5Stack Core2 + A3080 Module):
 * ================================================
 *
 * M5Stack Core2 (M-Bus Header)          A3080 Module
 * ─────────────────────────────         ────────────
 *
 * Power:
 *   3V3  ────────────────────────────►  VDD (Power supply)
 *   GND  ────────────────────────────►  GND (Ground)
 *
 * SPI Communication:
 *   GPIO23 (MOSI) ───────────────────►  MOSI
 *   GPIO38 (MISO) ───────────────────►  MISO
 *   GPIO18 (SCK)  ───────────────────►  SCLK
 *   GPIO33 (CS)   ───────────────────►  NCS (Chip Select)
 *
 * Control:
 *   GPIO32 ──────────────────────────►  RST
 *     Needed for exposure control: frame capture freezes the sensor's frame
 *     clock until a reset, and new exposure settings only latch while it runs.
 *
 * Notes:
 *   - A3080 is an optical sensor (LED-based, not laser like ADNS-9800)
 *   - SD card uses GPIO4 (CS) and shares the SPI bus
 *   - 30x30 pixel frame capture at 6-bit depth (0-63 per pixel)
 */

#include <M5Unified.h>
#include <SPI.h>
#include <sys/time.h>

#include "Camera.h"
#include "Screens.h"
#include "Settings.h"
#include "Sound.h"
#include "Storage.h"

// The SD card stamps files with the system clock, which starts at zero on every
// boot. Seed it from the Core2's battery-backed RTC when that holds a real date.
static void syncClockFromRtc() {
    if (!M5.Rtc.isEnabled()) return;
    auto dt = M5.Rtc.getDateTime();
    if (dt.date.year < 2024) return;

    struct tm t = {};
    t.tm_year = dt.date.year - 1900;
    t.tm_mon = dt.date.month - 1;
    t.tm_mday = dt.date.date;
    t.tm_hour = dt.time.hours;
    t.tm_min = dt.time.minutes;
    t.tm_sec = dt.time.seconds;
    struct timeval tv = {mktime(&t), 0};
    settimeofday(&tv, nullptr);
}

void setup() {
    // M5Unified 0.2.x no longer opens Serial unless asked to, and without it
    // every diagnostic goes nowhere.
    auto cfg = M5.config();
    cfg.serial_baudrate = 115200;
    M5.begin(cfg);
    M5.Display.setRotation(1);
    Serial.println("Canon't EOS 30x30D starting");

    uiBegin();
    loadSettings();
    drawSplash("", col::black);

    // Claim the bus with the Core2's M-Bus pins before anything else does. The
    // SD card shares it, and if SD.begin() gets there first it initialises
    // VSPI with the default MISO (GPIO19) instead of GPIO38.
    SPI.begin(18, 38, 23, -1);

    syncClockFromRtc();
    cameraBegin();
    storageBegin();

    if (cameraTestMode()) {
        drawSplash("No sensor found - running a test pattern", col::yellow);
    } else if (!cameraExposureOk()) {
        drawSplash("Shutter not responding - check the RST wire", col::redHi);
    } else if (!storageReady()) {
        drawSplash("No card - pictures won't be saved", col::yellow);
    } else {
        drawSplash("Image sensor: a mouse. Seriously.", col::faint);
    }

    M5.Speaker.setVolume(64);
    playStartupTune();
    delay(600);

    screensBegin();
}

void loop() {
    M5.update();
    screensLoop();
}
