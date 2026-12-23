#include "Screens.h"
#include "Settings.h"
#include "Storage.h"
#include "Sound.h"
#include "FileTransfer.h"

#define FIRMWARE_VERSION "0.0009"

// ============== Menu ==============

class MenuScreen : public Screen {
    enum Tab { SHOOT, PLAY, SETUP, MY_MENU, TABS };
    static const int ROW_TOP = 36, ROW_H = 30, MAX_ROWS = 6;

    int tab = SHOOT;
    int selected = -1;
    bool deleteArmed = false;
    int deletedCount = -1;

    uint16_t tabColor(int t) {
        const uint16_t colors[TABS] = {col::red, col::blue, col::yellow, col::star};
        return colors[t];
    }

    int rowCount() {
        const int counts[TABS] = {6, 3, 6, 2};
        return counts[tab];
    }

    // Label and value of a row; returns false for rows that do nothing.
    bool row(int i, const char** label, char* value, size_t size) {
        *value = '\0';
        switch (tab * 10 + i) {
            case SHOOT * 10 + 0:
                *label = "Shutter speed";
                uiShutterLabel(value, size, shutterDenominator(settings.shutterIndex));
                if (settings.autoExposure) {
                    char speed[12];
                    strncpy(speed, value, sizeof(speed));
                    snprintf(value, size, "Auto (%s)", speed);
                }
                return true;
            case SHOOT * 10 + 1:
                *label = "Frame stacking";
                stackLabel(value, size);
                return true;
            case SHOOT * 10 + 2:
                *label = "Auto levels";
                snprintf(value, size, settings.autoLevels ? "On" : "Off");
                return true;
            case SHOOT * 10 + 3:
                *label = "Image review";
                snprintf(value, size, settings.review ? "On" : "Off");
                return true;
            case SHOOT * 10 + 4:
                *label = "Exposure meter";
                snprintf(value, size, settings.meter ? "On" : "Off");
                return true;
            case SHOOT * 10 + 5:
                *label = "Lens correction";
                if (!cameraLensCalibrated()) {
                    snprintf(value, size, "Not calibrated");
                    return false;
                }
                snprintf(value, size, settings.lensCorrection ? "On" : "Off");
                return true;

            case PLAY * 10 + 0:
                *label = "Images on card";
                snprintf(value, size, "%d", storageCount());
                return false;
            case PLAY * 10 + 1:
                *label = "Shots remaining";
                snprintf(value, size, "[%d]", storageShotsRemaining());
                return false;
            case PLAY * 10 + 2:
                *label = "Delete all images";
                if (deleteArmed)             snprintf(value, size, "Tap again");
                else if (deletedCount >= 0)  snprintf(value, size, "%d deleted", deletedCount);
                else                         snprintf(value, size, ">");
                return true;

            case SETUP * 10 + 0:
                *label = "Image scaling";
                snprintf(value, size, settings.smoothScaling ? "Smooth" : "Sharp");
                return true;
            case SETUP * 10 + 1:
                *label = "Beep";
                snprintf(value, size, settings.beep ? "Enable" : "Disable");
                return true;
            case SETUP * 10 + 2:
                *label = "Wi-Fi transfer";
                snprintf(value, size, ">");
                return true;
            case SETUP * 10 + 3:
                *label = "Battery";
                snprintf(value, size, "%d%%", constrain(M5.Power.getBatteryLevel(), 0, 100));
                return false;
            case SETUP * 10 + 4:
                *label = "Sensor";
                snprintf(value, size, cameraTestMode() ? "Not found" : cameraExposureOk() ? "ADNS-3080" : "Check RST");
                return false;
            case SETUP * 10 + 5:
                *label = "Firmware ver.";
                snprintf(value, size, FIRMWARE_VERSION);
                return false;

            case MY_MENU * 10 + 0:
                *label = "Nothing registered here.";
                return false;
            case MY_MENU * 10 + 1:
                *label = "Much like the pixels.";
                return false;
        }
        *label = "";
        return false;
    }

