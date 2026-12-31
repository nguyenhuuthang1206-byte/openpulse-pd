// OpenPulse-PD rev 1.1 firmware: ESP32-C3 + CH224A (I2C) + INA226 + SSD1306 OLED
// License: MIT
//
// Serial commands (115200 baud): V5 V9 V12 V15 V20, ON, OFF, RST
// Knob: turn to choose a voltage, press to apply it, hold 1 s to switch the output.
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// Pin map, same as hardware/OpenPulse-PD.kicad_sch rev 1.1
static constexpr int PIN_ENC_A = 0, PIN_INA_ALERT = 1, PIN_ENC_B = 3;
static constexpr int PIN_SDA = 4, PIN_SCL = 5, PIN_PD_PG = 6, PIN_OUT_EN = 7, PIN_ENC_SW = 10;

static constexpr uint8_t INA226_ADDR = 0x40;
static constexpr float   SHUNT_OHMS  = 0.010f;
static constexpr float   OCP_LIMIT_A = 3.20f;

struct PdProfile { uint8_t volts, code; };
// CH224A register 0x0A codes. Code 5 (28 V) is above the ratings of this board and is never used.
static constexpr PdProfile PD[] = {{5, 0}, {9, 1}, {12, 2}, {15, 3}, {20, 4}};
static constexpr int NUM_PD = sizeof(PD) / sizeof(PD[0]);

Adafruit_SSD1306 display(128, 64, &Wire, -1);
static uint8_t pdAddr = 0;
static int  setIdx = 0, menuIdx = 0;
static bool outputOn = false, inaOk = false, oledOk = false;
static volatile bool ocpTripped = false;
static double energyMwh = 0;
static float vbus = 0, amps = 0;

static void IRAM_ATTR onAlert() { ocpTripped = true; }   // Q2 gate is already low by hardware here

static bool wr16(uint8_t reg, uint16_t v) {
  Wire.beginTransmission(INA226_ADDR); Wire.write(reg); Wire.write(v >> 8); Wire.write(v & 0xFF);
  return Wire.endTransmission() == 0;
}
static bool rd16(uint8_t reg, uint16_t& v) {
  Wire.beginTransmission(INA226_ADDR); Wire.write(reg);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(INA226_ADDR, (uint8_t)2) != 2) return false;
  v = Wire.read() << 8; v |= Wire.read();
  return true;
}
static bool measure() {
  uint16_t s, b;
  if (!rd16(0x01, s) || !rd16(0x02, b)) return false;
  amps = max(0.0f, (int16_t)s * 2.5e-6f / SHUNT_OHMS);
  vbus = b * 0.00125f;
  return true;
}

static void setOutput(bool on) {
  if (on) {
    float want = PD[setIdx].volts;
    if (ocpTripped || !inaOk || !measure() || fabsf(vbus - want) > 0.1f * want) {
      Serial.printf("{\"refused\":\"ON\",\"v\":%.2f,\"set_v\":%u,\"ocp\":%d}\n", vbus, PD[setIdx].volts, ocpTripped);
      return;
    }
  }
  digitalWrite(PIN_OUT_EN, on ? HIGH : LOW);
  outputOn = on;
}
static void clearTrip() { uint16_t v; rd16(0x06, v); ocpTripped = digitalRead(PIN_INA_ALERT) == LOW; }

static void requestPd(int idx) {
  setOutput(false);                       // never change the voltage under load
  if (!pdAddr) return;
  Wire.beginTransmission(pdAddr); Wire.write(0x0A); Wire.write(PD[idx].code);
  if (Wire.endTransmission() == 0) setIdx = menuIdx = idx;
}

