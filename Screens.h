/*
 * Screens.h - the Canon't EOS screens and how they hand over to each other
 *
 * Keys work the same everywhere unless a screen claims one:
 *   A (shutter)  takes a picture in live view, and returns to it from anywhere
 *   B (play)     opens playback, and closes it again
 *   C (Q)        opens Quick Control, and closes it again
 *   C held       opens MENU
 */

#ifndef SCREENS_H
#define SCREENS_H

#include "Ui.h"
#include "Camera.h"

class Screen {
public:
    virtual void enter() {}
    virtual void leave() {}
    virtual void update(const Input& in) = 0;
    // Claim a key before the default routing sees it. Return true if handled.
    virtual bool key(const Input& in) { return false; }
    // Pause between loop iterations while this screen is up.
    virtual uint32_t idleMs() { return 10; }
};

void showScreen(Screen& screen);
void screensBegin();
void screensLoop();

// Boot screen, with a status line under the wordmark.
void drawSplash(const char* status, uint16_t statusColor);

// ============== Handovers ==============

extern Screen& liveScreen;
extern Screen& menuScreen;
extern Screen& wifiScreen;
extern Screen& indexScreen;

void openQuick(int item);                   // 0 shutter, 1 stack, 2 levels, 3 scaling
void openReview(const uint8_t* image, const CaptureInfo& info);
void openPlayback(int index);               // -1 for the newest image

// A message over the live view for a moment, e.g. after saving.
void showToast(const char* message, uint16_t color = col::text);

// Shared between the live view and the review screen.
void saveCapture(const uint8_t* image, const CaptureInfo& info);

// Sidebar tile values, also used by Quick Control and the menu.
void stackLabel(char* out, size_t size);

// Canon's mode letters: P (program) when the camera picks the shutter, Tv
// (time value) when the photographer does.
inline const char* exposureMode(bool autoExposure) {
    return autoExposure ? "P" : "Tv";
}

#endif // SCREENS_H
