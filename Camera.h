/*
 * Camera.h - the sensor, the image pipeline and exposure
 *
 * Images leave this module as 8-bit gray in the sensor's column-major order,
 * 900 bytes each. Stacking, lens correction and auto levels are applied here,
 * so screens only ever see finished images.
 */

#ifndef CAMERA_H
#define CAMERA_H

#include <Arduino.h>
#include "A3080.h"

#define IMAGE_SIZE A3080_FRAME_SIZE

// What went into a capture. Saved with the image, so playback can show it.
struct CaptureInfo {
    uint16_t speed;     // Shutter speed denominator: 1500 means 1/1500 s
    uint8_t stack;      // Frames averaged
    bool levels;        // Auto levels applied
    bool autoExposure;  // Shutter picked by program mode
    bool valid;         // false for images saved without this information
};

// ============== Shutter speeds ==============

// Speeds are listed as denominators, fastest first, and converted to sensor
// clock cycles on the way out.
uint8_t shutterCount();
uint16_t shutterDenominator(uint8_t index);
uint16_t shutterCycles(uint8_t index);
uint8_t nearestShutterIndex(uint16_t cycles);

// ============== Sensor ==============

// Bring the sensor up, falling back to a synthetic test pattern without one.
void cameraBegin();
bool cameraTestMode();

// Apply the shutter from settings. Returns whether the sensor confirmed it.
bool cameraApplyExposure();
bool cameraExposureOk();

// LED off while nobody is looking through the camera.
void cameraSetLed(bool on);

// ============== Lens correction ==============

// Measure how the lens darkens the corners, with nothing in view but blank,
// evenly lit white paper, and remember it until the next time. Once per lens.
// Returns whether the paper was lit well enough to go by.
bool cameraCalibrateLens();
bool cameraLensCalibrated();

// ============== Images ==============

// One live view frame, processed per settings. Also updates the light meter
// and, in program mode, steps the shutter toward mid gray, so settings'
// shutterIndex can change underneath the caller.
bool cameraLiveFrame(uint8_t* image);

// A full capture: stacked and levelled per settings. progress(n, total) runs
// after each stacked frame, for an on-screen counter.
bool cameraCapture(uint8_t* image, CaptureInfo* info, void (*progress)(int, int));

// Exposure of the last live frame relative to mid gray, in stops. Measured
// before auto levels hide it.
float cameraMeterEV();

// Send frames to USB serial exactly as the sensor reads them, at any shutter
// speed it can run, for measuring. Leaves the settings and exposure as they were.
void cameraSendRaw(int speed, int frames);
// Send the lens calibration the same way.
void cameraSendLens();

#endif // CAMERA_H
