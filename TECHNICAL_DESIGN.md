---
type: Technical Design
title: Home Assistant E-Paper Dashboard Technical Design
description: Architecture, interfaces, security, hardware, and failure behavior for the dashboard.
tags: [project, architecture, protocol, hardware]
---

# Home Assistant E-Paper Dashboard: Technical Design

## Purpose

This project displays a custom home overview from Home Assistant on a
Waveshare 4.2-inch, 400 × 300 black-and-white e-paper panel driven by an
ESP32. The system is mains-powered, display-only in v1, and refreshes
periodically rather than attempting to reproduce the interactive Lovelace UI.

The repository contains two runtime components:

1. A companion renderer, deployable by Docker Compose or as a Home Assistant add-on on the always-on host.
2. ESP32 firmware that downloads and displays a monochrome bitmap.

The companion service owns the Home Assistant credential. The ESP32 never
contacts Home Assistant directly and never receives the Home Assistant token.
The MCP server is intentionally not part of the unattended device protocol;
it can be added later for entity discovery or administration.

## Hardware

The panel is treated as a one-bit black/white display. The renderer emits no
red plane and the firmware uses the current GDEY042T81/SSD1683 GxEPD2
black/white driver:

```cpp
GxEPD2_BW<GxEPD2_420_GDEY042T81, GxEPD2_420_GDEY042T81::HEIGHT>
```

Verify the controller marking and revision on the physical panel before
flashing. Keep the driver class isolated in `firmware/include/config.h` so a
controller-specific correction does not affect the application protocol.

Default ESP32 DevKit-style wiring:

| Display signal | ESP32 pin |
|---|---:|
| CLK | GPIO18 |
| DIN/MOSI | GPIO23 |
| CS | GPIO5 |
| DC | GPIO17 |
| RST | GPIO16 |
| BUSY | GPIO4 |
| GND | GND |
| VCC | ESP32 `3V3` power pin, never a GPIO |

The display is put into sleep/power-down after each update. V1 uses full
black/white refreshes only and enforces a minimum physical refresh interval
of 180 seconds. The ESP32 checks the renderer for a changed ETag every 10
seconds. Unchanged checks return without touching the panel. The configurable
refresh window defaults to 600 seconds and bounds time-driven renderer updates.

## Companion renderer

The renderer is a Python 3.12 service using FastAPI, `httpx`, Pillow, and
YAML configuration. It exposes port 8080 inside the LAN deployment.

Environment configuration:

```text
HA_URL=http://homeassistant.local:8123
HA_TOKEN=<long-lived Home Assistant token>
DEVICE_ID=home-display
DEVICE_TOKEN=<separate device token>
TIMEZONE=UTC
POLL_INTERVAL_SECONDS=600
CONFIG_PATH=/app/config/dashboard.yaml
DATA_PATH=/app/data
EDITOR_TOKEN=<optional editor-only token>
```

The service requests Home Assistant's `/api/states` endpoint with
`Authorization: Bearer <HA_TOKEN>`. It normalizes `unknown` and `unavailable`
states and renders a cached last-good frame when Home Assistant is down. The
frame cache key contains only entities referenced by the active dashboard
layout, plus a time bucket for the configured poll interval. Therefore an
unrelated entity changing does not refresh the panel, while a visible entity
change does on the next device poll.

The browser editor is served at `/`. It discovers all entities returned by
Home Assistant, previews proposed 400×300 monochrome layouts, and saves the
active configuration through the editor API. It shows the saved layout beside
the draft layout, reports Home Assistant/device status, queues manual
refreshes, shows the next planned device poll, and persists the configurable
refresh window. Saved YAML is written to `DATA_PATH/dashboard.yaml`; the
refresh window is written to `DATA_PATH/settings.yaml`. When `EDITOR_TOKEN` is
set, editor API requests require its Bearer token; Home Assistant ingress can
provide the surrounding access control when it is empty.

Configured layouts are ordered layers. Supported layer types are `text`,
`entity`, `weather`, `presence`, `alert`, `clock`, `divider`, `shape`, and
`image`. Common properties define the pixel bounding box, padding, border,
inversion, visibility, and z-order. Text-capable layers additionally select
font family, size, bold/italic style, and horizontal/vertical alignment.
Uploaded images are data URLs capped at 1.5 MB; the renderer decodes them with
Pillow, applies contain/cover/stretch fitting, and converts them to one-bit
pixels using either Floyd-Steinberg dithering or a configurable threshold.
This keeps preview output identical to the frame sent to the ESP32.

Font size is clamped to 6–180 pixels. The Home Assistant image packages
DejaVu and Noto font files so large display text, condensed headings,
monospaced values, and high-contrast serif headlines render identically in
preview and on the device.