    void activate(int i) {
        switch (tab * 10 + i) {
            case SHOOT * 10 + 0: openQuick(0); return;
            case SHOOT * 10 + 1: settings.stackIndex = (settings.stackIndex + 1) % STACK_OPTION_COUNT; break;
            case SHOOT * 10 + 2: settings.autoLevels = !settings.autoLevels; break;
            case SHOOT * 10 + 3: settings.review = !settings.review; break;
            case SHOOT * 10 + 4: settings.meter = !settings.meter; break;
            case SHOOT * 10 + 5: settings.lensCorrection = !settings.lensCorrection; break;
            case PLAY * 10 + 2:
                // Two taps, like deleting a single image.
                if (deleteArmed) {
                    deletedCount = storageDeleteAll();
                    deleteArmed = false;
                } else {
                    deleteArmed = true;
                    deletedCount = -1;
                }
                break;
            case SETUP * 10 + 0: settings.smoothScaling = !settings.smoothScaling; break;
            case SETUP * 10 + 1: settings.beep = !settings.beep; break;
            case SETUP * 10 + 2: showScreen(wifiScreen); return;
        }
        draw();
    }

    void drawTabIcon(int t, int cx, uint16_t color) {
        switch (t) {
            case SHOOT:   uiCameraIcon(cx - 7, 7, color); break;
            case PLAY:    uiPlayIcon(cx - 5, 8, 12, color); break;
            case SETUP:   uiWrenchIcon(cx - 8, 8, color); break;
            case MY_MENU: uiStarIcon(cx, 14, 7, color); break;
        }
    }

    void draw() {
        canvas.fillScreen(col::black);
        const int tw = SCREEN_W / TABS;
        for (int t = 0; t < TABS; t++) {
            bool active = t == tab;
            canvas.fillRect(t * tw + 1, 0, tw - 2, 28, active ? tabColor(t) : col::rgb(24, 24, 30));
            drawTabIcon(t, t * tw + tw / 2, active ? col::black : tabColor(t));
        }
        canvas.fillRect(0, 28, SCREEN_W, 2, tabColor(tab));

        char value[24];
        const char* label;
        for (int i = 0; i < rowCount(); i++) {
            int y = ROW_TOP + i * ROW_H;
            bool active = row(i, &label, value, sizeof(value));
            if (i == selected) {
                canvas.fillRoundRect(4, y, SCREEN_W - 8, ROW_H - 2, 4, col::tileHi);
                canvas.drawRoundRect(4, y, SCREEN_W - 8, ROW_H - 2, 4, col::orange);
                canvas.drawRoundRect(5, y + 1, SCREEN_W - 10, ROW_H - 4, 3, col::orange);
            }
            uiText(FONT_BODY, 14, y + 14, label, tab == MY_MENU ? col::dim : col::text);
            uiText(FONT_BODY, SCREEN_W - 14, y + 14, value, active ? col::dim : col::faint,
                   textdatum_t::middle_right);
        }

        canvas.fillRect(0, 218, SCREEN_W, 22, col::panel);
        uiText(FONT_SMALL, 10, 229, "Canon't EOS 30x30D", col::faint);
        const char* names[TABS] = {"SHOOT", "PLAY", "SET UP", "MY MENU"};
        uiText(FONT_SMALL, SCREEN_W - 10, 229, names[tab], tabColor(tab), textdatum_t::middle_right);
        uiPush();
    }

public:
    void enter() override {
        selected = -1;
        deleteArmed = false;
        deletedCount = -1;
        draw();
    }

    void leave() override {
        saveSettings();
    }

    bool key(const Input& in) override {
        if (in.menu) {
            playBeep();
            showScreen(liveScreen);
            return true;
        }
        return false;
    }

    void update(const Input& in) override {
        if (in.flick == FLICK_LEFT || in.flick == FLICK_RIGHT) {
            tab = (tab + (in.flick == FLICK_LEFT ? 1 : TABS - 1)) % TABS;
            selected = -1;
            deleteArmed = false;
            draw();
            return;
        }
        if (!in.tap) return;

        if (in.y < 30) {
            playBeep();
            tab = constrain(in.x / (SCREEN_W / TABS), 0, TABS - 1);
            selected = -1;
            deleteArmed = false;
            draw();
            return;
        }
        int i = (in.y - ROW_TOP) / ROW_H;
        if (in.y >= ROW_TOP && i < rowCount()) {
            char value[24];
            const char* label;
            if (row(i, &label, value, sizeof(value))) {
                playBeep();
                // Moving off the delete row disarms it.
                if (!(tab == PLAY && i == 2)) deleteArmed = false;
                selected = i;
                activate(i);
            }
        }
    }
};

// ============== Wi-Fi transfer ==============

class WifiScreen : public Screen {
    bool showPageQr = false;
    bool running = false;
    int images = 0;
    int clients = -1;
    uint32_t statusTime = 0;

