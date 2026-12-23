#include "Screens.h"
#include "Settings.h"
#include "Storage.h"
#include "Sound.h"
#include "Logo.h"

static Screen* current = nullptr;

static char toastText[32] = "";
static uint16_t toastColor = col::text;
static uint32_t toastUntil = 0;

void showScreen(Screen& screen) {
    if (current) current->leave();
    current = &screen;
    current->enter();
}

void screensBegin() {
    showScreen(liveScreen);
}

void screensLoop() {
    Input in = uiReadInput();
    if (in.picture && storageSaveColor(in.picture, nullptr)) {
        openPlayback(-1);
        return;
    }
    Screen* before = current;

    if (!current->key(in)) {
        if (in.play || in.quick || in.menu) playBeep();
        if (in.shutter)     showScreen(liveScreen);
        else if (in.play)   openPlayback(-1);
        else if (in.quick)  openQuick(0);
        else if (in.menu)   showScreen(menuScreen);
    }

    // A screen that was just replaced must not also act on the same input.
    if (current == before) {
        current->update(in);
    }
    delay(current->idleMs());
}

void showToast(const char* message, uint16_t color) {
    strncpy(toastText, message, sizeof(toastText) - 1);
    toastColor = color;
    toastUntil = millis() + 1500;
}

void stackLabel(char* out, size_t size) {
    uint8_t frames = STACK_OPTIONS[settings.stackIndex];
    if (frames > 1) snprintf(out, size, "%ux", frames);
    else            snprintf(out, size, "OFF");
}

void drawSplash(const char* status, uint16_t statusColor) {
    canvas.fillScreen(col::black);
    canvas.drawBitmap((SCREEN_W - LOGO_WIDTH) / 2, 74, LOGO_BITMAP, LOGO_WIDTH, LOGO_HEIGHT, col::red);
    uiText(FONT_BIG, SCREEN_W / 2, 148, "EOS 30x30D", col::text, textdatum_t::middle_center);
    canvas.fillRect(110, 172, 100, 1, col::faint);
    uiText(FONT_SMALL, SCREEN_W / 2, 186, "0.0009 MEGAPIXELS  -  6-BIT  -  NO REGRETS", col::dim,
           textdatum_t::middle_center);
    uiText(FONT_SMALL, SCREEN_W / 2, 226, status, statusColor, textdatum_t::middle_center);
    uiPush();
}

void saveCapture(const uint8_t* image, const CaptureInfo& info) {
    if (!storageReady()) {
        showToast("NO CARD", col::redHi);
        return;
    }
    String name;
    if (storageSave(image, info, &name)) {
        int dot = name.lastIndexOf('.');
        if (dot > 0) name = name.substring(0, dot);
        char msg[32];
        snprintf(msg, sizeof(msg), "SAVED  %s", name.c_str());
        showToast(msg, col::green);
    } else {
        showToast("CARD ERROR", col::redHi);
    }
}

// ============== Live view ==============

class LiveScreen : public Screen {
    uint8_t image[IMAGE_SIZE];
    uint32_t sidebarTime = 0;
    uint8_t shownShutter = 0;   // what the sidebar shows; program mode moves it

    const Rect viewRect = {0, 0, VIEW_SIZE, VIEW_SIZE};
    const Rect tvRect = {243, 24, 75, 52};
    const Rect stackRect = {243, 80, 75, 40};
    const Rect levelsRect = {243, 124, 75, 40};
    const Rect shutterRect = {250, 186, 64, 54};
    const Rect wifiRect = {290, 0, 30, 24};