The built-in icon renderer uses Pillow drawing primitives rather than Unicode
emoji or an icon font. Weather conditions map to sun, moon, cloud, rain, snow,
fog, hail, lightning, and wind compositions; entity device classes map to
temperature, humidity, presence, opening, status, and alert symbols. Vector
degree marks are used for Celsius and Fahrenheit values to avoid missing-glyph
boxes on the one-bit display.

The Home Assistant app stores this editable configuration in persistent
`/data`, enables ingress for the editor, and publishes port 8080 for the
ESP32's authenticated frame requests. When installed as an app it defaults to
the Supervisor proxy at `http://supervisor/core` and uses the injected
`SUPERVISOR_TOKEN`; a direct URL and token remain available as overrides.
The editor uses ingress-relative API URLs so discovery, preview, and save work
when opened from the Home Assistant app page. Entities supplied by
integrations and apps are supported because the renderer consumes the standard
`/api/states` entity representation rather than integration-specific APIs.

The initial dashboard has these configurable semantic slots:

```yaml
dashboard:
  title: Home
  weather_entity: weather.home
  indoor_temperature_entity: sensor.example_temperature
  indoor_humidity_entity: sensor.example_humidity
  presence_entities:
    - person.example_person
  alert_entities:
    - binary_sensor.example_front_door
  status_entities: []
```

The layout is deterministic and monochrome:

- Header: title, date/time, and last-update time.
- Indoor conditions: temperature and humidity.
- Outdoor conditions: weather state and temperature.
- Presence: configured people or trackers.
- Attention area: open doors/windows, alarms, and unavailable entities.
- Compact status row: configured lights, locks, or climate entities.

Missing optional entities are omitted. Visual emphasis uses borders, bold
text, inversion, and spacing; it does not use colour.

## Frame protocol

`GET /v1/devices/{device_id}/frame` returns a raw monochrome frame. The
endpoint requires `Authorization: Bearer <DEVICE_TOKEN>` and supports ETags.
An unchanged request with a matching `If-None-Match` returns HTTP 304.

The serialized header is packed, little-endian, and has no compiler padding:

```text
magic:          4 bytes ASCII "EPD1"
version:        uint8, currently 1
format:         uint8, 1 = monochrome 1-bit
width:          uint16, 400
height:         uint16, 300
payload_length: uint32, 15000
sequence:       uint32
crc32:          uint32, payload only
```

The payload is exactly 15,000 bytes: row-major, one bit per pixel, MSB-first.
A set bit is black and a clear bit is white.

The renderer also exposes `GET /healthz`. Health reports service readiness,
configuration status, and whether a cached frame exists, but never includes
credentials.

## Firmware behavior

The firmware:

1. Connects to Wi-Fi with retry/backoff.
2. Requests the frame from the companion service every 10 seconds and sends
   `If-None-Match` after the first successful response.
3. Validates magic, version, format, dimensions, length, and CRC32.
4. Skips the display operation on HTTP 304.
5. Transfers the bitmap to GxEPD2 and performs a full refresh.
6. Sleeps the display controller.
7. Checks again after 10 seconds. A changed frame waits if necessary for the
   three-minute minimum physical refresh interval.

Renderer, Wi-Fi, HTTP, malformed-frame, and e-paper BUSY failures preserve
the existing image. Diagnostics are written to USB serial. No failure path
blanks the panel.

The firmware has a page/event abstraction and reserved GPIO definitions for
future buttons, but v1 contains no physical controls.

## Security

- Home Assistant is accessed only by the companion service.
- `HA_TOKEN` is supplied through an ignored `.env` file or deployment secret.
- The ESP32 uses a separate device token.
- The renderer is intended for the trusted LAN and is not internet-exposed.
- Tokens are excluded from logs, health responses, frame headers, and error
  messages.

## Failure and caching behavior

The renderer stores the latest successful frame and ETag under `/app/data`.
If Home Assistant is unavailable, the cached frame remains available. If no
cached frame exists, the service returns a diagnostic frame explaining that
Home Assistant data is not yet available.

The ESP32 retains its existing e-paper image on every failed request or
validation error. Only a fully validated frame can trigger a refresh.

## Verification

Host-side tests cover deterministic rendering, frame serialization, CRC,
authentication, ETags, malformed frames, and cached fallback. Firmware tests
cover the pure C++ frame parser. Physical acceptance requires a black/white
test pattern, correct orientation, successful BUSY completion, display sleep,
and recovery from renderer/Wi-Fi outage.

# Citations

[1] [Waveshare 4.2inch e-Paper Module product page](https://www.waveshare.com/4.2inch-e-Paper-Module.htm)
[2] [Waveshare 4.2inch e-Paper Module Manual](https://www.waveshare.com/wiki/4.2inch_e-Paper_Module_Manual)
[3] [GxEPD2 driver discussion for the current Waveshare 4.2-inch panel](https://forum.arduino.cc/t/esp32-and-waveshare-e-paper-busy-timeout-issue/1321030)
