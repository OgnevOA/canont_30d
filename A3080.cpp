/*
 * A3080.cpp - ADNS-3080 Optical Mouse Sensor Library Implementation
 * 
 * Based on RCmags/ADNS3080 Arduino library
 * https://github.com/RCmags/ADNS3080
 */

#include "A3080.h"

// ============== Constructor ==============

A3080::A3080(uint8_t csPin, uint8_t resetPin) {
    _csPin = csPin;
    _resetPin = resetPin;
    _spi = nullptr;
    _initialized = false;
    _ledAlwaysOn = true;
    _highRes = true;
    _shutterMaxBound = A3080_SHUTTER_MAX_DEFAULT;
    _framePeriodMaxBound = A3080_FRAME_PERIOD_MAX_DEFAULT;
}

// ============== Private Methods ==============

void A3080::csLow() {
    digitalWrite(_csPin, LOW);
    delayMicroseconds(1);
}

void A3080::csHigh() {
    delayMicroseconds(1);
    digitalWrite(_csPin, HIGH);
}

void A3080::spiWrite(uint8_t data) {
    _spi->transfer(data);
}

uint8_t A3080::spiRead() {
    return _spi->transfer(0x00);
}

// Read-modify-write: bits 3..0 are reserved but reset to 1, and bit 7 must stay
// zero, so the byte cannot be assembled from scratch. Called after every reset,
// which returns the register to its defaults.
void A3080::configure() {
    uint8_t config = readRegister(A3080_CONFIGURATION_BITS);
    config &= ~(A3080_CFG_MUST_BE_ZERO | A3080_CFG_SYS_TEST);
    // LED_MODE is inverted relative to intuition: 0 keeps the LED lit.
    if (_ledAlwaysOn) config &= ~A3080_CFG_LED_MODE;
    else              config |= A3080_CFG_LED_MODE;
    if (_highRes) config |= A3080_CFG_RES;
    else          config &= ~A3080_CFG_RES;
    writeRegister(A3080_CONFIGURATION_BITS, config);
}

// ============== Public Methods ==============

bool A3080::begin(SPIClass& spi, bool ledAlwaysOn, bool highRes) {
    _spi = &spi;
    _ledAlwaysOn = ledAlwaysOn;
    _highRes = highRes;
    
    // Configure CS pin
    pinMode(_csPin, OUTPUT);
    digitalWrite(_csPin, HIGH);
    
    // Configure RESET pin if provided
    if (_resetPin != 255) {
        pinMode(_resetPin, OUTPUT);
        digitalWrite(_resetPin, LOW);  // Keep reset low (inactive)
    }
    
    // Small delay for power stabilization
    delay(10);
    
    // Reset the sensor
    reset();
    
    // Wait for sensor to be ready after reset
    delay(10);
    
    // Verify Product ID
    uint8_t productId = readRegister(A3080_PRODUCT_ID);
    Serial.print("A3080 Product ID: 0x");
    Serial.println(productId, HEX);
    
    if (productId != A3080_PRODUCT_ID_VALUE) {
        Serial.print("A3080 Product ID mismatch: expected 0x");
        Serial.print(A3080_PRODUCT_ID_VALUE, HEX);
        Serial.print(", got 0x");
        Serial.println(productId, HEX);
        return false;
    }
    
    configure();
    delay(10);
    
    // Seed the cached bounds from the documented reset values rather than from a
    // readback. A reset chip holds the defaults by definition, and trusting a read
    // here would let a bad value become the bound that setFramePeriod() commits.
    _shutterMaxBound = A3080_SHUTTER_MAX_DEFAULT;
    _framePeriodMaxBound = A3080_FRAME_PERIOD_MAX_DEFAULT;
    Serial.printf("A3080 after reset: ext_cfg=0x%02X bounds=%u/%u (expected %u/%u)\n",
                  getExtendedConfig(), getShutterMaxBound(), getFramePeriodMaxBound(),
                  A3080_SHUTTER_MAX_DEFAULT, A3080_FRAME_PERIOD_MAX_DEFAULT);
    
    // Clear any pending motion data
    motionClear();
    
    _initialized = true;
    Serial.println("A3080 initialized successfully");
    return true;
}

void A3080::reset() {
    if (_resetPin != 255) {
        // Hardware reset: pulse reset pin HIGH
        digitalWrite(_resetPin, HIGH);
        delayMicroseconds(A3080_T_PW_RESET);
        digitalWrite(_resetPin, LOW);
        delayMicroseconds(A3080_T_IN_RST);
    } else {
        // No hardware reset available, just wait for sensor to stabilize
        delay(10);
    }
}

