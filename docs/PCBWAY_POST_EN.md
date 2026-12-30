# OpenPulse-PD: USB-C PD 3.0 (5–20V / 3A) Programmable Bench Power & 16-Bit INA226 Logger

## Overview
**OpenPulse-PD** turns any standard USB-C Power Delivery wall adapter into a pocket-sized, programmable **5V / 9V / 12V / 15V / 20V (up to 3A continuous)** bench power supply with **16-bit real-time voltage, current, power, and energy (mWh) telemetry** on both an onboard 0.96" OLED display and a JSON-line USB-Serial interface.

Unlike bare trigger boards that expose raw VBUS with no metering or over-current protection, OpenPulse-PD integrates a wide-input synchronous buck converter, a Kelvin-sensed 10 mΩ current shunt, hardware-triggered MOSFET cutoff, and a parametric 3D-printable enclosure with M3 heat-set brass inserts—all on a compact **64.0 × 40.0 mm 2-layer PCB** designed for standard PCBWay 1 oz manufacturing.

## Key Technical Highlights
- **Programmable USB-C PD 3.0 Sink (`CH224K`):** ESP32-C3 drives `CFG1/CFG2/CFG3` to negotiate 5V, 9V, 12V, 15V, or 20V safely via the rotary encoder or USB-Serial commands (`V5`, `V9`, `V12`, `V15`, `V20`, `ON`, `OFF`, `RST`).
- **Proper 20V Logic Power (`TPS54302DDCR`):** Uses a 4.5V–28V synchronous buck converter for the 3.3V logic rail (~88% efficiency, <0.1W loss at 20V) instead of a linear LDO that would overheat above 12V.
- **16-Bit Precision Metering & Fast OCP (`INA226` + `10 mΩ 1% 2512`):** 1.25 mV bus resolution and 0.125 mA current resolution (`0.09 W` shunt loss at 3A). Hardware `ALERT_N` triggers an ESP32-C3 interrupt to open the `AO3401A` high-side MOSFET immediately on over-current.
- **DFM-Ready 2-Layer Layout:** `64.0 × 40.0 mm`, 1.6 mm FR4, 1 oz copper, `0.20 mm` min trace/space, `0.30 / 0.60 mm` vias, dedicated ESP32-C3 antenna keepout zone clear of mounting hardware, 4× M3 mounting holes.
- **Zero-Collision Parametric 3D Enclosure (FreeCAD 1.1):** `69.0 × 45.0 × 22.6 mm` two-piece shell with `2.0 mm` walls, 4× M3 heat-set brass insert bosses (`Ø4.0 × 5.5 mm`), `+0.5 mm` PCB XY clearance, and verified `0.0 mm³` boolean interference across Bottom, Top, and PCB.

## Mechanical Assembly (BOM & Fasteners)
1. Press **4× M3 × 6 mm** brass heat-set inserts into the bottom shell standoffs.
2. Seat the `64 × 40 mm` PCB onto the `4.5 mm` shoulder stops (USB-C receptacle aligned to West slot, 5.08 mm screw terminal aligned to East slot).
3. Close the top lid (0.96" OLED window + Ø7.8 mm EC11 encoder shaft) and secure with **4× M3 × 8 mm** socket-head cap screws.

## Firmware & PC Logger
- **Firmware (`firmware/src/main.cpp`):** PlatformIO / Arduino-ESP32C3 project driving CH224K, INA226, hardware OCP interrupt, SSD1306 OLED, and 5 Hz JSON-line USB-Serial telemetry.
- **PC Logger (`software/openpulse_logger.py`):** Lightweight Python logger with CSV export and offline `--simulate` verification mode.

## Current Validation Status
- **Verified:** KiCad 10 board outline & DFM rules (`kicad-cli pcb drc`: 0 errors), FreeCAD 1.1 boolean collision check (`fit_report.json`: `0.0 mm³` interference), LCSC BOM availability check, and Python telemetry logger unit tests.
- **Next Milestone:** Physical PCB fabrication, SMD assembly, and 20V/3A thermal load bench testing (not yet bench-tested on soldered hardware).

## License
- Hardware & 3D CAD: **CERN-OHL-S v2**
- Firmware & Python Software: **MIT**
