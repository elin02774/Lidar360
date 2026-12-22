#include <AccelStepper.h>
#include <Adafruit_NeoPixel.h>
#include <Arduino.h>
#include <TMCStepper.h>

#include "config.h"
#include "protocol.h"

namespace {

TMC2209Stepper driver(&Serial1, kSenseResistor, kDriverAddress);
AccelStepper stepper(AccelStepper::DRIVER, kPinStep, kPinDir);
Adafruit_NeoPixel led(1, kPinLed, NEO_GRB + NEO_KHZ800);

bool scanning = false;

void setLed(uint8_t r, uint8_t g, uint8_t b) {
  led.setPixelColor(0, led.Color(r, g, b));
  led.show();
}

void handleCommand(const char *line) {
  if (strcasecmp(line, "M100") == 0) {
    scanning = true;
    setLed(0, 255, 0);
  } else if (strcasecmp(line, "M101") == 0) {
    scanning = false;
    setLed(0, 0, 255);
  } else if (strncasecmp(line, "M203 ", 5) == 0) {
    stepper.setSpeed(atof(line + 5));  // clamped to kMaxSpeed by AccelStepper
  }
}

// Non-blocking line reader, so that step generation is never stalled by a
// partially received command.
void pollHost() {
  static char line[32];
  static size_t len = 0;
  static bool overflow = false;

  while (Serial.available()) {
    const char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      line[len] = '\0';
      if (!overflow) handleCommand(line);
      len = 0;
      overflow = false;
    } else if (len < sizeof(line) - 1) {
      line[len++] = c;
    } else {
      overflow = true;
    }
  }
}

void sendSample(uint16_t distance, uint16_t strength) {
  Packet pkt;
  const long step = stepper.currentPosition() % kStepsPerRev;
  pkt.angle = step * 360.0f / kStepsPerRev;
  pkt.distance = distance;
  pkt.strength = strength;
  const uint8_t *raw = reinterpret_cast<const uint8_t *>(&pkt);
  pkt.crc = crc8(raw + kCrcOffset, kCrcLength);
  Serial.write(raw, sizeof(pkt));
}

// TF-Luna frame: 59 59 dist_l dist_h str_l str_h temp_l temp_h checksum
void pollLidar() {
  static uint8_t frame[9];
  static size_t idx = 0;

  while (Serial2.available()) {
    const uint8_t b = Serial2.read();
    if (idx < 2 && b != 0x59) {
      idx = 0;
      continue;
    }
    frame[idx++] = b;
    if (idx < sizeof(frame)) continue;
    idx = 0;

    uint8_t sum = 0;
    for (size_t i = 0; i < sizeof(frame) - 1; i++) sum += frame[i];
    if (sum == frame[8] && scanning) {
      sendSample(frame[2] | (frame[3] << 8), frame[4] | (frame[5] << 8));
    }
  }
}

}  // namespace

void setup() {
  led.begin();
  led.setBrightness(20);
  setLed(50, 0, 50);

  Serial.begin(kBaud);
  Serial1.begin(kBaud, SERIAL_8N1, kPinTmcRx, kPinTmcTx);
  Serial2.begin(kBaud, SERIAL_8N1, kPinLidarRx, kPinLidarTx);

  pinMode(kPinEnable, OUTPUT);
  digitalWrite(kPinEnable, LOW);

  driver.begin();
  driver.toff(4);
  driver.rms_current(kMotorCurrentMa);
  driver.microsteps(kMicrosteps);
  driver.pwm_autoscale(true);

  stepper.setMaxSpeed(kMaxSpeed);
  stepper.setSpeed(kDefaultSpeed);

  // TFmini-style "standard output format" command, carried over from v0.3.4.
  const uint8_t output_format[] = {0x42, 0x57, 0x02, 0x00, 0x00, 0x00, 0x01, 0x06};
  Serial2.write(output_format, sizeof(output_format));

  setLed(0, 0, 255);
}

void loop() {
  if (scanning) stepper.runSpeed();
  pollHost();
  pollLidar();
}