    void drawSidebar() {
        canvas.fillRect(VIEW_SIZE, 0, SCREEN_W - VIEW_SIZE, SCREEN_H, col::panel);
        canvas.fillRect(VIEW_SIZE, 0, 1, SCREEN_H, col::divider);
        uiStatusRow(6);

        char value[12];
        shownShutter = settings.shutterIndex;
        snprintf(value, sizeof(value), "%u", shutterDenominator(shownShutter));
        // A shutter the sensor never accepted shows red, rather than lying.
        uiTile(tvRect, exposureMode(settings.autoExposure), value, col::redHi,
               {FONT_VALUE, FONT_LABEL}, false, cameraExposureOk() ? col::text : col::redHi);
        if (settings.autoExposure) {
            uiText(FONT_SMALL, tvRect.x + tvRect.w - 6, tvRect.y + 9, "AUTO", col::green,
                   textdatum_t::middle_right);
        }
        stackLabel(value, sizeof(value));
        uiTile(stackRect, "STACK", value, col::dim, {FONT_VALUE, FONT_LABEL});
        uiTile(levelsRect, "LEVELS", settings.autoLevels ? "AUTO" : "OFF", col::dim,
               {FONT_VALUE, FONT_LABEL});

        if (storageReady()) {
            uiSdCard(252, 171, col::dim);
            snprintf(value, sizeof(value), "[%d]", storageShotsRemaining());
            uiText(uiFit({FONT_LABEL, FONT_SMALL}, value, 52), 266, 178, value, col::text);
        } else {
            uiText(FONT_SMALL, 280, 178, "NO CARD", col::redHi, textdatum_t::middle_center);
        }

        canvas.drawCircle(280, 214, 21, col::text);
        canvas.drawCircle(280, 214, 20, col::text);
        canvas.fillCircle(280, 214, 16, col::red);
        uiPushRect(VIEW_SIZE, 0, SCREEN_W - VIEW_SIZE, SCREEN_H);
        sidebarTime = millis();
    }

    void drawOverlay() {
        uiAfPoint(VIEW_SIZE / 2, VIEW_SIZE / 2, 40, col::text);

        if (settings.meter) {
            uiDarken(0, 216, VIEW_SIZE, 24, 90);
            uiExposureScale(40, 218, 160, cameraMeterEV());
        }
        if (cameraTestMode()) {
            uiText(FONT_SMALL, 6, 10, "TEST MODE", col::yellow);
        }
        if (millis() < toastUntil) {
            int w = canvas.textWidth(toastText, FONT_LABEL) + 24;
            uiDarken((VIEW_SIZE - w) / 2, 10, w, 26, 70);
            uiText(FONT_LABEL, VIEW_SIZE / 2, 23, toastText, toastColor, textdatum_t::middle_center);
        }
    }

    // Runs between stacked frames, so the counter shows over the frozen view.
    static void stackProgress(int n, int total) {
        char msg[24];
        snprintf(msg, sizeof(msg), "STACKING %d/%d", n, total);
        uiDarken(50, 100, 140, 40, 60);
        uiText(FONT_LABEL, VIEW_SIZE / 2, 112, msg, col::text, textdatum_t::middle_center);
        uiText(FONT_SMALL, VIEW_SIZE / 2, 130, "hold still", col::dim, textdatum_t::middle_center);
        uiPushRect(50, 100, 140, 40);
    }

    void capture() {
        static uint8_t shot[IMAGE_SIZE];
        CaptureInfo info;
        if (!cameraCapture(shot, &info, stackProgress)) {
            showToast("CAPTURE FAILED", col::redHi);
            return;
        }
        playShutterSound();
        if (settings.review) {
            openReview(shot, info);
        } else {
            saveCapture(shot, info);
            drawSidebar();
        }
    }

public:
    void enter() override {
        canvas.fillScreen(col::black);
        drawSidebar();
    }

    bool key(const Input& in) override {
        if (in.shutter) {
            capture();
            return true;
        }
        return false;
    }

