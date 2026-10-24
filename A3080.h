/*
 * A3080.h - ADNS-3080 Optical Mouse Sensor Library
 * 
 * Based on RCmags/ADNS3080 Arduino library
 * https://github.com/RCmags/ADNS3080
 * 
 * The ADNS-3080 is a 30x30 pixel optical sensor designed for mouse applications.
 * It can capture raw frame data for image processing applications.
 * 
 * Features:
 * - 30x30 pixel array (900 pixels total)
 * - SPI interface (MODE3)
 * - 6-bit pixel values (0-63)
 * - Frame capture mode for raw image retrieval
 */

#ifndef A3080_H
#define A3080_H

#include <Arduino.h>
#include <SPI.h>

// ============== Timing Constants (microseconds) ==============
#define A3080_T_IN_RST              500   // Reset initialization delay
#define A3080_T_PW_RESET            10    // Reset pulse width
#define A3080_T_SRAD_MOT            75    // Delay from address to data (motion registers)
#define A3080_T_SWW                 50    // Write-to-write delay
#define A3080_T_SRAD                50    // Delay from address to data (general registers)
#define A3080_T_LOAD                10    // Delay between pixel reads
#define A3080_T_BEXIT               4     // Burst mode exit delay

// How long a new exposure may take to show up in the measured Shutter and
// Frame_Period registers once committed (milliseconds)
#define A3080_APPLY_TIMEOUT_MS      50

// ============== Register Map ==============
#define A3080_PRODUCT_ID            0x00
#define A3080_REVISION_ID           0x01
#define A3080_MOTION                0x02
#define A3080_DELTA_X               0x03
#define A3080_DELTA_Y               0x04
#define A3080_SQUAL                 0x05
#define A3080_PIXEL_SUM             0x06
#define A3080_MAXIMUM_PIXEL         0x07
#define A3080_CONFIGURATION_BITS    0x0A
#define A3080_EXTENDED_CONFIG       0x0B
#define A3080_DATA_OUT_LOWER        0x0C
#define A3080_DATA_OUT_UPPER        0x0D
#define A3080_SHUTTER_LOWER         0x0E
#define A3080_SHUTTER_UPPER         0x0F
#define A3080_FRAME_PERIOD_LOWER    0x10
#define A3080_FRAME_PERIOD_UPPER    0x11
#define A3080_MOTION_CLEAR          0x12
#define A3080_FRAME_CAPTURE         0x13
#define A3080_SROM_ENABLE           0x14
#define A3080_FRAME_PERIOD_MAX_LOWER 0x19
#define A3080_FRAME_PERIOD_MAX_UPPER 0x1A
#define A3080_FRAME_PERIOD_MIN_LOWER 0x1B
#define A3080_FRAME_PERIOD_MIN_UPPER 0x1C
#define A3080_SHUTTER_MAX_LOWER     0x1D
#define A3080_SHUTTER_MAX_UPPER     0x1E
#define A3080_INVERSE_PRODUCT_ID    0x3F
#define A3080_PIXEL_BURST           0x40
#define A3080_MOTION_BURST          0x50
#define A3080_SROM_LOAD             0x60

// ============== Configuration_bits (0x0A) fields ==============
// Reset value is 0x09: bits 3..0 are reserved but come up set, so this register
// must always be read-modify-written rather than assembled from scratch.
#define A3080_CFG_RESERVED_MASK     0x0F
#define A3080_CFG_RES               (1 << 4)  // 0 = 400 cpi, 1 = 1600 cpi
#define A3080_CFG_SYS_TEST          (1 << 5)
#define A3080_CFG_LED_MODE          (1 << 6)  // 0 = LED always on, 1 = LED only while illuminating
#define A3080_CFG_MUST_BE_ZERO      (1 << 7)

