#pragma once

#include <stddef.h>
#include <stdint.h>

// Wire format, see docs/protocol.md.
struct __attribute__((packed)) Packet {
  uint8_t head[2] = {0xAA, 0xBB};
  float angle;        // deg
  uint16_t distance;  // cm
  uint16_t strength;
  uint8_t crc;        // CRC-8/MAXIM over angle, distance, strength
  uint8_t padding = 0;
};
static_assert(sizeof(Packet) == 12, "unexpected packet layout");

constexpr size_t kCrcOffset = 2;
constexpr size_t kCrcLength = 8;

inline uint8_t crc8(const uint8_t *data, size_t len) {
  uint8_t crc = 0;
  while (len--) {
    crc ^= *data++;
    for (uint8_t i = 0; i < 8; i++) {
      crc = (crc & 0x01) ? (crc >> 1) ^ 0x8C : crc >> 1;
    }
  }
  return crc;
}
