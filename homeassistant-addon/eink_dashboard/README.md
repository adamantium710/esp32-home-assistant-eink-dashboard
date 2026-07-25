---
type: Deployment Guide
title: Home Assistant Add-on Deployment
description: Install the e-paper dashboard renderer and layout editor as a persistent Home Assistant add-on.
tags: [home-assistant, addon, deployment]
---

# Home Assistant Add-on Deployment

This directory is a local Home Assistant app (formerly called an add-on).
Install the official SSH or Samba app, copy this directory to
`/addons/eink_dashboard`, then reload local apps and install **E-paper Dashboard**.

By default the app uses Home Assistant's internal Supervisor API at
`http://supervisor/core` and its injected `SUPERVISOR_TOKEN`; no long-lived
Home Assistant token is needed. Set `ha_url` and `ha_token` only when using a
direct Home Assistant URL instead. Set the same `device_id` and
`device_token` in the ESP32 firmware. The app persists editor changes in its
`/data` directory. Open it from the app page through ingress, or use port 8080
from the LAN for the ESP32 endpoint.

If root Home Assistant OS access is needed for host-level debugging, the
developer SSH path uses an authorized key and Dropbear on port 22222. That is
separate from normal local-app deployment and is not required here.

The editor discovers every entity returned by Home Assistant `/api/states`, so
entities supplied by integrations and add-ons can be used without a renderer
code change. It also shows the saved and draft layouts, current service/device
status, next planned refresh, and controls for manual refresh and the persistent
refresh window.

The full designer supports draggable and ordered text, entity, weather,
presence, alert, clock, divider, shape, and image layers. Typography includes
DejaVu Sans, Sans Condensed, Serif, and Mono plus Noto Sans, Serif, Mono, and
Serif Display fonts, sizes from 6 to 180 pixels, bold/italic styles, alignment,
padding, borders, and inversion. Uploaded PNG,
JPEG, WebP, or GIF images up to 1.5 MB can be contained, cropped, or stretched
and rendered with threshold or dithered one-bit conversion.

Built-in vector icons cover Home Assistant weather conditions, temperature,
humidity, people, doors, alerts, status, home, and time. They can be added as
standalone layers or selected automatically for entity cards. Card styles
include rounded outlines, underlines, accent bars, and solid-black panels.