// ============== Extended_Config (0x0B) fields ==============
#define A3080_EXT_FIXED_FR          (1 << 0)  // 1 = frame rate fixed by Frame_Period_Max_Bound
#define A3080_EXT_NAGC              (1 << 1)  // 1 = AGC off, shutter fixed by Shutter_Max_Bound
#define A3080_EXT_SERIAL_NPU        (1 << 2)
#define A3080_EXT_BUSY              (1 << 7)  // read-only: bound registers not yet safe to rewrite

// ============== Constants ==============
#define A3080_PRODUCT_ID_VALUE      0x17  // Expected product ID
#define A3080_CLOCK_HZ              24000000UL

// Frame_Period_Min_Bound reset value (post-SROM). begin() leaves this register
// alone, so it is the constant term in the datasheet's bound-ordering rule:
//   Frame_Period_Max_Bound >= Frame_Period_Min_Bound + Shutter_Max_Bound
#define A3080_FRAME_PERIOD_MIN_BOUND 3710

// Power-on values of the two bounds this driver drives. The shutter value is
// as read from a freshly powered chip.
#define A3080_SHUTTER_MAX_DEFAULT      9100   // ~379us at 24MHz
#define A3080_FRAME_PERIOD_MAX_DEFAULT 12000  // ~2000 frames/s at 24MHz

// Frame dimensions
#define A3080_FRAME_WIDTH           30
#define A3080_FRAME_HEIGHT          30
#define A3080_FRAME_SIZE            (A3080_FRAME_WIDTH * A3080_FRAME_HEIGHT)

// ============== Class Definition ==============
class A3080 {
private:
    uint8_t _csPin;
    uint8_t _resetPin;
    SPIClass* _spi;
    bool _initialized;
    bool _ledAlwaysOn;
    bool _highRes;
    uint16_t _shutterMaxBound;
    uint16_t _framePeriodMaxBound;

    void csLow();
    void csHigh();
    void spiWrite(uint8_t data);
    uint8_t spiRead();
    void configure();

    uint16_t read16(uint8_t lowerReg, uint8_t upperReg);
    void updateExtendedConfig(uint8_t setBits, uint8_t clearBits);
    bool commitBounds();
    
public:
    /**
     * Constructor
     * @param csPin     Chip select pin (active low)
     * @param resetPin  Reset pin (255 = not used, active high)
     */
    A3080(uint8_t csPin, uint8_t resetPin = 255);
    
    /**
     * Initialize the sensor
     * @param spi         SPI instance to use
     * @param ledAlwaysOn true = LED lit continuously, false = lit only while illuminating
     * @param highRes     true = 1600 cpi, false = 400 cpi
     * @return            true if sensor detected, false otherwise
     */
    bool begin(SPIClass& spi = SPI, bool ledAlwaysOn = true, bool highRes = true);
    
    /**
     * Reset the sensor via reset pin or soft reset
     */
    void reset();
    
    /**
     * Read a register value
     * @param reg   Register address
     * @return      Register value
     */
    uint8_t readRegister(uint8_t reg);
    
    /**
     * Write a value to a register
     * @param reg   Register address
     * @param value Value to write
     */
    void writeRegister(uint8_t reg, uint8_t value);
    
    /**
     * Clear motion registers
     */
    void motionClear();
    
    /**
     * Read displacement data
     * @param dx    Pointer to store X displacement
     * @param dy    Pointer to store Y displacement
     */
    void displacement(int8_t* dx, int8_t* dy);
    
    /**
     * Capture a frame and read all pixels
     * Pixels are stored in column-major order (column by column)
     * Each pixel is 6-bit (0-63), stored in the low bits of a byte
     * @param frameBuffer   Buffer to store 900 pixels
     * @return              true if successful
     */
    bool getFrame(uint8_t* frameBuffer);
    
    /**
     * Check if sensor is initialized
     */
    bool isInitialized() { return _initialized; }
    
    /**
     * Get product ID (should be 0x17 for ADNS-3080)
     */
    uint8_t getProductID() { return readRegister(A3080_PRODUCT_ID); }
    
