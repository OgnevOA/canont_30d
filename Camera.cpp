#include "Camera.h"
#include "Settings.h"

#include <Preferences.h>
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

// What the sensor reads in the dark, in its own 64 steps, which light adds to in
// a straight line. Its first column reads lower than the others.
#define SENSOR_BLACK       3
#define SENSOR_BLACK_COL0  0

// Lens correction: frames averaged to calibrate, the range the brightest spot
// of the paper must fall in (steps above black), and the most a corner may be
// brightened, so a lens that leaves one unlit does not fill it with noise.
#define LENS_FRAMES        64
#define LENS_MIN_PEAK      20
#define LENS_MAX_PEAK      58
#define LENS_MAX_GAIN      8

// Mid gray for the light meter, on the 0-255 scale.
#define METER_TARGET       118.0f

// Program mode. Speeds are about half a stop apart, so a deadband wider than a
// third of a stop keeps one step from overshooting into the next correction.
// Far off it takes two steps at a time, and after each change it waits a few
// frames for the new exposure to show before judging again.
#define AE_DEADBAND_EV     0.4f
#define AE_BIG_STEP_EV     1.5f
#define AE_SETTLE_FRAMES   2

// Highlights that blow out are gone for good, so it also gives up to a stop of
// exposure to keep them: once more than 2% of the frame is pure white, and back
// up only if that would leave less than 1%, so it does not hunt between speeds.
#define AE_BLOWN_PIXELS    18
#define AE_BLOWN_RETURN    9
#define AE_BLOWN_MAX_EV    1.0f

static A3080 sensor(A3080_CS_PIN, A3080_RESET_PIN);
static bool testMode = false;
static bool exposureOk = false;
static uint8_t rawFrame[IMAGE_SIZE];
static uint32_t testPatternCounter = 0;
static float meterEV = 0;
static int aeSettleFrames = 0;
static uint8_t lensLight[IMAGE_SIZE];   // light reaching each pixel, 255 = the most
static bool lensCalibrated = false;
static Preferences prefs;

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

    prefs.begin("a3080cam", true);
    lensCalibrated = prefs.isKey("lens")
                     && prefs.getBytes("lens", lensLight, sizeof(lensLight)) == sizeof(lensLight);
    prefs.end();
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

// Light at one shutter index relative to another.
static float lightRatio(int from, int to) {
    return (float)shutterDenominator(from) / shutterDenominator(to);
}

// How many pixels would be pure white with this many times the light. The
// sensor is linear, so the frame in hand answers that for any shutter.
static int blownPixels(const uint8_t* image, float light) {
    const float black = SENSOR_BLACK * 255 / 63.0f;
    const float limit = black + (255 - black) / light - 0.5f;
    int count = 0;
    for (int i = 0; i < IMAGE_SIZE; i++) {
        if (image[i] > limit) count++;
    }
    return count;
}