void setup() {
  pinMode(PIN_OUT_EN, OUTPUT); digitalWrite(PIN_OUT_EN, LOW);
  Serial.begin(115200);
  pinMode(PIN_ENC_A, INPUT_PULLUP); pinMode(PIN_ENC_B, INPUT_PULLUP); pinMode(PIN_ENC_SW, INPUT_PULLUP);
  pinMode(PIN_INA_ALERT, INPUT_PULLUP); pinMode(PIN_PD_PG, INPUT);
  Wire.begin(PIN_SDA, PIN_SCL, 400000);

  // 588 us bus + 588 us shunt conversions; latching alert on shunt over-voltage
  inaOk = wr16(0x00, 0x40DF) && wr16(0x07, (uint16_t)(OCP_LIMIT_A * SHUNT_OHMS / 2.5e-6f)) && wr16(0x06, 0x8001);
  attachInterrupt(digitalPinToInterrupt(PIN_INA_ALERT), onAlert, FALLING);
  clearTrip();

  for (uint8_t a : {0x22, 0x23}) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) { pdAddr = a; break; }
  }
  requestPd(0);                           // start at 5 V, output off
  oledOk = display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  Serial.printf("{\"boot\":\"OpenPulse-PD\",\"rev\":\"1.1\",\"ina\":%d,\"pd_addr\":%u,\"oled\":%d}\n", inaOk, pdAddr, oledOk);
}

static void handleLine(String s) {
  s.trim(); s.toUpperCase();
  if (s == "ON") setOutput(true);
  else if (s == "OFF") setOutput(false);
  else if (s == "RST") { setOutput(false); clearTrip(); energyMwh = 0; }
  else if (s.startsWith("V")) {
    int v = s.substring(1).toInt();
    for (int i = 0; i < NUM_PD; ++i) if (PD[i].volts == v) requestPd(i);
  }
}
static void pollKnob(uint32_t now) {
  static int lastA = HIGH; static uint32_t tEdge = 0, tDown = 0; static bool down = false, held = false;
  int a = digitalRead(PIN_ENC_A);
  if (a != lastA && now - tEdge > 2) {
    tEdge = now; lastA = a;
    if (a == LOW) menuIdx = constrain(menuIdx + (digitalRead(PIN_ENC_B) == HIGH ? 1 : -1), 0, NUM_PD - 1);
  }
  bool p = digitalRead(PIN_ENC_SW) == LOW;
  if (p && !down) { down = true; held = false; tDown = now; }
  if (p && !held && now - tDown > 1000) { held = true; setOutput(!outputOn); }
  if (!p && down) { down = false; if (!held && now - tDown > 30) requestPd(menuIdx); }
}

void loop() {
  static uint32_t tMeas = 0, tShow = 0; static String line;
  static float sumV = 0, sumA = 0; static int n = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') { handleLine(line); line = ""; } else if (line.length() < 24) line += c;
  }
  uint32_t now = millis();
  pollKnob(now);
  if (ocpTripped && outputOn) { setOutput(false); Serial.println("{\"fault\":\"OCP\"}"); }

  if (now - tMeas >= 5) {
    float h = (now - tMeas) / 3.6e6f; tMeas = now;
    if (inaOk && !measure()) { inaOk = false; setOutput(false); }
    if (outputOn) energyMwh += vbus * amps * 1000.0f * h;
    sumV += vbus; sumA += amps; ++n;
  }
  if (now - tShow >= 200 && n) {
    tShow = now;
    float v = sumV / n, a = sumA / n; sumV = sumA = 0; n = 0;
    Serial.printf("{\"ms\":%lu,\"set_v\":%u,\"v\":%.3f,\"a\":%.4f,\"w\":%.3f,\"mwh\":%.2f,\"out\":%d,\"ocp\":%d,\"ina\":%d,\"pg\":%d}\n",
                  (unsigned long)now, PD[setIdx].volts, v, a, v * a, energyMwh, outputOn, ocpTripped, inaOk, digitalRead(PIN_PD_PG) == LOW);
    if (!oledOk) return;
    display.clearDisplay(); display.setTextColor(SSD1306_WHITE); display.setTextSize(1);
    display.setCursor(0, 0);
    display.printf("%2uV", PD[setIdx].volts);
    if (menuIdx != setIdx) display.printf(">%2uV", PD[menuIdx].volts);
    display.setCursor(80, 0); display.print(!inaOk ? "SENSOR!" : ocpTripped ? "OCP!" : outputOn ? "ON" : "OFF");
    display.setTextSize(2);
    display.setCursor(0, 14); display.printf("%6.2f V", v);
    display.setCursor(0, 34); display.printf("%6.3f A", a);
    display.setTextSize(1); display.setCursor(0, 56); display.printf("%.2f W  %.1f mWh", v * a, energyMwh);
    display.display();
  }
}