    const Rect toggleRect = {180, 184, 128, 40};

    void drawHeader() {
        canvas.fillRect(0, 0, SCREEN_W, 24, col::panel);
        uiWifi(14, 18, col::yellow);
        uiText(FONT_LABEL, 30, 12, "Wi-Fi transfer", col::text);
        char status[20];
        if (clients > 0) snprintf(status, sizeof(status), "%d connected", clients);
        else             snprintf(status, sizeof(status), "waiting");
        uiText(FONT_SMALL, SCREEN_W - 10, 12, status, clients > 0 ? col::green : col::dim,
               textdatum_t::middle_right);
    }

    void draw() {
        canvas.fillScreen(col::black);
        drawHeader();

        // 148 px is not arbitrary. The join payload needs a 29-module symbol and
        // the quiet zone costs four modules a side, so anything narrower than
        // 29*4+32 drops the module size to 3 px and gets harder to scan. The
        // margin keeps that quiet zone, which the black background would
        // otherwise swallow.
        String payload = showPageQr ? String("http://") + TRANSFER_PORTAL_IP : transferJoinQR();
        canvas.qrcode(payload.c_str(), 14, 34, 148, 1, true);
        uiText(FONT_SMALL, 88, 196, showPageQr ? "Opens the page" : "Joins the network", col::dim,
               textdatum_t::middle_center);
        char line[24];
        snprintf(line, sizeof(line), "%d images on card", images);
        uiText(FONT_SMALL, 88, 212, line, col::faint, textdatum_t::middle_center);

        const int x = 180;
        uiText(FONT_SMALL, x, 42, showPageQr ? "Already joined?" : "1. Scan to join", col::dim);
        uiText(FONT_SMALL, x, 64, "NETWORK", col::faint);
        uiText(uiFit({FONT_LABEL, FONT_SMALL}, transferSSID(), SCREEN_W - x - 4), x, 80,
               transferSSID(), col::text);
        uiText(FONT_SMALL, x, 100, "PASSWORD", col::faint);
        uiText(FONT_LABEL, x, 116, transferPassword(), col::text);
        uiText(FONT_SMALL, x, 140, "2. Open", col::dim);
        uiText(FONT_LABEL, x, 156, TRANSFER_PORTAL_IP, col::text);

        canvas.fillRoundRect(toggleRect.x, toggleRect.y, toggleRect.w, toggleRect.h, 6, col::tile);
        uiText(FONT_SMALL, toggleRect.x + toggleRect.w / 2, toggleRect.y + toggleRect.h / 2,
               showPageQr ? "SHOW JOIN QR" : "SHOW PAGE QR", col::text, textdatum_t::middle_center);
        uiPush();
    }

public:
    void enter() override {
        running = false;
        if (!storageReady()) {
            showToast("NO CARD", col::redHi);
            showScreen(liveScreen);
            return;
        }
        drawSplash("Starting Wi-Fi...", col::dim);
        // Counted before the radio comes up, while the SPI bus is quiet.
        images = transferImageCount();
        if (!transferBegin()) {
            showToast("WI-FI FAILED", col::redHi);
            showScreen(liveScreen);
            return;
        }
        running = true;
        // No reason to light the LED while nobody looks through the camera,
        // and the access point is already the heaviest draw on the battery.
        cameraSetLed(false);
        showPageQr = false;
        clients = 0;
        statusTime = millis();
        draw();
    }

    void leave() override {
        if (running) {
            transferEnd();
            cameraSetLed(true);
            running = false;
        }
    }

    void update(const Input& in) override {
        if (!running) return;
        transferLoop();

        if (in.tap && toggleRect.contains(in.x, in.y)) {
            playBeep();
            showPageQr = !showPageQr;
            draw();
            return;
        }
        // Only the header changes, so the QR code never flickers.
        if (millis() - statusTime >= 1000) {
            statusTime = millis();
            int now = transferClientCount();
            if (now != clients) {
                clients = now;
                drawHeader();
                uiPushRect(0, 0, SCREEN_W, 24);
            }
        }
    }

    // The web server only advances when polled, so 10 ms per call would make a
    // page of thumbnails crawl. 1 ms still yields to the network stack.
    uint32_t idleMs() override { return 1; }
};

static MenuScreen menu;
static WifiScreen wifi;
Screen& menuScreen = menu;
Screen& wifiScreen = wifi;
