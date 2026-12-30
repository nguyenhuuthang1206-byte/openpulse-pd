// OpenPulse-PD Firmware (ESP32-C3 + CH224K USB-C PD + INA226 + SSD1306 OLED)
// License: MIT (100% open-source maker firmware)

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// ---------------- Pin Map (matches OpenPulse-PD KiCad schematic) ----------------
static constexpr int PIN_INA_ALERT = 1;   // Active-low hardware OCP interrupt
static constexpr int PIN_ENC_A     = 2;
static constexpr int PIN_ENC_B     = 3;
static constexpr int PIN_PD_CFG1   = 4;   // CH224K CFG1
static constexpr int PIN_PD_CFG2   = 5;   // CH224K CFG2
static constexpr int PIN_PD_CFG3   = 6;   // CH224K CFG3
static constexpr int PIN_OUT_EN    = 7;   // High-side MOSFET gate driver (HIGH = ON)
static constexpr int PIN_I2C_SDA   = 8;
static constexpr int PIN_I2C_SCL   = 9;
static constexpr int PIN_ENC_SW    = 10;

static constexpr uint8_t INA226_ADDR = 0x40;
static constexpr float   SHUNT_OHMS  = 0.010f; // 10 mOhm 1% 2512 Kelvin shunt
static constexpr float   OCP_LIMIT_A = 3.00f;  // Software + hardware safety ceiling

struct PdProfile {
  uint8_t volts;
  uint8_t cfg1;
  uint8_t cfg2;
  uint8_t cfg3;
};

// CH224K datasheet truth table (5V/9V/12V/15V/20V)
static constexpr PdProfile PD_PROFILES[] = {
  { 5,  1, 0, 0 },
  { 9,  0, 0, 0 },
  { 12, 0, 0, 1 },
  { 15, 0, 1, 1 },
  { 20, 0, 1, 0 },
};
static constexpr size_t NUM_PROFILES = sizeof(PD_PROFILES) / sizeof(PD_PROFILES[0]);

Adafruit_SSD1306 display(128, 64, &Wire, -1);

static size_t g_profile_idx = 0;
static bool   g_output_on   = false;
static volatile bool g_ocp_tripped = false;
static double g_energy_mwh  = 0.0;
static uint32_t g_last_ms   = 0;

void IRAM_ATTR onInaAlert() {
  digitalWrite(PIN_OUT_EN, LOW);
  g_ocp_tripped = true;
}

static uint16_t inaRead16(uint8_t reg) {
  Wire.beginTransmission(INA226_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return 0;
  if (Wire.requestFrom(INA226_ADDR, (uint8_t)2) != 2) return 0;
  uint16_t hi = Wire.read();
  uint16_t lo = Wire.read();
  return (hi << 8) | lo;
}

static void inaWrite16(uint8_t reg, uint16_t val) {
  Wire.beginTransmission(INA226_ADDR);
  Wire.write(reg);
  Wire.write((uint8_t)(val >> 8));
  Wire.write((uint8_t)(val & 0xFF));
  Wire.endTransmission();
}

static void applyPdProfile(size_t idx) {
  const auto& p = PD_PROFILES[idx % NUM_PROFILES];
  digitalWrite(PIN_PD_CFG1, p.cfg1 ? HIGH : LOW);
  digitalWrite(PIN_PD_CFG2, p.cfg2 ? HIGH : LOW);
  digitalWrite(PIN_PD_CFG3, p.cfg3 ? HIGH : LOW);
}

static void setOutput(bool enable) {
  if (enable && g_ocp_tripped) return;
  g_output_on = enable;
  digitalWrite(PIN_OUT_EN, g_output_on ? HIGH : LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_OUT_EN, OUTPUT);
  digitalWrite(PIN_OUT_EN, LOW);

  pinMode(PIN_PD_CFG1, OUTPUT);
  pinMode(PIN_PD_CFG2, OUTPUT);
  pinMode(PIN_PD_CFG3, OUTPUT);
  pinMode(PIN_ENC_A, INPUT_PULLUP);
  pinMode(PIN_ENC_B, INPUT_PULLUP);
  pinMode(PIN_ENC_SW, INPUT_PULLUP);
  pinMode(PIN_INA_ALERT, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_INA_ALERT), onInaAlert, FALLING);

  applyPdProfile(0); // Safe 5V default on boot
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);

  // INA226: 16x average, 1.1ms VBUS/shunt conversion, continuous shunt+bus
  inaWrite16(0x00, 0x4527);
  // Alert limit on Shunt Over-Voltage: 3.0A * 10mOhm = 30mV -> 30mV / 2.5uV = 12000 (0x2EE0)
  inaWrite16(0x07, 12000);
  inaWrite16(0x06, 0x8000); // SOL enable

  display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  g_last_ms = millis();
}

void loop() {
  // Handle simple serial commands: V5, V9, V12, V15, V20, ON, OFF, RST
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    cmd.toUpperCase();
    if (cmd == "ON") setOutput(true);
    else if (cmd == "OFF") setOutput(false);
    else if (cmd == "RST") { g_ocp_tripped = false; g_energy_mwh = 0.0; }
    else if (cmd.startsWith("V")) {
      int v = cmd.substring(1).toInt();
      for (size_t i = 0; i < NUM_PROFILES; ++i) {
        if (PD_PROFILES[i].volts == v) {
          g_profile_idx = i;
          applyPdProfile(i);
          break;
        }
      }
    }
  }

  uint32_t now = millis();
  if (now - g_last_ms >= 200) {
    float dt_h = (now - g_last_ms) / 3600000.0f;
    g_last_ms = now;

    float vbus_v = inaRead16(0x02) * 0.00125f;
    int16_t raw_shunt = (int16_t)inaRead16(0x01);
    float current_a = (raw_shunt * 2.5e-6f) / SHUNT_OHMS;
    if (current_a < 0.0f) current_a = 0.0f;
    float power_w = vbus_v * current_a;

    if (current_a > OCP_LIMIT_A) {
      setOutput(false);
      g_ocp_tripped = true;
    }
    if (g_output_on) {
      g_energy_mwh += (double)(power_w * 1000.0f * dt_h);
    }

    // JSON-line telemetry for openpulse_logger.py
    Serial.printf(
      "{\"ms\":%lu,\"set_v\":%u,\"v\":%.3f,\"a\":%.4f,\"w\":%.3f,\"mwh\":%.2f,\"out\":%d,\"ocp\":%d}\n",
      (unsigned long)now, PD_PROFILES[g_profile_idx].volts, vbus_v, current_a, power_w,
      g_energy_mwh, g_output_on ? 1 : 0, g_ocp_tripped ? 1 : 0
    );

    display.clearDisplay();
    display.setTextSize(1);
    display.setCursor(0, 0);
    display.printf("PD %2uV  %s", PD_PROFILES[g_profile_idx].volts,
                   g_ocp_tripped ? "OCP!" : (g_output_on ? "OUT ON" : "OFF"));
    display.setTextSize(2);
    display.setCursor(0, 16);
    display.printf("%5.2fV", vbus_v);
    display.setCursor(0, 36);
    display.printf("%5.3fA", current_a);
    display.setTextSize(1);
    display.setCursor(0, 56);
    display.printf("%.2fW  %.1fmWh", power_w, g_energy_mwh);
    display.display();
  }
}
