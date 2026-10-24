#include "Screens.h"
#include "Settings.h"
#include "Storage.h"
#include "Sound.h"

static int playIndex = 0;

static void drawEmpty(const char* title) {
    canvas.fillScreen(col::black);
    canvas.fillRect(0, 0, SCREEN_W, 22, col::blue);
    uiPlayIcon(8, 5, 12, col::text);
    uiText(FONT_LABEL, 26, 11, title, col::text);
    uiText(FONT_LABEL, SCREEN_W / 2, 118, storageReady() ? "No images" : "No card",
           col::dim, textdatum_t::middle_center);
    uiText(FONT_SMALL, SCREEN_W / 2, 142, "Press the shutter to go take some", col::faint,
           textdatum_t::middle_center);
    uiPush();
}

// ============== Single image ==============

class PlaybackScreen : public Screen {
    uint8_t image[IMAGE_SIZE];
    CaptureInfo info;
    bool loaded = false;
    bool deleteArmed = false;

    const Rect indexRect = {244, 148, 72, 40};
    const Rect deleteRect = {244, 194, 72, 40};

    void draw() {
        int count = storageCount();
        if (count == 0) {
            drawEmpty("Playback");
            return;
        }
        playIndex = constrain(playIndex, 0, count - 1);

        canvas.fillScreen(col::black);
        loaded = storageLoad(playIndex, image, &info);
        if (loaded) {
            uiDrawImage(image, 0, 0, VIEW_SCALE, settings.smoothScaling);
        } else {
            uiText(FONT_LABEL, VIEW_SIZE / 2, VIEW_SIZE / 2, "Can't read file", col::redHi,
                   textdatum_t::middle_center);
        }

        char line[24];
        snprintf(line, sizeof(line), "%d/%d", playIndex + 1, count);
        int w = canvas.textWidth(line, FONT_LABEL) + 14;
        uiDarken(6, 6, w, 20, 90);
        uiText(FONT_LABEL, 6 + w / 2, 16, line, col::text, textdatum_t::middle_center);
        if (count > 1) {
            canvas.fillTriangle(14, 108, 14, 132, 6, 120, col::rgb(200, 200, 200));
            canvas.fillTriangle(226, 108, 226, 132, 234, 120, col::rgb(200, 200, 200));
        }

        canvas.fillRect(VIEW_SIZE, 0, SCREEN_W - VIEW_SIZE, SCREEN_H, col::panel);
        canvas.fillRect(VIEW_SIZE, 22, 1, SCREEN_H - 22, col::divider);
        canvas.fillRect(VIEW_SIZE, 0, SCREEN_W - VIEW_SIZE, 22, col::blue);
        uiPlayIcon(247, 5, 12, col::text);
        uiText(FONT_SMALL, 263, 11, "PLAY", col::text);

        // Name without the extension
        String name = storageName(playIndex);
        int dot = name.lastIndexOf('.');
        if (dot > 0) name = name.substring(0, dot);
        uiText(uiFit({FONT_SMALL}, name.c_str(), 72), 246, 36, name.c_str(), col::text);

        struct tm t;
        if (storageTime(playIndex, &t)) {
            snprintf(line, sizeof(line), "%02d.%02d.%04d", t.tm_mday, t.tm_mon + 1, t.tm_year + 1900);
            uiText(FONT_SMALL, 246, 50, line, col::dim);
            snprintf(line, sizeof(line), "%02d:%02d", t.tm_hour, t.tm_min);
            uiText(FONT_SMALL, 246, 62, line, col::dim);
        } else {
            uiText(FONT_SMALL, 246, 50, "no date", col::faint);
        }

        if (loaded) uiHistogram(image, 245, 76, 70, 30);

        if (loaded && info.valid) {
            char speed[12];
            uiShutterLabel(speed, sizeof(speed), info.speed);
            snprintf(line, sizeof(line), "%s %s", exposureMode(info.autoExposure), speed);
            uiText(FONT_SMALL, 246, 120, line, col::redHi);
            if (info.stack > 1) snprintf(line, sizeof(line), "STACK %ux", info.stack);
            else                snprintf(line, sizeof(line), "SINGLE");
            if (info.levels) strncat(line, " AUTO", sizeof(line) - strlen(line) - 1);
            uiText(FONT_SMALL, 246, 133, line, col::text);
        } else {
            uiText(FONT_SMALL, 246, 120, "no shot info", col::faint);
        }

        canvas.fillRoundRect(indexRect.x, indexRect.y, indexRect.w, indexRect.h, 6, col::tile);
        uiGridIcon(254, 161, col::text);
        uiText(FONT_SMALL, 274, 168, "INDEX", col::text);

        canvas.fillRoundRect(deleteRect.x, deleteRect.y, deleteRect.w, deleteRect.h, 6,
                             deleteArmed ? col::red : col::tile);
        if (deleteArmed) {
            uiText(FONT_LABEL, 280, 214, "SURE?", col::text, textdatum_t::middle_center);
        } else {
            uiTrashIcon(260, 214, col::redHi);
            uiText(FONT_SMALL, 272, 214, "DEL", col::dim);
        }
        uiPush();
    }

