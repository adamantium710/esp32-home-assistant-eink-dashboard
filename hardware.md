---
type: Hardware Reference
title: E-Paper Dashboard Hardware
description: ESP32, Waveshare panel, controller, and wiring reference for the dashboard.
tags: [hardware, esp32, e-paper]
---

# Hardware

Power wiring for the revision 2.2 module: connect the display `VCC` to the
ESP32 board pin labelled `5V` or `VIN` when the board is USB-powered, and
connect display `GND` to an ESP32 `GND` pin. `VCC` is a power connection, not
a GPIO; do not connect it to GPIO3, GPIO5, or any other I/O pin. The module
has onboard level translation, so the SPI/control signals remain connected to
the 3.3 V ESP32 GPIOs listed in the technical design.

- ESP-32 microcontroller connected via USB: https://www.amazon.de/dp/B0DG8JSS7V
- Waveshare 4.2-inch e-Paper Module, 400 × 300 pixels, revision 2.2:
  https://www.amazon.de/-/en/dp/B074NR1SW2

The panel used by this project is black and white only. Firmware and the
renderer deliberately use a one-bit monochrome frame; no red plane,
tri-colour driver, or red-specific configuration is supported.

The current firmware target is the GxEPD2 400 × 300 black/white
GDEY042T81/SSD1683-compatible driver. If the rear marking differs, stop and
confirm the matching driver before continuing.

# Citations

[1] [Waveshare 4.2inch e-Paper Module product page](https://www.waveshare.com/4.2inch-e-Paper-Module.htm)
[2] [Waveshare 4.2inch e-Paper Module Manual](https://www.waveshare.com/wiki/4.2inch_e-Paper_Module_Manual)
[3] [GxEPD2 driver discussion for the current Waveshare 4.2-inch panel](https://forum.arduino.cc/t/esp32-and-waveshare-e-paper-busy-timeout-issue/1321030)
