#pragma once

#include <Arduino.h>
#include <GxEPD2_BW.h>

#if __has_include("secrets.h")
#include "secrets.h"
#else
#define WIFI_SSID "replace-with-wifi-ssid"
#define WIFI_PASSWORD "replace-with-wifi-password"
#define RENDERER_URL "http://homeassistant.local:8080"
#define DEVICE_ID "home-display"
#define DEVICE_TOKEN "replace-with-device-token"
#endif

#ifndef DISPLAY_TEST_PATTERN
#define DISPLAY_TEST_PATTERN 0
#endif

// Waveshare 4.2-inch revision 2.2 uses the current GDEY042T81 / SSD1683
// controller family. The older GxEPD2_420 (GDEW042T2 / UC8176) driver can
// complete with a zero-duration BUSY wait and leave this panel blank.
using EinkDisplay = GxEPD2_BW<GxEPD2_420_GDEY042T81,
                               GxEPD2_420_GDEY042T81::HEIGHT>;

constexpr int EPD_CS_PIN = 5;
constexpr int EPD_DC_PIN = 17;
constexpr int EPD_RST_PIN = 16;
constexpr int EPD_BUSY_PIN = 4;
constexpr int EPD_SCK_PIN = 18;
constexpr int EPD_MOSI_PIN = 23;

constexpr uint16_t DISPLAY_WIDTH = 400;
constexpr uint16_t DISPLAY_HEIGHT = 300;
constexpr size_t FRAME_PAYLOAD_LENGTH = DISPLAY_WIDTH * DISPLAY_HEIGHT / 8;
// Check the renderer frequently. ETags keep unchanged checks lightweight and
// the separate physical refresh guard protects the e-paper panel.
constexpr uint32_t FRAME_SERVER_CHECK_INTERVAL_MS = 10000UL;
constexpr uint32_t FRAME_MIN_REFRESH_INTERVAL_MS = 180000UL;