    void update(const Input& in) override {
        if (in.calibrate) {
            bool ok = cameraCalibrateLens();
            showToast(ok ? "LENS CALIBRATED" : "NOT CALIBRATED", ok ? col::green : col::redHi);
        }
        if (in.tap) {
            // Touch shutter: tapping the picture takes it.
            if (viewRect.contains(in.x, in.y) || shutterRect.contains(in.x, in.y)) {
                capture();
                return;
            }
            if (tvRect.contains(in.x, in.y))     { playBeep(); openQuick(0); return; }
            if (stackRect.contains(in.x, in.y))  { playBeep(); openQuick(1); return; }
            if (levelsRect.contains(in.x, in.y)) { playBeep(); openQuick(2); return; }
            if (wifiRect.contains(in.x, in.y))   { playBeep(); showScreen(wifiScreen); return; }
        }

        if (cameraLiveFrame(image)) {
            uiDrawImage(image, 0, 0, VIEW_SCALE, settings.smoothScaling);
            drawOverlay();
            uiPushRect(0, 0, VIEW_SIZE, VIEW_SIZE);
        }

        // Battery level changes slowly, so every few seconds is plenty; the
        // shutter changes whenever program mode moves it.
        if (millis() - sidebarTime > 5000 || settings.shutterIndex != shownShutter) {
            drawSidebar();
        }
    }

    // Paced by reading frames from the sensor.
    uint32_t idleMs() override { return 0; }
};

// ============== Quick Control ==============

class QuickScreen : public Screen {
public:
    int item = 0;

private:
    static const int ITEMS = 4;
    const Rect menuRect = {258, 5, 56, 22};
    const Rect prevRect = {0, 170, 112, 50};
    const Rect nextRect = {208, 170, 112, 50};

    // The shutter's options are AUTO, then every speed: option n is speed n-1.
    int optionCount(int i) {
        switch (i) {
            case 0: return shutterCount() + 1;
            case 1: return STACK_OPTION_COUNT;
            default: return 2;
        }
    }

    int optionIndex(int i) {
        switch (i) {
            case 0: return settings.autoExposure ? 0 : settings.shutterIndex + 1;
            case 1: return settings.stackIndex;
            case 2: return settings.autoLevels;
            default: return settings.smoothScaling;
        }
    }

    void optionLabel(int i, int option, char* out, size_t size) {
        switch (i) {
            case 0:
                if (option == 0) snprintf(out, size, "AUTO");
                else uiShutterLabel(out, size, shutterDenominator(option - 1));
                break;
            case 1: STACK_OPTIONS[option] > 1 ? snprintf(out, size, "%ux", STACK_OPTIONS[option])
                                              : snprintf(out, size, "OFF"); break;
            case 2: snprintf(out, size, option ? "AUTO" : "OFF"); break;
            default: snprintf(out, size, option ? "SMOOTH" : "SHARP"); break;
        }
    }

    void adjust(int direction) {
        int option = optionIndex(item) + direction;
        if (option < 0 || option >= optionCount(item)) return;
        playBeep();
        switch (item) {
            case 0:
                // Leaving AUTO keeps the speed it had settled on, so the
                // first step out is to its neighbour, not to the end of the list.
                if (option == 0) {
                    settings.autoExposure = true;
                } else {
                    if (settings.autoExposure) {
                        settings.autoExposure = false;
                        break;
                    }
                    settings.shutterIndex = option - 1;
                    cameraApplyExposure();
                }
                break;
            case 1: settings.stackIndex = option; break;
            case 2: settings.autoLevels = option; break;
            default: settings.smoothScaling = option; break;
        }
        draw();
    }

