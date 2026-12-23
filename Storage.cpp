#include "Storage.h"

#include <SD.h>
#include <SPI.h>
#include <Preferences.h>
#include <vector>
#include <algorithm>

#define SD_CS_PIN           4
#define BMP_HEADER_SIZE     54
#define BMP_ROW_SIZE        (((A3080_FRAME_WIDTH * 3) + 3) & ~3)
#define BMP_FILE_SIZE       (BMP_HEADER_SIZE + BMP_ROW_SIZE * A3080_FRAME_HEIGHT)

// High byte of the second reserved field, marking the CaptureInfo as ours.
#define INFO_MAGIC          0xC000
#define INFO_LEVELS         0x0020
#define INFO_AUTO           0x0040
#define INFO_STACK_MASK     0x001F

// Space a capture takes on the card. One cluster, assuming the 32 KB clusters
// SDHC cards are formatted with; a smaller cluster only makes the count low.
#define BYTES_PER_SHOT      32768UL

static bool ready = false;
static std::vector<String> names;
static uint16_t nextNumber = 1;
static int shotsRemaining = 0;
static Preferences prefs;

static String pathOf(const String& name) {
    return "/" + name;
}

static bool isImageName(const String& name) {
    String lower = name;
    lower.toLowerCase();
    return lower.endsWith(".bmp") && !lower.startsWith(".");
}

// IMG_0042.BMP -> 42, anything else -> 0
static int imageNumber(const String& name) {
    if (name.length() != 12 || !name.startsWith("IMG_")) return 0;
    return name.substring(4, 8).toInt();
}

static void scan() {
    names.clear();
    File root = SD.open("/");
    if (!root) return;

    int highest = 0;
    for (File entry = root.openNextFile(); entry; entry = root.openNextFile()) {
        if (entry.isDirectory()) continue;
        String name = entry.name();
        while (name.startsWith("/")) name = name.substring(1);
        if (isImageName(name)) {
            names.push_back(name);
            highest = max(highest, imageNumber(name));
        }
    }
    root.close();

    // Case-insensitive, so the older lowercase frame_*.bmp files sort before
    // IMG_*, which is also the order they were taken in.
    std::sort(names.begin(), names.end(), [](const String& a, const String& b) {
        return strcasecmp(a.c_str(), b.c_str()) < 0;
    });

    // Numbering continues from the stored counter, or from the highest file on
    // the card if that is further on, so a card from elsewhere never gets
    // overwritten.
    prefs.begin("a3080cam", true);
    uint16_t stored = prefs.getUShort("imgNum", 1);
    prefs.end();
    nextNumber = max<int>(stored, highest + 1);
    if (nextNumber > 9999) nextNumber = 1;
}

bool storageBegin() {
    ready = SD.begin(SD_CS_PIN, SPI, 25000000);
    if (!ready) {
        Serial.println("SD card not found (images won't be saved)");
        return false;
    }

    scan();
    uint64_t freeBytes = SD.totalBytes() - SD.usedBytes();
    shotsRemaining = (int)min<uint64_t>(freeBytes / BYTES_PER_SHOT, 9999);
    Serial.printf("SD card: %d images, next IMG_%04u, %d shots free\n",
                  (int)names.size(), nextNumber, shotsRemaining);
    return true;
}

bool storageReady() {
    return ready;
}

int storageCount() {
    return names.size();
}

const String& storageName(int index) {
    static const String none;
    return (index >= 0 && index < (int)names.size()) ? names[index] : none;
}

static void put16(uint8_t* p, uint16_t v) {
    p[0] = v & 0xFF;
    p[1] = v >> 8;
}

static void put32(uint8_t* p, uint32_t v) {
    for (int i = 0; i < 4; i++) p[i] = (v >> (8 * i)) & 0xFF;
}

static uint16_t get16(const uint8_t* p) {
    return p[0] | (p[1] << 8);
}

static uint32_t get32(const uint8_t* p) {
    return p[0] | (p[1] << 8) | (p[2] << 16) | ((uint32_t)p[3] << 24);
}

// RGB row by row from the top. The two info words land in the header's reserved
// fields, 0 for none.
static bool saveBmp(const uint8_t* rgb, uint16_t speed, uint16_t flags, String* savedName) {
    if (!ready) return false;

    // Skip numbers already taken, in case the card has files from elsewhere.
    char name[16];
    for (int tries = 0; tries < 9999; tries++) {
        snprintf(name, sizeof(name), "IMG_%04u.BMP", nextNumber);
        if (!SD.exists(pathOf(name))) break;
        nextNumber = nextNumber >= 9999 ? 1 : nextNumber + 1;
    }

    // Assemble the whole file first: one write is far faster than a byte at a
    // time over the shared bus.
    static uint8_t file[BMP_FILE_SIZE];
    memset(file, 0, sizeof(file));
    file[0] = 'B';
    file[1] = 'M';
    put32(file + 2, BMP_FILE_SIZE);
    put16(file + 6, speed);
    put16(file + 8, flags);
    put32(file + 10, BMP_HEADER_SIZE);
    put32(file + 14, 40);
    put32(file + 18, A3080_FRAME_WIDTH);
    put32(file + 22, A3080_FRAME_HEIGHT);    // positive: bottom-up rows
    put16(file + 26, 1);
    put16(file + 28, 24);
    put32(file + 34, BMP_ROW_SIZE * A3080_FRAME_HEIGHT);

    // Bottom-up BGR rows out.
    for (int y = 0; y < A3080_FRAME_HEIGHT; y++) {
        uint8_t* row = file + BMP_HEADER_SIZE + (A3080_FRAME_HEIGHT - 1 - y) * BMP_ROW_SIZE;
        for (int x = 0; x < A3080_FRAME_WIDTH; x++) {
            const uint8_t* pixel = rgb + (y * A3080_FRAME_WIDTH + x) * 3;
            row[x * 3 + 0] = pixel[2];
            row[x * 3 + 1] = pixel[1];
            row[x * 3 + 2] = pixel[0];
        }
    }

    File f = SD.open(pathOf(name), FILE_WRITE);
    if (!f) {
        Serial.printf("Failed to open %s\n", name);
        return false;
    }
    size_t written = f.write(file, sizeof(file));
    f.close();
    if (written != sizeof(file)) {
        Serial.printf("Short write on %s\n", name);
        return false;
    }

    names.push_back(name);
    nextNumber = nextNumber >= 9999 ? 1 : nextNumber + 1;
    prefs.begin("a3080cam", false);
    prefs.putUShort("imgNum", nextNumber);
    prefs.end();
    if (shotsRemaining > 0) shotsRemaining--;

    if (savedName) *savedName = name;
    Serial.printf("Saved %s\n", name);
    return true;
}

