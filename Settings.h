/*
 * Settings.h - user preferences, persisted in NVS
 */

#ifndef SETTINGS_H
#define SETTINGS_H

#include <Arduino.h>

struct Settings {
    uint8_t shutterIndex;   // Index into the camera's shutter speed list
    bool autoExposure;      // Program mode: live view picks shutterIndex itself
    uint8_t stackIndex;     // Index into STACK_OPTIONS, 0 = single frame
    bool autoLevels;        // Stretch contrast in live view and captures
    bool lensCorrection;    // Even out the lens's dark corners, once calibrated
    bool smoothScaling;     // false = sharp pixels, true = bilinear
    bool beep;              // Key and shutter sounds
    bool review;            // Show each capture before saving it
    bool meter;             // Exposure level indicator in live view
};

extern Settings settings;

// Frames averaged per capture. 16 x 63 still fits the uint16_t accumulator.
extern const uint8_t STACK_OPTIONS[];
extern const uint8_t STACK_OPTION_COUNT;

void loadSettings();
void saveSettings();

#endif // SETTINGS_H
