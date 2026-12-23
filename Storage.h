/*
 * Storage.h - captures on the SD card
 *
 * Images are 30x30 24-bit BMPs named IMG_0001.BMP onwards, like a real camera.
 * The two reserved fields of the BMP file header carry the CaptureInfo, which
 * image viewers ignore. Files from older firmware (frame_<millis>.bmp) are
 * listed too, just without that information.
 */

#ifndef STORAGE_H
#define STORAGE_H

#include <Arduino.h>
#include <time.h>
#include "Camera.h"

// Mount the card and index it. Shares the SPI bus, so call after SPI.begin().
bool storageBegin();
bool storageReady();

// Images, oldest first.
int storageCount();
const String& storageName(int index);

bool storageSave(const uint8_t* image, const CaptureInfo& info, String* savedName);
// A colour picture made elsewhere: 30x30 RGB, row by row from the top.
bool storageSaveColor(const uint8_t* rgb, String* savedName);
// Colour goes to rgb if given, laid out as above; image is always gray.
bool storageLoad(int index, uint8_t* image, CaptureInfo* info, uint8_t* rgb = nullptr);
bool storageDelete(int index);
int storageDeleteAll();

// File modification time. False if the clock was never set when it was saved.
bool storageTime(int index, struct tm* out);

// Captures that still fit on the card, capped at 9999 like the real thing.
int storageShotsRemaining();

#endif // STORAGE_H
