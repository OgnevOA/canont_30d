#include "Camera.h"
#include "Settings.h"

#include <SPI.h>

// A3080 pins. MOSI=23, MISO=38, SCK=18 are the M-Bus SPI pins.
#define A3080_CS_PIN       33  // GPIO33 -> NCS
#define A3080_RESET_PIN    32  // GPIO32 -> RST (255 if not wired: exposure then cannot change)

// Set to true to force test mode (useful when the sensor is not connected).
#define FORCE_TEST_MODE    false

// Auto levels: how many pixels may clip at each end (~0.5% of 900), and the
// narrowest input range that is stretched to full scale, which caps the gain
// at 8x so a featureless surface does not turn into amplified noise.
#define LEVELS_CLIP_PIXELS 4
#define LEVELS_MIN_RANGE   32

// Mid gray for the light meter, on the 0-255 scale.
#define METER_TARGET       118.0f

// Program mode. Speeds are about half a stop apart, so a deadband wider than a
// third of a stop keeps one step from overshooting into the next correction.
// Far off it takes two steps at a time, and after each change it waits a few
// frames for the new exposure to show before judging again.
#define AE_DEADBAND_EV     0.4f
#define AE_BIG_STEP_EV     1.5f
#define AE_SETTLE_FRAMES   2

static A3080 sensor(A3080_CS_PIN, A3080_RESET_PIN);
static bool testMode = false;
static bool exposureOk = false;
static uint8_t rawFrame[IMAGE_SIZE];
static uint32_t testPatternCounter = 0;
static float meterEV = 0;
static int aeSettleFrames = 0;

// ============== Shutter speeds ==============

// Round speeds, roughly half a stop apart. The slowest is close to the longest
// exposure the sensor accepts: the frame period has to hold the shutter plus
// Frame_Period_Min_Bound in 16 bits.
static const uint16_t SHUTTER_SPEEDS[] = {48000, 32000, 24000, 16000, 12000, 8000, 6000, 4000,
                                          3000, 2000, 1500, 1000, 750, 500, 400};
static const uint8_t SHUTTER_COUNT = sizeof(SHUTTER_SPEEDS) / sizeof(SHUTTER_SPEEDS[0]);

uint8_t shutterCount() {
    return SHUTTER_COUNT;
}

uint16_t shutterDenominator(uint8_t index) {
    return SHUTTER_SPEEDS[min<uint8_t>(index, SHUTTER_COUNT - 1)];
}

uint16_t shutterCycles(uint8_t index) {
    return A3080_CLOCK_HZ / shutterDenominator(index);
}

uint8_t nearestShutterIndex(uint16_t cycles) {
    uint8_t best = 0;
    for (uint8_t i = 1; i < SHUTTER_COUNT; i++) {
        if (abs((int)shutterCycles(i) - (int)cycles) < abs((int)shutterCycles(best) - (int)cycles)) {
            best = i;
        }
    }
    return best;
}

// ============== Sensor ==============

// Pin states and the product ID in every SPI mode, for the serial log. Reads
// GPIO38 without pinMode(): on Arduino-ESP32 3.x pinMode() hands the pin back
// from the SPI bus, which ties MISO to constant low and makes every read from
// the sensor and the SD card return 0x00.
static void logSensorDiagnostics() {
    Serial.printf("Sensor pins: CS(GPIO%d)=%d RESET(GPIO%d) MISO(GPIO38)=%d\n",
                  A3080_CS_PIN, digitalRead(A3080_CS_PIN), A3080_RESET_PIN, digitalRead(38));

    const uint8_t modes[] = {SPI_MODE0, SPI_MODE1, SPI_MODE2, SPI_MODE3};
    Serial.print("Product ID by SPI mode:");
    for (int i = 0; i < 4; i++) {
        SPI.beginTransaction(SPISettings(2000000, MSBFIRST, modes[i]));
        digitalWrite(A3080_CS_PIN, LOW);
        delayMicroseconds(1);
        SPI.transfer(A3080_PRODUCT_ID);
        delayMicroseconds(A3080_T_SRAD_MOT);
        uint8_t id = SPI.transfer(0x00);
        digitalWrite(A3080_CS_PIN, HIGH);
        SPI.endTransaction();
        Serial.printf(" %d=0x%02X", i, id);
    }
    Serial.printf("  (expected 0x%02X in mode 3; 0x00 everywhere means MISO is not reaching the bus)\n",
                  A3080_PRODUCT_ID_VALUE);
}