    void draw() {
        canvas.fillScreen(col::black);
        canvas.fillRoundRect(6, 5, 24, 22, 4, col::text);
        uiText(FONT_VALUE, 18, 16, "Q", col::black, textdatum_t::middle_center);
        uiText(FONT_LABEL, 38, 16, "Quick Control", col::text);
        canvas.fillRoundRect(menuRect.x, menuRect.y, menuRect.w, menuRect.h, 4, col::tile);
        uiText(FONT_SMALL, menuRect.x + menuRect.w / 2, menuRect.y + 11, "MENU", col::text,
               textdatum_t::middle_center);

        const char* labels[ITEMS] = {settings.autoExposure ? "P  SHUTTER" : "Tv  SHUTTER",
                                     "STACK", "LEVELS", "SCALING"};
        char value[16];
        for (int i = 0; i < ITEMS; i++) {
            optionLabel(i, optionIndex(i), value, sizeof(value));
            uint16_t valueColor = (i == 0 && !cameraExposureOk()) ? col::redHi : col::text;
            uiTile(tileRect(i), labels[i], value, i == 0 ? col::redHi : col::dim,
                   {FONT_VALUE, FONT_LABEL}, i == item, valueColor);
        }

        // Adjust strip for the selected item
        const int y = 158;
        canvas.fillRect(0, y, SCREEN_W, SCREEN_H - y, col::panel);
        canvas.fillRect(0, y, SCREEN_W, 1, col::divider);
        char autoCaption[32];
        char speed[12];
        uiShutterLabel(speed, sizeof(speed), shutterDenominator(settings.shutterIndex));
        snprintf(autoCaption, sizeof(autoCaption), "Auto shutter, now %s", speed);
        const char* captions[ITEMS] = {settings.autoExposure ? autoCaption : "Shutter speed",
                                       "Frames averaged per capture",
                                       "Stretch contrast to black..white", "Viewfinder pixels"};
        const char* hints[ITEMS] = {"brighter  >", "less noise  >", "", ""};
        uiText(FONT_SMALL, 10, y + 10, captions[item], col::dim);
        uiText(FONT_SMALL, 310, y + 10, hints[item], col::dim, textdatum_t::middle_right);

        int option = optionIndex(item);
        int count = optionCount(item);
        canvas.fillRoundRect(116, y + 22, 88, 30, 4, col::tileHi);
        canvas.drawRoundRect(116, y + 22, 88, 30, 4, col::orange);
        canvas.drawRoundRect(117, y + 23, 86, 28, 3, col::orange);
        optionLabel(item, option, value, sizeof(value));
        uiText(uiFit({FONT_VALUE, FONT_LABEL}, value, 82), 160, y + 37, value, col::text,
               textdatum_t::middle_center);
        if (option > 0) {
            optionLabel(item, option - 1, value, sizeof(value));
            uiText(FONT_SMALL, 78, y + 37, value, col::dim, textdatum_t::middle_center);
        }
        if (option < count - 1) {
            // Out of AUTO lands on the speed it settled on, so show that.
            bool fromAuto = item == 0 && option == 0;
            optionLabel(item, fromAuto ? settings.shutterIndex + 1 : option + 1, value, sizeof(value));
            uiText(FONT_SMALL, 242, y + 37, value, col::dim, textdatum_t::middle_center);
        }

        canvas.fillRoundRect(4, y + 21, 36, 32, 5, col::tile);
        canvas.fillTriangle(28, y + 27, 28, y + 47, 16, y + 37, option > 0 ? col::text : col::faint);
        canvas.fillRoundRect(280, y + 21, 36, 32, 5, col::tile);
        canvas.fillTriangle(292, y + 27, 292, y + 47, 304, y + 37,
                            option < count - 1 ? col::text : col::faint);

        // Where the value sits among all of them
        const int rx = 40, rw = 240;
        for (int i = 0; i < count; i++) {
            int tx = rx + (count > 1 ? i * rw / (count - 1) : rw / 2);
            canvas.fillRect(tx, y + 66, 1, i == option ? 7 : 4, i == option ? col::orange : col::faint);
        }
        if (item == 0) {
            uiText(FONT_SMALL, 10, y + 72, "fast", col::faint);
            uiText(FONT_SMALL, 310, y + 72, "slow", col::faint, textdatum_t::middle_right);
        }

        uiPush();
    }

    Rect tileRect(int i) {
        return {(int16_t)(6 + (i % 2) * 156), (int16_t)(34 + (i / 2) * 60), 152, 54};
    }

public:
    void enter() override {
        draw();
    }

