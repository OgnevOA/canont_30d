#include "Sound.h"
#include "Settings.h"

#include <M5Unified.h>

static bool canPlay() {
    return settings.beep && M5.Speaker.isEnabled();
}

// C, E, G, C then a quick descent
void playStartupTune() {
    if (!canPlay()) return;

    const float notes[] = {262.0, 330.0, 392.0, 523.0, 523.0, 392.0, 330.0};
    const uint32_t durations[] = {150, 150, 150, 300, 100, 100, 150};
    for (int i = 0; i < 7; i++) {
        if (i == 4) delay(50);
        M5.Speaker.tone(notes[i], durations[i]);
        delay(durations[i] + 10);
    }
}

// A high click then a lower one
void playShutterSound() {
    if (!canPlay()) return;
    M5.Speaker.tone(2000, 30);
    delay(40);
    M5.Speaker.tone(1500, 50);
    delay(60);
}

void playBeep() {
    if (!canPlay()) return;
    M5.Speaker.tone(1000, 20);
    delay(25);
}