void cameraBegin() {
    if (FORCE_TEST_MODE) {
        testMode = true;
        Serial.println("TEST MODE: forced");
        return;
    }

    pinMode(A3080_CS_PIN, OUTPUT);
    digitalWrite(A3080_CS_PIN, HIGH);
    // RESET is active high: left floating it can hold the chip in reset, and
    // the diagnostics below would read nothing.
    if (A3080_RESET_PIN != 255) {
        pinMode(A3080_RESET_PIN, OUTPUT);
        digitalWrite(A3080_RESET_PIN, LOW);
    }
    logSensorDiagnostics();

    // LED always on, 1600 cpi
    if (!sensor.begin(SPI, true, true)) {
        testMode = true;
        Serial.println("WARNING: A3080 not found, using a test pattern. Check wiring:");
        Serial.println("  3V3 -> VDD, GND -> GND");
        Serial.printf("  GPIO%d -> NCS, GPIO23 -> MOSI, GPIO38 -> MISO, GPIO18 -> SCLK, GPIO%d -> RST\n",
                      A3080_CS_PIN, A3080_RESET_PIN);
        return;
    }

    cameraApplyExposure();
}

bool cameraTestMode() {
    return testMode;
}

// The fastest frame period the shutter allows: live view is paced by reading
// frames over SPI, not by the sensor.
static bool applyExposure(bool log) {
    if (testMode) {
        exposureOk = true;
        return true;
    }

    uint16_t cycles = shutterCycles(settings.shutterIndex);
    exposureOk = sensor.setExposure(cycles, A3080::minFramePeriodFor(cycles));
    if (log || !exposureOk) {
        Serial.printf("Exposure 1/%u (%u cycles) %s, sensor running %u\n",
                      shutterDenominator(settings.shutterIndex), cycles,
                      exposureOk ? "applied" : "NOT applied", sensor.getShutter());
    }
    return exposureOk;
}

bool cameraApplyExposure() {
    aeSettleFrames = AE_SETTLE_FRAMES;
    return applyExposure(true);
}

// One correction per call, from the exposure of the frame just read. The test
// pattern does not respond to the shutter, so it would only run to one end.
static void autoExposure(float ev) {
    if (testMode || !settings.autoExposure) return;
    if (aeSettleFrames > 0) {
        aeSettleFrames--;
        return;
    }

    // Index 0 is the fastest speed: too bright moves down the list.
    int step = 0;
    if (ev > AE_DEADBAND_EV)       step = ev > AE_BIG_STEP_EV ? -2 : -1;
    else if (ev < -AE_DEADBAND_EV) step = ev < -AE_BIG_STEP_EV ? 2 : 1;
    int index = constrain((int)settings.shutterIndex + step, 0, (int)shutterCount() - 1);
    if (index == settings.shutterIndex) return;

    settings.shutterIndex = index;
    applyExposure(false);
    aeSettleFrames = AE_SETTLE_FRAMES;
}

bool cameraExposureOk() {
    return exposureOk;
}

void cameraSetLed(bool on) {
    if (!testMode) {
        sensor.setLedAlwaysOn(on);
    }
}

// ============== Images ==============

// Animated stand-in for the sensor, in the sensor's column-major order.
static void generateTestPattern(uint8_t* out) {
    testPatternCounter++;
    float t = testPatternCounter * 0.05f;

    for (int x = 0; x < A3080_FRAME_WIDTH; x++) {
        for (int y = 0; y < A3080_FRAME_HEIGHT; y++) {
            float fx = (float)x / A3080_FRAME_WIDTH;
            float fy = (float)y / A3080_FRAME_HEIGHT;
            float dx = fx - 0.5f;
            float dy = fy - 0.5f;
            float dist = sqrtf(dx * dx + dy * dy);
            float spiral = (sinf((atan2f(dy, dx) + t) * 3.0f + dist * 10.0f) + 1.0f) * 0.5f;
            float checker = ((int)(fx * 8 + t) + (int)(fy * 8)) % 2;
            float rings = (sinf(dist * 15.0f - t * 2.0f) + 1.0f) * 0.5f;
            float combined = spiral * 0.5f + checker * 0.2f + rings * 0.3f;

            // Signed arithmetic: on a black pixel an unsigned -2 wraps to 254
            // and clamps up to white instead of down to black.
            int pixel = (int)(combined * 63) + (random(0, 5) - 2);
            out[x * A3080_FRAME_HEIGHT + y] = (uint8_t)constrain(pixel, 0, 63);
        }
    }
}