    // ============== Image Settings ==============
    //
    // Shutter (0x0E/0x0F) and Frame_Period (0x10/0x11) are READ-ONLY measurement
    // registers. Exposure and frame rate are driven instead through the bound
    // registers, which only latch when Frame_Period_Max_Bound_Upper is written,
    // and only take effect at all once auto-exposure / auto-frame-rate are
    // disabled in Extended_Config.
    //
    // Frame capture stops the chip's frame clock until the next reset, and the
    // bounds only latch while frames are running. The exposure setters reset
    // the chip first for that reason, so they need the RESET pin wired.
    
    /**
     * Wait until the bound registers are safe to write (Extended_Config Busy = 0)
     * @param timeoutMs Maximum time to wait
     * @return          true if the sensor reported ready, false on timeout
     */
    bool waitReady(uint32_t timeoutMs = 20);
    
    /**
     * Enable or disable automatic gain control.
     * Exposure only follows setShutter() while this is disabled.
     */
    void setAutoExposure(bool enable);
    
    /**
     * Enable or disable automatic frame rate control.
     * Frame period only follows setFramePeriod() while this is disabled.
     */
    void setAutoFrameRate(bool enable);
    
    /**
     * Fix the exposure by writing Shutter_Max_Bound with AGC disabled.
     * Raises the frame period if needed to satisfy the datasheet's rule
     * Frame_Period_Max_Bound >= Frame_Period_Min_Bound + Shutter_Max_Bound.
     * @param shutter   Exposure in 24MHz clock cycles
     * @return          true if the sensor is now running this exposure
     */
    bool setShutter(uint16_t shutter);

    /**
     * Fix the frame period by writing Frame_Period_Max_Bound with automatic
     * frame rate disabled.
     * @param period    Frame period in 24MHz clock cycles (frame rate = 24e6 / period)
     * @return          true if the sensor is now running this frame period
     */
    bool setFramePeriod(uint16_t period);

    /**
     * Reset the chip and apply exposure and frame period together, latching
     * both with a single commit. Preferred when changing both at once.
     * @return  true if the sensor's measured shutter and frame period now match.
     *          False most often means the chip is frozen by an earlier frame
     *          capture and the RESET pin is not connected.
     */
    bool setExposure(uint16_t shutter, uint16_t framePeriod);
    
    /**
     * Get the exposure the sensor is actually running, in clock cycles.
     * This is a measurement and will differ from setShutter() while AGC is on.
     * It holds still while the chip is frozen by frame capture.
     */
    uint16_t getShutter();
    
    /**
     * Get the frame period the sensor is actually running, in clock cycles.
     */
    uint16_t getFramePeriod();
    
    /**
     * Get the configured bounds, as read back from the sensor. These return the
     * most recent value written rather than a measurement, even when the chip is
     * frozen and ignoring them; use getShutter() to see what is in force.
     */
    uint16_t getShutterMaxBound();
    uint16_t getFramePeriodMaxBound();
    
    /**
     * Raw Extended_Config, including the read-only Busy bit. Use to confirm that
     * NAGC and Fixed_FR are actually set.
     */
    uint8_t getExtendedConfig() { return readRegister(A3080_EXTENDED_CONFIG); }
    
    /**
     * Smallest frame period legal for a given exposure, per the bound rule.
     */
    static uint16_t minFramePeriodFor(uint16_t shutter);
    
    /**
     * Get surface quality (SQUAL) - indicates image quality
     * Higher values = better tracking surface
     * @return  8-bit quality value (0-255)
     */
    uint8_t getQuality() { return readRegister(A3080_SQUAL); }
    
    /**
     * Set resolution
     * @param highRes   true = 1600 CPI, false = 400 CPI
     */
    void setResolution(bool highRes);
    
    /**
     * Control the illumination LED
     * @param alwaysOn  true = lit continuously, false = lit only while illuminating
     */
    void setLedAlwaysOn(bool alwaysOn);
};

#endif // A3080_H
