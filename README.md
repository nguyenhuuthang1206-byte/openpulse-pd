# OpenPulse-PD: USB-C PD bench supply and power logger

A pocket bench supply that takes 5, 9, 12, 15 or 20 V from a USB-C PD charger, measures voltage and current, and switches the output off in hardware when the current limit is crossed.

![OpenPulse-PD rev 1.1, rendered from the design files](docs/img/cover.jpg)

*Rendered from the KiCad and CAD files.*

> **Status:** Rev 1.1 is a checked design, not a tested product. No board has been built yet. Order a small batch first and bring it up with a current-limited supply. Do not build rev 1.0; its pin assignments were wrong.

Project page: https://nguyenhuuthang1206-byte.github.io/openpulse-pd/

## Specification

| Part | Choice | Notes |
|---|---|---|
| Input | USB-C PD, 5/9/12/15/20 V, 3 A design target | CH224A sink controller, controlled over I2C |
| Controller | ESP32-C3-WROOM-02 | USB serial for logging and flashing |
| 3.3 V supply | TPS54302 buck, 6.8 uH, 44 uF | Runs from the negotiated voltage, so no hot linear regulator at 20 V |
| Metering | INA226, 10 mOhm shunt with separate sense traces | 2.5 uV per step, which is 0.25 mA |
| Output switch | AOSP21321 P-channel MOSFET | INA226 ALERT pulls the gate driver low directly, without waiting for firmware |
| User interface | 0.96 in SSD1306 OLED, rotary encoder | Turn to choose, press to apply, hold to switch the output |
| Protection | SMBJ22A surge clamp, USBLC6-2 on USB data | Output stays off until the measured voltage is within 10 % of the request |
| Board | 84 x 48 mm, 2 layers, 1.6 mm, 1 oz | 46 parts, 0.15 mm minimum clearance |
| Case | 89.0 x 53.0 x 20.1 mm, 3D printed | M3 inserts, M3 x 12 screws |

## How it behaves

- The output can only be switched on when the measured voltage matches the requested one.
- Changing the voltage always switches the output off first.
- The alert is latched. It has to be cleared with RST before the output can be used again.
- The 28 V mode of the CH224A is not used. The clamp, MOSFET and capacitors are chosen for 20 V.

## Build

1. Solder the board (all SMD parts are on the top side), then the screw terminal and the encoder.
2. Solder the OLED module on J3 with its spacer, GND to pin 1. Trim the pins.
3. Press four M3 x 6 mm heat-set inserts (4.0 mm hole) into the base.
4. Place the board, close the lid and fit four M3 x 12 screws. Add a 16 mm knob.

Check part availability before ordering. Component substitutions need the same footprint and ratings.

![Exploded view](docs/img/exploded.jpg)

## What was checked

- KiCad 10 electrical rules: 0 errors. Design rules: 0 errors, 0 unconnected, 0 schematic mismatches. The remaining warnings are silkscreen only.
- Every IC pin number and pin name comes from the KiCad library or the datasheet, and was listed from the finished board and read through once more.
- The case was checked against the 3D board with its components: no collisions (119 bodies).
- The firmware compiles with PlatformIO for the module on the board. It has not run on hardware yet.

## Changes from rev 1.0

- TPS54302, ESP32-C3 and USB-C pins now follow the datasheets. In rev 1.0 they did not.
- CH224K with three GPIO lines replaced by CH224A on I2C.
- AO3401A replaced by AOSP21321, which tolerates the gate voltage at 20 V.
- Over-current switch-off no longer depends on an interrupt routine.
- Board grew from 64 x 40 mm to 84 x 48 mm to give the parts and the 3 A copper real room.

## Files

- `hardware/` KiCad 10 project, Gerber and drill zip, BOM with manufacturer part numbers, placement file, STEP
- `firmware/` PlatformIO project
- `mechanical/` Case as STEP and STL, and the FreeCAD script `build_case.py`
- `docs/` Schematic and assembly drawing as PDF
- `software/` PC-side Python tools and tests

## License

Hardware and case: CERN-OHL-S v2. Firmware and software: MIT.