static bool readRawFrame() {
    if (testMode) {
        generateTestPattern(rawFrame);
        return true;
    }
    return sensor.getFrame(rawFrame);
}

// Stretch the histogram so the darkest and brightest few pixels land on black
// and white. Percentiles rather than min/max, so a single hot or dead pixel
// cannot pin the range.
static void applyAutoLevels(uint8_t* image) {
    uint16_t histogram[256] = {0};
    for (int i = 0; i < IMAGE_SIZE; i++) {
        histogram[image[i]]++;
    }

    int lo = 0;
    for (int seen = 0; lo < 255; lo++) {
        seen += histogram[lo];
        if (seen > LEVELS_CLIP_PIXELS) break;
    }
    int hi = 255;
    for (int seen = 0; hi > 0; hi--) {
        seen += histogram[hi];
        if (seen > LEVELS_CLIP_PIXELS) break;
    }

    // Widen a narrow range around its centre to cap the gain.
    if (hi - lo < LEVELS_MIN_RANGE) {
        lo = (lo + hi - LEVELS_MIN_RANGE) / 2;
        if (lo < 0) lo = 0;
        if (lo > 255 - LEVELS_MIN_RANGE) lo = 255 - LEVELS_MIN_RANGE;
        hi = lo + LEVELS_MIN_RANGE;
    }

    uint8_t lut[256];
    for (int v = 0; v < 256; v++) {
        lut[v] = (uint8_t)constrain(((v - lo) * 255) / (hi - lo), 0, 255);
    }
    for (int i = 0; i < IMAGE_SIZE; i++) {
        image[i] = lut[image[i]];
    }
}

bool cameraLiveFrame(uint8_t* image) {
    if (!readRawFrame()) {
        return false;
    }

    uint32_t sum = 0;
    for (int i = 0; i < IMAGE_SIZE; i++) {
        image[i] = (uint8_t)(((rawFrame[i] & 0x3F) * 255) / 63);
        sum += image[i];
    }

    // The indicator is smoothed so it does not twitch with sensor noise; auto
    // exposure works from the frame itself, which is already a 900-pixel mean.
    float mean = max(1.0f, (float)sum / IMAGE_SIZE);
    float ev = log2f(mean / METER_TARGET);
    meterEV += (ev - meterEV) * 0.3f;
    autoExposure(ev);

    if (settings.autoLevels) {
        applyAutoLevels(image);
    }
    return true;
}

// Frames are summed at full precision and only then scaled, which is where
// stacking gains its depth: averaging noisy 6-bit frames resolves tones between
// the sensor's 64 steps, as well as cutting the noise itself.
bool cameraCapture(uint8_t* image, CaptureInfo* info, void (*progress)(int, int)) {
    static uint16_t accumulator[IMAGE_SIZE];
    int frames = STACK_OPTIONS[settings.stackIndex];
    memset(accumulator, 0, sizeof(accumulator));

    for (int n = 0; n < frames; n++) {
        if (!readRawFrame()) {
            return false;
        }
        for (int i = 0; i < IMAGE_SIZE; i++) {
            accumulator[i] += rawFrame[i] & 0x3F;
        }
        if (progress && frames > 1) {
            progress(n + 1, frames);
        }
    }

    uint32_t fullScale = 63UL * frames;
    for (int i = 0; i < IMAGE_SIZE; i++) {
        image[i] = (uint8_t)((accumulator[i] * 255UL + fullScale / 2) / fullScale);
    }
    if (settings.autoLevels) {
        applyAutoLevels(image);
    }

    info->speed = shutterDenominator(settings.shutterIndex);
    info->stack = frames;
    info->levels = settings.autoLevels;
    info->autoExposure = settings.autoExposure;
    info->valid = true;
    return true;
}

float cameraMeterEV() {
    return meterEV;
}
