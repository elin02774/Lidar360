#pragma once

#include <stdint.h>

// Pin assignment (ESP32-S3 Zero)
constexpr int kPinTmcRx = 3;
constexpr int kPinTmcTx = 13;
constexpr int kPinLidarRx = 4;
constexpr int kPinLidarTx = 5;
constexpr int kPinEnable = 8;
constexpr int kPinStep = 11;
constexpr int kPinDir = 12;
constexpr int kPinLed = 21;

// Serial
constexpr uint32_t kBaud = 115200;

// TMC2209
constexpr float kSenseResistor = 0.11f;   // ohm
constexpr uint8_t kDriverAddress = 0b00;
constexpr uint16_t kMotorCurrentMa = 800; // RMS

// Motion. The rotor is assumed to turn 1:1 with the motor shaft.
constexpr uint16_t kMicrosteps = 16;
constexpr long kStepsPerRev = 200L * kMicrosteps;
constexpr float kMaxSpeed = 5000.0f;      // steps/s
constexpr float kDefaultSpeed = 400.0f;   // steps/s