// One correction per call, from the frame just read and its exposure. The test
// pattern does not respond to the shutter, so it would only run to one end.
static void autoExposure(const uint8_t* image, float ev) {
    if (testMode || !settings.autoExposure) return;
    if (aeSettleFrames > 0) {
        aeSettleFrames--;
        return;
    }

    // Index 0 is the fastest speed: too bright moves down the list.
    int step = 0;
    if (ev > AE_DEADBAND_EV)       step = ev > AE_BIG_STEP_EV ? -2 : -1;
    else if (ev < -AE_DEADBAND_EV) step = ev < -AE_BIG_STEP_EV ? 2 : 1;

    const int current = settings.shutterIndex;
    const int slowest = shutterCount() - 1;
    if (step >= 0 && current > 0 && blownPixels(image, 1) > AE_BLOWN_PIXELS
        && ev + log2f(lightRatio(current, current - 1)) >= -AE_BLOWN_MAX_EV) {
        step = -1;
    }
    while (step > 0 && ev >= -AE_BLOWN_MAX_EV
           && blownPixels(image, lightRatio(current, min(current + step, slowest))) > AE_BLOWN_RETURN) {
        step--;
    }

    int index = constrain(current + step, 0, slowest);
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

// ============== Lens correction ==============

// Pixels come column by column, so the first column is the first 30.
static int blackLevel(int i) {
    return i < A3080_FRAME_HEIGHT ? SENSOR_BLACK_COL0 : SENSOR_BLACK;
}

static bool readRawFrame();

bool cameraCalibrateLens() {
    if (testMode) return false;

    static uint16_t sum[IMAGE_SIZE];
    memset(sum, 0, sizeof(sum));
    for (int n = 0; n < LENS_FRAMES; n++) {
        if (!readRawFrame()) return false;
        for (int i = 0; i < IMAGE_SIZE; i++) {
            sum[i] += rawFrame[i] & 0x3F;
        }
    }

    // Each pixel averaged with its neighbours, because in a dark corner the
    // sensor's steps are coarse. Pixels on an edge only average along it: the
    // inner neighbours alone would make it look brighter than it is.
    static float light[IMAGE_SIZE];
    float peak = 0;
    for (int x = 0; x < A3080_FRAME_WIDTH; x++) {
        for (int y = 0; y < A3080_FRAME_HEIGHT; y++) {
            int rx = (x > 0 && x < A3080_FRAME_WIDTH - 1) ? 1 : 0;
            int ry = (y > 0 && y < A3080_FRAME_HEIGHT - 1) ? 1 : 0;
            float total = 0;
            for (int nx = x - rx; nx <= x + rx; nx++) {
                for (int ny = y - ry; ny <= y + ry; ny++) {
                    int i = nx * A3080_FRAME_HEIGHT + ny;
                    total += (float)sum[i] / LENS_FRAMES - blackLevel(i);
                }
            }
            float average = total / ((2 * rx + 1) * (2 * ry + 1));
            light[x * A3080_FRAME_HEIGHT + y] = average;
            peak = max(peak, average);
        }
    }
    if (peak < LENS_MIN_PEAK || peak > LENS_MAX_PEAK) {
        Serial.printf("Lens not calibrated: paper too %s (%.1f steps, want %d to %d)\n",
                      peak < LENS_MIN_PEAK ? "dark" : "bright", peak, LENS_MIN_PEAK, LENS_MAX_PEAK);
        return false;
    }

    uint8_t darkest = 255;
    for (int i = 0; i < IMAGE_SIZE; i++) {
        lensLight[i] = (uint8_t)constrain(light[i] * 255 / peak + 0.5f, 255.0f / LENS_MAX_GAIN, 255.0f);
        darkest = min(darkest, lensLight[i]);
    }
    lensCalibrated = true;

    prefs.begin("a3080cam", false);
    bool stored = prefs.putBytes("lens", lensLight, sizeof(lensLight)) == sizeof(lensLight);
    prefs.end();
    Serial.printf("Lens calibrated: peak %.1f steps, darkest corner -%.1f stops%s\n",
                  peak, log2f(255.0f / darkest), stored ? "" : " (NOT stored)");
    return stored;
}

bool cameraLensCalibrated() {
    return lensCalibrated;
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

// A pixel summed over some frames, as 8-bit gray. Lens correction scales up
// what is above black by the light the lens kept from that pixel, so the middle
// of the picture comes out as it was.
static uint8_t toGray(int i, uint32_t sum, int frames) {
    float steps = (float)sum / frames;
    if (settings.lensCorrection && lensCalibrated) {
        steps = SENSOR_BLACK + (steps - blackLevel(i)) * 255 / lensLight[i];
    }
    return (uint8_t)constrain(steps * 255 / 63 + 0.5f, 0.0f, 255.0f);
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
        image[i] = toGray(i, rawFrame[i] & 0x3F, 1);
        sum += image[i];
    }

    // The indicator is smoothed so it does not twitch with sensor noise; auto
    // exposure works from the frame itself, which is already a 900-pixel mean.
    float mean = max(1.0f, (float)sum / IMAGE_SIZE);
    float ev = log2f(mean / METER_TARGET);
    meterEV += (ev - meterEV) * 0.3f;
    autoExposure(image, ev);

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

    for (int i = 0; i < IMAGE_SIZE; i++) {
        image[i] = toGray(i, accumulator[i], frames);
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

// "RAW speed frames", then 900 bytes of 0-63 a frame, column by column. A frame
// that could not be read goes out as 0xFF, so the count always holds.
void cameraSendRaw(int speed, int frames) {
    const int slowest = shutterDenominator(shutterCount() - 1);
    const int fastest = shutterDenominator(0);
    if (testMode || speed < slowest || speed > fastest || frames < 1) {
        Serial.printf("RAW refused: %s, speed %d to %d, 1 frame or more\n",
                      testMode ? "no sensor" : "bad request", slowest, fastest);
        return;
    }

    uint16_t cycles = A3080_CLOCK_HZ / speed;
    if (sensor.setExposure(cycles, A3080::minFramePeriodFor(cycles)) && readRawFrame()) {
        Serial.printf("\nRAW %d %d\n", speed, frames);
        for (int n = 0; n < frames; n++) {
            if (!readRawFrame()) memset(rawFrame, 0xFF, sizeof(rawFrame));
            Serial.write(rawFrame, sizeof(rawFrame));
        }
        Serial.println();
    } else {
        Serial.println("RAW refused: the sensor did not take the shutter");
    }
    cameraApplyExposure();
}

// "LENS", then the light reaching each pixel, 255 = the most, column by column.
// All 255 if the lens has not been calibrated.
void cameraSendLens() {
    Serial.print("\nLENS\n");
    for (int i = 0; i < IMAGE_SIZE; i++) {
        Serial.write(lensCalibrated ? lensLight[i] : (uint8_t)255);
    }
    Serial.println();
}