    void step(int direction) {
        int count = storageCount();
        if (count < 2) return;
        playIndex = (playIndex + direction + count) % count;
        deleteArmed = false;
        draw();
    }

public:
    void enter() override {
        deleteArmed = false;
        draw();
    }

    bool key(const Input& in) override {
        if (in.play) {
            playBeep();
            showScreen(liveScreen);
            return true;
        }
        return false;
    }

    void update(const Input& in) override {
        if (in.flick == FLICK_LEFT)  { step(+1); return; }
        if (in.flick == FLICK_RIGHT) { step(-1); return; }
        if (!in.tap || storageCount() == 0) return;

        if (deleteRect.contains(in.x, in.y)) {
            playBeep();
            // Two taps: the first arms, the second deletes.
            if (deleteArmed) {
                storageDelete(playIndex);
                deleteArmed = false;
                if (playIndex >= storageCount()) playIndex = storageCount() - 1;
            } else {
                deleteArmed = true;
            }
            draw();
            return;
        }
        if (indexRect.contains(in.x, in.y)) {
            playBeep();
            showScreen(indexScreen);
            return;
        }
        if (in.x < VIEW_SIZE / 3)           step(-1);
        else if (in.x >= VIEW_SIZE * 2 / 3 && in.x < VIEW_SIZE) step(+1);
        else if (deleteArmed) { deleteArmed = false; draw(); }
    }
};

// ============== Index ==============

class IndexScreen : public Screen {
    static const int COLS = 4, ROWS = 3, PER_PAGE = COLS * ROWS;
    uint8_t thumbs[PER_PAGE][IMAGE_SIZE];
    bool thumbOk[PER_PAGE];
    int page = 0;

    Rect thumbRect(int slot) {
        return {(int16_t)(10 + (slot % COLS) * 77), (int16_t)(30 + (slot / COLS) * 70), 60, 60};
    }

    void draw() {
        int count = storageCount();
        if (count == 0) {
            drawEmpty("Playback");
            return;
        }
        int pages = (count + PER_PAGE - 1) / PER_PAGE;
        page = constrain(page, 0, pages - 1);
        int first = page * PER_PAGE;
        int last = min(count, first + PER_PAGE);

        canvas.fillScreen(col::black);
        canvas.fillRect(0, 0, SCREEN_W, 22, col::blue);
        uiPlayIcon(8, 5, 12, col::text);
        uiText(FONT_LABEL, 26, 11, "Playback", col::text);
        char range[24];
        snprintf(range, sizeof(range), "%d-%d / %d", first + 1, last, count);
        uiText(FONT_SMALL, 312, 11, range, col::text, textdatum_t::middle_right);

        for (int i = first; i < last; i++) {
            int slot = i - first;
            Rect r = thumbRect(slot);
            thumbOk[slot] = storageLoad(i, thumbs[slot], nullptr);
            if (thumbOk[slot]) {
                uiDrawImage(thumbs[slot], r.x, r.y, 2, false);
            } else {
                canvas.drawRect(r.x, r.y, r.w, r.h, col::faint);
                uiText(FONT_SMALL, r.x + r.w / 2, r.y + r.h / 2, "?", col::faint,
                       textdatum_t::middle_center);
            }
            if (i == playIndex) {
                for (int t = 0; t < 3; t++) {
                    canvas.drawRect(r.x - 3 + t, r.y - 3 + t, r.w + 6 - 2 * t, r.h + 6 - 2 * t, col::orange);
                }
            }
        }
        if (pages > 1) {
            uiText(FONT_SMALL, SCREEN_W / 2, 234, "swipe up / down for more", col::faint,
                   textdatum_t::middle_center);
        }
        uiPush();
    }

public:
    void enter() override {
        page = max(0, playIndex) / PER_PAGE;
        draw();
    }

    bool key(const Input& in) override {
        if (in.play) {
            playBeep();
            showScreen(liveScreen);
            return true;
        }
        return false;
    }

    void update(const Input& in) override {
        if (in.flick == FLICK_UP)   { page++; draw(); return; }
        if (in.flick == FLICK_DOWN) { page--; draw(); return; }
        if (!in.tap) return;
        for (int slot = 0; slot < PER_PAGE; slot++) {
            int i = page * PER_PAGE + slot;
            if (i < storageCount() && thumbRect(slot).contains(in.x, in.y)) {
                playBeep();
                openPlayback(i);
                return;
            }
        }
    }
};

static PlaybackScreen playback;
static IndexScreen indexView;
Screen& indexScreen = indexView;

void openPlayback(int index) {
    playIndex = index < 0 ? storageCount() - 1 : index;
    showScreen(playback);
}