uint8_t A3080::readRegister(uint8_t reg) {
    _spi->beginTransaction(SPISettings(2000000, MSBFIRST, SPI_MODE3));
    csLow();
    
    // Send register address (bit 7 = 0 for read)
    spiWrite(reg & 0x7F);
    delayMicroseconds(A3080_T_SRAD_MOT);
    
    // Read data
    uint8_t data = spiRead();
    
    csHigh();
    _spi->endTransaction();
    
    return data;
}

void A3080::writeRegister(uint8_t reg, uint8_t value) {
    _spi->beginTransaction(SPISettings(2000000, MSBFIRST, SPI_MODE3));
    csLow();
    
    // Send register address (bit 7 = 1 for write)
    spiWrite(reg | 0x80);
    
    // Send data
    spiWrite(value);
    
    csHigh();
    _spi->endTransaction();
    delayMicroseconds(A3080_T_SWW);
}

// The datasheet requires the upper byte of every 16-bit pair to be read first,
// and the two reads to be consecutive, or the value can tear across a sensor update.
uint16_t A3080::read16(uint8_t lowerReg, uint8_t upperReg) {
    uint16_t upper = readRegister(upperReg);
    uint16_t lower = readRegister(lowerReg);
    return (upper << 8) | lower;
}

void A3080::motionClear() {
    writeRegister(A3080_MOTION_CLEAR, 0x00);
}

void A3080::displacement(int8_t* dx, int8_t* dy) {
    _spi->beginTransaction(SPISettings(2000000, MSBFIRST, SPI_MODE3));
    csLow();
    
    // Request motion burst
    spiWrite(A3080_MOTION_BURST);
    delayMicroseconds(A3080_T_SRAD_MOT);
    
    // Check if motion occurred
    uint8_t motion = (spiRead() & 0x80) >> 7;
    
    if (motion) {
        *dx = (int8_t)spiRead();
        *dy = (int8_t)spiRead();
    } else {
        *dx = 0;
        *dy = 0;
    }
    
    csHigh();
    _spi->endTransaction();
}

bool A3080::getFrame(uint8_t* frameBuffer) {
    // Trigger frame capture by writing 0x83 to Frame_Capture register
    writeRegister(A3080_FRAME_CAPTURE, 0x83);
    
    _spi->beginTransaction(SPISettings(2000000, MSBFIRST, SPI_MODE3));
    csLow();
    
    // Request pixel burst
    spiWrite(A3080_PIXEL_BURST);
    delayMicroseconds(A3080_T_SRAD);
    
    // Wait for first pixel (bit 6 set indicates start of frame)
    uint8_t pixel = 0;
    int timeout = 1000;  // Timeout counter
    
    while ((pixel & 0x40) == 0 && timeout > 0) {
        pixel = spiRead();
        delayMicroseconds(A3080_T_LOAD);
        timeout--;
    }
    
    if (timeout == 0) {
        csHigh();
        _spi->endTransaction();
        Serial.println("A3080: Frame capture timeout waiting for first pixel");
        return false;
    }
    
    // Read all 900 pixels (30x30)
    // Sensor outputs pixels in column-major order (column by column)
    // Each pixel is 6-bit (0-63), stored in lower 6 bits
    for (int i = 0; i < A3080_FRAME_SIZE; i++) {
        frameBuffer[i] = pixel & 0x3F;  // Mask to 6 bits (0-63)
        
        // Read next pixel
        pixel = spiRead();
        delayMicroseconds(A3080_T_LOAD);
    }
    
    csHigh();
    _spi->endTransaction();
    delayMicroseconds(A3080_T_LOAD + A3080_T_BEXIT);
    
    return true;
}

// ============== Image Settings ==============

bool A3080::waitReady(uint32_t timeoutMs) {
    uint32_t start = millis();
    while (readRegister(A3080_EXTENDED_CONFIG) & A3080_EXT_BUSY) {
        if (millis() - start >= timeoutMs) {
            return false;
        }
        delayMicroseconds(200);
    }
    return true;
}

void A3080::updateExtendedConfig(uint8_t setBits, uint8_t clearBits) {
    // Busy is read-only, so mask it out of the value written back.
    uint8_t cfg = readRegister(A3080_EXTENDED_CONFIG) & ~A3080_EXT_BUSY;
    cfg = (cfg | setBits) & ~clearBits;
    writeRegister(A3080_EXTENDED_CONFIG, cfg);
}

void A3080::setAutoExposure(bool enable) {
    // NAGC is active-high for "no AGC", so enabling AGC means clearing it.
    if (enable) updateExtendedConfig(0, A3080_EXT_NAGC);
    else        updateExtendedConfig(A3080_EXT_NAGC, 0);
}

