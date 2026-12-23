#include "Settings.h"
#include "Camera.h"

#include <Preferences.h>

Settings settings = {
    .shutterIndex = 0,      // Replaced by the 1/3000 default in loadSettings()
    .autoExposure = false,
    .stackIndex = 0,
    .autoLevels = false,
    .lensCorrection = true,
    .smoothScaling = false,
    .beep = true,
    .review = true,
    .meter = true,
};

const uint8_t STACK_OPTIONS[] = {1, 2, 4, 8, 16};
const uint8_t STACK_OPTION_COUNT = sizeof(STACK_OPTIONS) / sizeof(STACK_OPTIONS[0]);

static Preferences preferences;

// The shutter is stored as clock cycles rather than as an index, so the speed
// list can change without saved settings pointing at the wrong entry; the value
// is snapped to the nearest speed on load. "shutterMax" is the key earlier
// firmware used for the same thing.
void loadSettings() {
    preferences.begin("a3080cam", true);
    uint16_t shutter = preferences.getUShort("shutterMax", 8000);
    settings.autoExposure = preferences.getBool("autoExp", false);
    settings.stackIndex = preferences.getUChar("stackIdx", 0);
    settings.autoLevels = preferences.getBool("autoLevels", false);
    settings.lensCorrection = preferences.getBool("lensCorr", true);
    settings.smoothScaling = preferences.getBool("smooth", false);
    settings.beep = preferences.getBool("beep", true);
    settings.review = preferences.getBool("review", true);
    settings.meter = preferences.getBool("meter", true);
    preferences.end();

    settings.shutterIndex = nearestShutterIndex(shutter);
    if (settings.stackIndex >= STACK_OPTION_COUNT) settings.stackIndex = 0;

    Serial.printf("Settings loaded: shutter=1/%u%s stack=%u levels=%d lens=%d smooth=%d beep=%d review=%d meter=%d\n",
                  shutterDenominator(settings.shutterIndex), settings.autoExposure ? " (auto)" : "",
                  STACK_OPTIONS[settings.stackIndex],
                  settings.autoLevels, settings.lensCorrection, settings.smoothScaling,
                  settings.beep, settings.review, settings.meter);
}

void saveSettings() {
    preferences.begin("a3080cam", false);
    preferences.putUShort("shutterMax", shutterCycles(settings.shutterIndex));
    preferences.putBool("autoExp", settings.autoExposure);
    preferences.putUChar("stackIdx", settings.stackIndex);
    preferences.putBool("autoLevels", settings.autoLevels);
    preferences.putBool("lensCorr", settings.lensCorrection);
    preferences.putBool("smooth", settings.smoothScaling);
    preferences.putBool("beep", settings.beep);
    preferences.putBool("review", settings.review);
    preferences.putBool("meter", settings.meter);
    preferences.end();
}
