# OpenPulse-PD — USB-C PD 3.0 & INA226 Programmable Bench Power Logger

100% open-source hardware design (CERN-OHL-S v2 / MIT firmware) engineered for electronics engineers, makers, and field debugging. Turns any standard USB-C PD charger into a compact, programmable **5V / 9V / 12V / 15V / 20V (up to 3A continuous)** bench power supply with **16-bit real-time voltage/current/power telemetry** over OLED and USB-Serial.

---

## 1. System Block Diagram

```
                     +-------------------------------------------------------+
                     |            OpenPulse-PD (64.0 x 40.0 mm)              |
                     |                                                       |
 [USB-C PD 3.0] ---->| J1 (16-pin USB-C) --+--> D1 (SMBJ24A TVS)             |
  5V-20V / 3A        |   CC1, CC2          |--> U1 (CH224K PD Sink)          |
                     |   D+, D-            |--> D2 (USBLC6-2SC6 ESD)         |
                     |                     |                                 |
                     |                     +--> U2 (TPS54302 28V->3.3V Buck) |
                     |                     |       +--> 3V3 Logic Rail       |
                     |                     |                                 |
                     |                     +--> R_SHUNT (10 mOhm 1% 2512)    |
                     |                             |                         |
                     |                             +--> U3 (INA226 16-bit)   |
                     |                             |      I2C + ALERT_N      |
                     |                             v                         |
                     |                        Q1 (AO3401A High-Side FET)     |
                     |                             |                         |
                     |                             v                         |
                     |                     J2 (5.08mm 2-Pin Output Terminal) |
                     |                                                       |
                     |  U4 (ESP32-C3-MINI-1-N4) <--- USB D+/D- (GPIO18/19)   |
                     |   |-- GPIO4/5/6  ---> CH224K CFG1/CFG2/CFG3           |
                     |   |-- GPIO8/9    ---> I2C (INA226 + 0.96" OLED J3)    |
                     |   |-- GPIO2/3/10 ---> EC11 Rotary Encoder + Push SW   |
                     |   |-- GPIO7      ---> Load Switch Gate Enable (OCP)   |
                     |   +-- GPIO1      <--- INA226 ALERT_N (Hardware OCP)   |
                     +-------------------------------------------------------+
```

---

## 2. Key Engineering Decisions (DFM & Electrical Safety)

1. **Wide-Input Synchronous Buck (`TPS54302DDCR`, 4.5V–28V → 3.3V) instead of LDO:**
   - At `VBUS = 20V` and `150 mA` ESP32-C3 + OLED load, a linear 3.3V LDO would dissipate `(20 - 3.3) * 0.15 = 2.5W` and overheat immediately. The `TPS54302` runs at ~88% efficiency (<0.1W dissipation) across the entire 5V–20V USB-C PD range.
2. **True Kelvin Sensing on `INA226` + `10 mΩ 1% 2512` Shunt:**
   - Dedicated differential sense traces routed directly from the inner pads of `R_SHUNT` to `INA226 IN+/IN-` with a `100 nF` differential filter capacitor (`C11`) placed within 2 mm of `U3`.
   - At 3A continuous, shunt dissipation is `I²R = 9 * 0.01 = 0.09 W` (well below 1W rating, <10°C rise).
3. **Hardware-Assisted Over-Current Cutoff:**
   - `INA226 ALERT_N` triggers an ESP32-C3 hardware interrupt (`GPIO1`) that immediately drops `GPIO7` (`OUT_EN`) to cut off high-side MOSFET `Q1`, protecting the device under test (DUT).
4. **ESP32-C3 Antenna Keepout & Strapping Safety:**
   - `ESP32-C3-MINI-1-N4` is placed at the top-right board edge with a full copper keepout zone under its PCB antenna.
   - `GPIO9` (boot strapping) has a 10 kΩ pull-up + dedicated `BOOT` tactile switch; `GPIO8` has a 10 kΩ pull-up (also serves as I2C SDA with 4.7 kΩ pull-up).
5. **PCBWay Standard 2-Layer DFM:**
   - `64.0 × 40.0 mm`, 1.6 mm FR4, 1 oz copper, `0.20 mm` min trace/space, `0.30 / 0.60 mm` vias, `2.5 mm` VBUS/VOUT/GND power tracks (`>3A` IPC-2152 at 10°C rise), 4× M3 mounting holes (`Ø3.2 mm` drill) at `(4, 4)`, `(60, 4)`, `(4, 36)`, `(60, 36)`.

---

## 3. Verified LCSC Bill of Materials (Standard In-Stock Parts)

See [BOM_LCSC.csv](../hardware/BOM_LCSC.csv) for machine-readable PCBWay/JLCPCB assembly export.
- **Estimated PCB (5 pcs, PCBWay):** \$5.00
- **Estimated Components (qty 1):** ~\$8.40 (ESP32-C3-MINI-1 ~\$2.10, CH224K ~\$0.22, TPS54302 ~\$0.45, INA226 ~\$1.15, OLED module ~\$1.80, connectors/passives ~\$2.68)
- **Enclosure:** 3D-printed PLA/PETG (`~22 g`, ~\$0.50 filament) + 4× M3×6 mm heat-set brass inserts + 4× M3×8 mm SHCS screws.

*Note: Design files are verified by KiCad 10 ERC/DRC and FreeCAD 1.1 dimensional/clearance checks; physical prototype soldering & thermal load testing are listed as the next validation milestone prior to claiming hardware bench verification.*