void A3080::setAutoFrameRate(bool enable) {
    if (enable) updateExtendedConfig(0, A3080_EXT_FIXED_FR);
    else        updateExtendedConfig(A3080_EXT_FIXED_FR, 0);
}

uint16_t A3080::minFramePeriodFor(uint16_t shutter) {
    uint32_t required = (uint32_t)A3080_FRAME_PERIOD_MIN_BOUND + shutter;
    return (required > 0xFFFF) ? 0xFFFF : (uint16_t)required;
}

// Busy only clears as frames go by. A frame capture stops the frame clock until
// the next reset, so on a frozen chip Busy stays set and the bounds can be
// written but never take effect. Waiting on Busy therefore doubles as the check
// that the chip is running at all.
bool A3080::commitBounds() {
    uint16_t framePeriod = _framePeriodMaxBound;
    uint16_t required = minFramePeriodFor(_shutterMaxBound);
    if (framePeriod < required) {
        framePeriod = required;
    }

    // Writing a bound before the previous commit has landed can leave the chip
    // in an undefined state.
    if (!waitReady()) {
        Serial.println("A3080: sensor frozen by frame capture, exposure not applied (is RESET wired?)");
        return false;
    }

    // Lower byte before upper for both pairs; the write to
    // Frame_Period_Max_Bound_Upper is what latches all three bounds.
    writeRegister(A3080_SHUTTER_MAX_LOWER, _shutterMaxBound & 0xFF);
    writeRegister(A3080_SHUTTER_MAX_UPPER, (_shutterMaxBound >> 8) & 0xFF);
    writeRegister(A3080_FRAME_PERIOD_MAX_LOWER, framePeriod & 0xFF);
    writeRegister(A3080_FRAME_PERIOD_MAX_UPPER, (framePeriod >> 8) & 0xFF);

    // The new bounds land over the next two frames.
    if (!waitReady()) {
        Serial.println("A3080: bounds written but never latched");
        return false;
    }

    // With AGC and auto frame rate off, the measured registers report the
    // bounds exactly once they are in force, which can be a frame or two after
    // Busy clears. Reading the bounds themselves back proves nothing: they
    // return the last value written even on a frozen chip.
    uint16_t shutter = 0;
    uint16_t period = 0;
    uint32_t start = millis();
    do {
        shutter = getShutter();
        period = getFramePeriod();
        if (shutter == _shutterMaxBound && period == framePeriod) {
            return true;
        }
        delayMicroseconds(200);
    } while (millis() - start < A3080_APPLY_TIMEOUT_MS);
    
    Serial.printf("A3080: running shutter %u / period %u, asked for %u / %u\n",
                  shutter, period, _shutterMaxBound, framePeriod);
    return false;
}

bool A3080::setShutter(uint16_t shutter) {
    return setExposure(shutter, _framePeriodMaxBound);
}

bool A3080::setFramePeriod(uint16_t period) {
    return setExposure(_shutterMaxBound, period);
}

bool A3080::setExposure(uint16_t shutter, uint16_t framePeriod) {
    // Leave room for the min bound so the shutter can never make the required
    // frame period overflow 16 bits.
    const uint16_t maxShutter = 0xFFFF - A3080_FRAME_PERIOD_MIN_BOUND;
    if (shutter > maxShutter) shutter = maxShutter;

    _shutterMaxBound = shutter;
    _framePeriodMaxBound = framePeriod;

    // Exposure only changes while the chip is navigating, and every frame
    // capture stops navigation until the next reset. Resetting every time,
    // rather than tracking captures, also recovers a chip left frozen by an
    // earlier session: the sensor keeps power across an ESP32 restart.
    reset();
    configure();
    updateExtendedConfig(A3080_EXT_NAGC | A3080_EXT_FIXED_FR, 0);
    return commitBounds();
}

uint16_t A3080::getShutter() {
    return read16(A3080_SHUTTER_LOWER, A3080_SHUTTER_UPPER);
}

uint16_t A3080::getFramePeriod() {
    return read16(A3080_FRAME_PERIOD_LOWER, A3080_FRAME_PERIOD_UPPER);
}

uint16_t A3080::getShutterMaxBound() {
    return read16(A3080_SHUTTER_MAX_LOWER, A3080_SHUTTER_MAX_UPPER);
}

uint16_t A3080::getFramePeriodMaxBound() {
    return read16(A3080_FRAME_PERIOD_MAX_LOWER, A3080_FRAME_PERIOD_MAX_UPPER);
}

void A3080::setResolution(bool highRes) {
    _highRes = highRes;
    configure();
}

void A3080::setLedAlwaysOn(bool alwaysOn) {
    _ledAlwaysOn = alwaysOn;
    configure();
}