bool storageSave(const uint8_t* image, const CaptureInfo& info, String* savedName) {
    // Captures are gray and column-major.
    static uint8_t rgb[IMAGE_SIZE * 3];
    for (int y = 0; y < A3080_FRAME_HEIGHT; y++) {
        for (int x = 0; x < A3080_FRAME_WIDTH; x++) {
            memset(rgb + (y * A3080_FRAME_WIDTH + x) * 3, image[x * A3080_FRAME_HEIGHT + y], 3);
        }
    }
    uint16_t flags = INFO_MAGIC | (info.levels ? INFO_LEVELS : 0) | (info.autoExposure ? INFO_AUTO : 0)
                     | (info.stack & INFO_STACK_MASK);
    return saveBmp(rgb, info.speed, flags, savedName);
}

bool storageSaveColor(const uint8_t* rgb, String* savedName) {
    return saveBmp(rgb, 0, 0, savedName);
}

bool storageLoad(int index, uint8_t* image, CaptureInfo* info, uint8_t* rgb) {
    if (!ready || index < 0 || index >= (int)names.size()) return false;

    static uint8_t file[BMP_FILE_SIZE];
    File f = SD.open(pathOf(names[index]), FILE_READ);
    if (!f) return false;
    size_t got = f.read(file, sizeof(file));
    f.close();

    if (got < BMP_HEADER_SIZE || file[0] != 'B' || file[1] != 'M'
        || get32(file + 14) != 40 || get16(file + 28) != 24) {
        Serial.printf("%s: not a 24-bit BMP\n", names[index].c_str());
        return false;
    }
    int32_t width = (int32_t)get32(file + 18);
    int32_t height = (int32_t)get32(file + 22);
    uint32_t offset = get32(file + 10);
    if (width != A3080_FRAME_WIDTH || abs(height) != A3080_FRAME_HEIGHT
        || offset + BMP_ROW_SIZE * A3080_FRAME_HEIGHT > got) {
        Serial.printf("%s: unexpected size %dx%d\n", names[index].c_str(), width, height);
        return false;
    }

    for (int y = 0; y < A3080_FRAME_HEIGHT; y++) {
        int fileRow = height > 0 ? A3080_FRAME_HEIGHT - 1 - y : y;
        const uint8_t* row = file + offset + fileRow * BMP_ROW_SIZE;
        for (int x = 0; x < A3080_FRAME_WIDTH; x++) {
            const uint8_t* bgr = row + x * 3;
            image[x * A3080_FRAME_HEIGHT + y] = (bgr[2] * 38 + bgr[1] * 75 + bgr[0] * 15) >> 7;
            if (rgb) {
                uint8_t* pixel = rgb + (y * A3080_FRAME_WIDTH + x) * 3;
                pixel[0] = bgr[2];
                pixel[1] = bgr[1];
                pixel[2] = bgr[0];
            }
        }
    }

    if (info) {
        uint16_t flags = get16(file + 8);
        info->valid = (flags & 0xFF00) == INFO_MAGIC;
        info->speed = info->valid ? get16(file + 6) : 0;
        info->stack = info->valid ? (flags & INFO_STACK_MASK) : 0;
        info->levels = info->valid && (flags & INFO_LEVELS);
        info->autoExposure = info->valid && (flags & INFO_AUTO);
    }
    return true;
}

bool storageDelete(int index) {
    if (!ready || index < 0 || index >= (int)names.size()) return false;
    if (!SD.remove(pathOf(names[index]))) return false;
    names.erase(names.begin() + index);
    if (shotsRemaining < 9999) shotsRemaining++;
    return true;
}

int storageDeleteAll() {
    int removed = 0;
    while (!names.empty() && storageDelete(names.size() - 1)) {
        removed++;
    }
    return removed;
}

bool storageTime(int index, struct tm* out) {
    if (!ready || index < 0 || index >= (int)names.size()) return false;
    File f = SD.open(pathOf(names[index]), FILE_READ);
    if (!f) return false;
    time_t t = f.getLastWrite();
    f.close();
    localtime_r(&t, out);
    return out->tm_year + 1900 >= 2024;
}

int storageShotsRemaining() {
    return ready ? shotsRemaining : 0;
}
