---
type: Project Guide
title: ESP-32 Home Assistant E-Paper Dashboard
description: Build and operate a customizable Home Assistant dashboard on an ESP-32 and 4.2-inch e-paper display.
tags: [home-assistant, esp32, e-paper, waveshare, dashboard]
---

# ESP-32 Home Assistant E-Paper Dashboard

A customizable, low-power Home Assistant dashboard for an ESP32 and a
Waveshare 4.2-inch 400×300 black-and-white e-paper display.

The project includes:

- A visual browser editor for arranging dashboard content.
- Live Home Assistant entities, weather, presence, alerts, clocks, text,
  shapes, uploaded images, and monochrome vector icons.
- Multiple fonts, sizes up to 180 pixels, card styles, alignment, inversion,
  borders, padding, image fitting, thresholding, and dithering.
- Change-aware refreshes: the display requests a new frame when visible values
  change, with a configurable fallback refresh interval.
- A Home Assistant app for running the renderer continuously on Home Assistant
  OS.
- ESP32 firmware with authenticated frame downloads, ETag caching, CRC
  validation, and safe refresh behavior.

The renderer converts the selected layout into a one-bit 400×300 frame. The
ESP32 downloads that frame over the local network and updates the e-paper
panel. Home Assistant credentials remain on the renderer and are never stored
on the ESP32.

## Hardware

- An ESP32 development board supported by PlatformIO's `esp32dev` environment.
- A Waveshare 4.2-inch 400×300 black-and-white e-paper display compatible with
  the GxEPD2 `GxEPD2_420` driver.
- Dupont wires and a suitable USB cable.
- A Home Assistant installation reachable from the renderer.

Read [hardware.md](hardware.md) before connecting the display. Confirm the
controller revision and wiring for your own board. The display must be powered
from `3V3`, not from a GPIO pin.

## How it fits together

```text
Home Assistant
      │ entity states
      ▼
Renderer and visual editor ── 400×300 monochrome frame ──► ESP32 ──► e-paper
```

The recommended setup runs the renderer as a local Home Assistant app. A
standalone Docker setup is also available for Home Assistant installations
that cannot run local apps.

## Recommended installation: Home Assistant OS

### 1. Install the local app

Copy the complete [`homeassistant-addon/eink_dashboard`](homeassistant-addon/eink_dashboard/)
directory to:

```text
/addons/eink_dashboard
```

You can copy it with the official Home Assistant **Terminal & SSH** app, the
official **Samba share** app, or another method that gives access to the
`/addons` directory.

In Home Assistant:

1. Open **Settings → Apps**.
2. Open the app store menu and select **Check for updates** or reload local
   apps.
3. Select **E-paper Dashboard** under **Local apps**.
4. Install it.
5. Set a strong `device_token` in the app configuration.
6. Start the app and enable **Start on boot** and **Watchdog**.
7. Select **Open Web UI** to open the dashboard designer.

By default, the app uses Home Assistant's Supervisor API and its injected
`SUPERVISOR_TOKEN`; a separate long-lived Home Assistant token is not required.
Port `8080` is exposed to the local network so the ESP32 can retrieve frames.

### 2. Configure and flash the ESP32

Install [PlatformIO](https://platformio.org/), then copy the firmware secrets
template:

```powershell
Copy-Item firmware/include/secrets.h.example firmware/include/secrets.h
```

Edit `firmware/include/secrets.h`:

```cpp
#define WIFI_SSID "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"
#define RENDERER_URL "http://homeassistant.local:8080"
#define DEVICE_ID "home-display"
#define DEVICE_TOKEN "the-same-device-token-used-in-home-assistant"
```

If `homeassistant.local` does not resolve on your network, use the Home
Assistant machine's local IP address instead.

Connect the ESP32 by USB, then build and upload:

```powershell
pio run -d firmware -e esp32dev -t upload
pio device monitor -d firmware
```

### 3. Design the dashboard

Open the E-paper Dashboard web UI from Home Assistant. The editor lets you:

- Add text, entity, weather, presence, alert, clock, divider, shape, image, and
  icon layers.
- Drag, resize, reorder, duplicate, hide, and style layers.
- Search the entities available in your Home Assistant installation.
- Compare the saved display layout with the current draft.
- Publish a layout, request a manual refresh, inspect device status, and change
  the fallback refresh interval.

The ESP32 should download the published frame on its next request. A visible
entity-state change invalidates the frame immediately; the ESP32's request
interval determines how quickly that change reaches the physical display.

## Alternative installation: Docker

Use this method when the renderer will run on another computer, NAS, or Docker
host.

1. Copy the example environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Edit `.env` and set:

   - `HA_URL` to your Home Assistant URL.
   - `HA_TOKEN` to a Home Assistant long-lived access token.
   - `DEVICE_TOKEN` to a separate random token used only by the ESP32.
   - `TIMEZONE` to an IANA time-zone name such as `Europe/London`.

3. Start the service:

   ```powershell
   docker compose up -d --build
   ```

4. Open `http://localhost:8080/` and configure the ESP32's `RENDERER_URL` with
   the Docker host's LAN address.

Health information is available at `http://localhost:8080/healthz`.

## Security and private configuration

Never commit real credentials or runtime layouts. These paths are ignored:

- `.env`
- `firmware/include/secrets.h`
- Any `data/` directory
- Screenshots, build output, deployment archives, and dependencies

Use different values for the Home Assistant access token and `DEVICE_TOKEN`.
Set `EDITOR_TOKEN` when the standalone editor is reachable outside a trusted
Home Assistant ingress or local network. Do not expose port `8080` directly to
the internet.

## Development and tests

Install the Python dependencies:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest renderer/tests
```

Run the native firmware protocol tests:

```powershell
pio test -d firmware -e native
```

The native test environment requires host `gcc` and `g++` commands. On
Windows, the MSYS2 UCRT64 GCC toolchain can provide them.

## Troubleshooting

- **The ESP32 cannot connect:** check Wi-Fi credentials, the renderer URL, and
  whether port `8080` is reachable from the ESP32's network.
- **The renderer returns unauthorized:** the `DEVICE_TOKEN` in
  `firmware/include/secrets.h` must exactly match the renderer/app setting.
- **The display does not update:** check the app status and last device request
  in the editor, then use **Manual refresh** and inspect the serial monitor.
- **An entity is unavailable:** confirm its entity ID in Home Assistant and
  select it again in the editor.
- **The panel stays blank:** disconnect power and re-check the exact display
  revision, 3.3 V power, and wiring in [hardware.md](hardware.md).

## Project status

This project is published as-is and is not actively maintained. It may still be
useful as a complete working project, a reference implementation, or a starting
point for your own dashboard. Bug reports, forks, adaptations, and community
improvements are welcome, but responses, fixes, new features, and compatibility
updates are not guaranteed.

## Documentation

- [Technical design](TECHNICAL_DESIGN.md) — architecture, API, frame protocol,
  refresh behavior, and security model.
- [Hardware notes](hardware.md) — display selection and wiring.

## License

Licensed under the [MIT License](LICENSE). You may use, copy, modify,
distribute, and fork the project under the terms of that license.
