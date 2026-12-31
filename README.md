# OpenPulse-PD — USB-C PD 3.0 & INA226 Programmable Bench Power Logger

> **Do not fabricate rev 1.0.** A pin-by-pin review on 31 Dec 2026 found that the TPS54302 (U2) pin order does not match the datasheet, the ESP32-C3-MINI-1 (U4) and USB-C (J1) footprints do not match the real parts, and the schematic netlist ties the current-sense output to GND. ERC and DRC pass because the symbols and footprints share the same wrong numbering. A corrected revision is in progress.

Open-source hardware (`CERN-OHL-S v2`) + open-source firmware (`MIT`) programmable bench power supply and 16-bit current/power logger built around **ESP32-C3**, **CH224K** (USB-C PD 3.0 sink), **TPS54302** (28V→3.3V synchronous buck), and **INA226** (10 mΩ Kelvin shunt).

## Repository Structure
- `docs/ARCHITECTURE_AND_BOM.md` — System block diagram, thermal/DFM rationale, and design specs.
- `hardware/BOM_LCSC.csv` — Verified LCSC part numbers for PCBWay/JLCPCB assembly.
- `hardware/` — KiCad 10 project (`64.0 × 40.0 mm`, 2-layer 1 oz PCBWay standard DFM, 4× M3 mounting holes).
- `mechanical/` — Parametric FreeCAD 1.1 3D enclosure (`build_enclosure.py`, `OpenPulse-PD_Bottom.step/.stl`, `OpenPulse-PD_Top.step/.stl`, `OpenPulse-PD_Assembly.step`, `fit_report.json` with `0.0 mm³` collision).
- `firmware/` — PlatformIO ESP32-C3 firmware (`main.cpp`: CH224K 5V–20V PD profile control, INA226 16-bit telemetry, hardware ALERT OCP cutoff, SSD1306 OLED UI, JSON-line USB-Serial protocol).
- `software/openpulse_logger.py` — Cross-platform Python telemetry logger & CSV exporter (`--simulate` supported offline).

## Validation Status
- **Mechanical 3D Fit:** Verified via FreeCAD 1.1 boolean interference check (`fit_report.json`: `0.0 mm³` collision, `2.0 mm` walls, M3 heat-set insert bosses `Ø4.0 × 5.5 mm`).
- **KiCad 10 Board Outline & DFM:** Verified via `kicad-cli pcb drc`.
- **Bench Hardware Testing:** Pending physical PCB fabrication and thermal load test (not yet bench-tested on soldered hardware).