    void leave() override {
        saveSettings();
    }

    bool key(const Input& in) override {
        if (in.quick) {
            playBeep();
            showScreen(liveScreen);
            return true;
        }
        return false;
    }

    void update(const Input& in) override {
        if (in.tap) {
            for (int i = 0; i < ITEMS; i++) {
                if (tileRect(i).contains(in.x, in.y) && i != item) {
                    playBeep();
                    item = i;
                    draw();
                    return;
                }
            }
            if (menuRect.contains(in.x, in.y)) { playBeep(); showScreen(menuScreen); return; }
            if (prevRect.contains(in.x, in.y)) { adjust(-1); return; }
            if (nextRect.contains(in.x, in.y)) { adjust(+1); return; }
        }
        // Swiping the strip works like turning a dial.
        if (in.flick == FLICK_LEFT)  adjust(+1);
        if (in.flick == FLICK_RIGHT) adjust(-1);
    }
};

// ============== Review ==============

class ReviewScreen : public Screen {
public:
    uint8_t image[IMAGE_SIZE];
    CaptureInfo info;

private:
    const Rect saveRect = {244, 104, 72, 60};
    const Rect discardRect = {244, 172, 72, 60};

    void save() {
        saveCapture(image, info);
        showScreen(liveScreen);
    }

public:
    void enter() override {
        canvas.fillScreen(col::black);
        uiDrawImage(image, 0, 0, VIEW_SCALE, settings.smoothScaling);
        canvas.fillRect(VIEW_SIZE, 0, SCREEN_W - VIEW_SIZE, SCREEN_H, col::panel);
        canvas.fillRect(VIEW_SIZE, 0, 1, SCREEN_H, col::divider);
        uiHistogram(image, 245, 8, 70, 34);

        char speed[12], line[24];
        uiShutterLabel(speed, sizeof(speed), info.speed);
        snprintf(line, sizeof(line), "%s %s", exposureMode(info.autoExposure), speed);
        uiText(FONT_SMALL, 246, 56, line, col::redHi);
        if (info.stack > 1) snprintf(line, sizeof(line), "STACK %ux", info.stack);
        else                snprintf(line, sizeof(line), "SINGLE");
        uiText(FONT_SMALL, 246, 69, line, col::text);
        uiText(FONT_SMALL, 246, 82, info.levels ? "LEVELS AUTO" : "LEVELS OFF", col::text);

        canvas.fillRoundRect(saveRect.x, saveRect.y, saveRect.w, saveRect.h, 6, col::saveBg);
        uiCheckIcon(280, 124, col::text);
        uiText(FONT_LABEL, 280, 151, "SAVE", col::text, textdatum_t::middle_center);
        canvas.fillRoundRect(discardRect.x, discardRect.y, discardRect.w, discardRect.h, 6, col::tile);
        uiTrashIcon(280, 192, col::redHi);
        uiText(FONT_SMALL, 280, 220, "DISCARD", col::dim, textdatum_t::middle_center);
        uiPush();
    }

    // The shutter key saves and carries on shooting.
    bool key(const Input& in) override {
        if (in.shutter) {
            save();
            return true;
        }
        return false;
    }

    void update(const Input& in) override {
        if (!in.tap) return;
        if (saveRect.contains(in.x, in.y)) {
            playBeep();
            save();
        } else if (discardRect.contains(in.x, in.y)) {
            playBeep();
            showToast("DISCARDED", col::dim);
            showScreen(liveScreen);
        }
    }
};

// ============== Instances ==============

static LiveScreen live;
static QuickScreen quick;
static ReviewScreen review;
Screen& liveScreen = live;

void openQuick(int item) {
    quick.item = item;
    showScreen(quick);
}

void openReview(const uint8_t* image, const CaptureInfo& info) {
    memcpy(review.image, image, IMAGE_SIZE);
    review.info = info;
    showScreen(review);
}
