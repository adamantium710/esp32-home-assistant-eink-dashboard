#include <Arduino.h>
#include <HTTPClient.h>
#include <SPI.h>
#include <WiFi.h>

#include <GxEPD2_BW.h>

#include "config.h"
#include "frame_protocol.h"

namespace {

EinkDisplay display(GxEPD2_420_GDEY042T81(EPD_CS_PIN, EPD_DC_PIN, EPD_RST_PIN,
                                          EPD_BUSY_PIN));
uint8_t frame_payload[frame_protocol::PAYLOAD_LENGTH];
String last_etag;
uint32_t last_refresh_ms = 0;
uint32_t poll_interval_ms = FRAME_POLL_INTERVAL_MS;
bool has_refreshed = false;

bool read_exact(WiFiClient& stream, uint8_t* target, size_t length) {
  size_t received = 0;
  const uint32_t deadline = millis() + 20000UL;
  while (received < length && millis() < deadline) {
    const size_t available = stream.available();
    if (available == 0) {
      delay(10);
      continue;
    }
    const size_t requested = min(available, length - received);
    const int count = stream.read(target + received, requested);
    if (count <= 0) return false;
    received += static_cast<size_t>(count);
  }
  return received == length;
}

void display_test_pattern() {
  display.setFullWindow();
  display.firstPage();
  do {
    display.fillScreen(GxEPD_WHITE);
    display.fillRect(0, 0, DISPLAY_WIDTH / 2, DISPLAY_HEIGHT / 2, GxEPD_BLACK);
    display.fillRect(DISPLAY_WIDTH / 2, DISPLAY_HEIGHT / 2, DISPLAY_WIDTH / 2,
                     DISPLAY_HEIGHT / 2, GxEPD_BLACK);
    display.drawRect(2, 2, DISPLAY_WIDTH - 4, DISPLAY_HEIGHT - 4, GxEPD_BLACK);
    display.setTextColor(GxEPD_BLACK);
    display.setTextSize(2);
    display.setCursor(18, 218);
    display.print("EINK TEST");
    display.setTextSize(1);
    display.setCursor(18, 242);
    display.print("400 x 300 / SPI");
  } while (display.nextPage());
  display.hibernate();
}

void connect_wifi() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("Connecting to Wi-Fi: %s\n", WIFI_SSID);
  uint8_t attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 30) {
    delay(500);
    Serial.print('.');
    ++attempts;
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("Wi-Fi connected: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("Wi-Fi connection failed");
  }
}

bool refresh_from_renderer() {
  if (has_refreshed && millis() - last_refresh_ms < FRAME_MIN_REFRESH_INTERVAL_MS) {
    Serial.println("Refresh suppressed by minimum interval");
    return false;
  }

  HTTPClient http;
  const String endpoint = String(RENDERER_URL) + "/v1/devices/" + DEVICE_ID + "/frame";
  if (!http.begin(endpoint)) {
    Serial.println("Could not initialize renderer request");
    return false;
  }
  http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);
  if (last_etag.length() > 0) http.addHeader("If-None-Match", last_etag);
  const char* response_headers[] = {"ETag", "X-Refresh-Interval-Seconds"};
  http.collectHeaders(response_headers, 2);

  const int status = http.GET();
  if (status == HTTP_CODE_NOT_MODIFIED) {
    const long seconds = http.header("X-Refresh-Interval-Seconds").toInt();
    if (seconds >= 60 && seconds <= 86400) {
      poll_interval_ms = static_cast<uint32_t>(seconds) * 1000UL;
      Serial.printf("Poll interval: %ld seconds\n", seconds);
    }
    Serial.println("Frame unchanged");
    http.end();
    return true;
  }
  if (status != HTTP_CODE_OK) {
    Serial.printf("Renderer HTTP status: %d\n", status);
    http.end();
    return false;
  }

  WiFiClient* stream = http.getStreamPtr();
  uint8_t header_bytes[frame_protocol::HEADER_LENGTH];
  if (!read_exact(*stream, header_bytes, sizeof(header_bytes))) {
    Serial.println("Incomplete frame header");
    http.end();
    return false;
  }

  frame_protocol::Header header{};
  if (!frame_protocol::parse_header(header_bytes, sizeof(header_bytes), header)) {
    Serial.println("Invalid frame header");
    http.end();
    return false;
  }
  if (!read_exact(*stream, frame_payload, frame_protocol::PAYLOAD_LENGTH)) {
    Serial.println("Incomplete frame payload");
    http.end();
    return false;
  }
  if (!frame_protocol::validate_payload(header, frame_payload,
                                         frame_protocol::PAYLOAD_LENGTH)) {
    Serial.println("Frame CRC mismatch");
    http.end();
    return false;
  }

  const String new_etag = http.header("ETag");
  const long seconds = http.header("X-Refresh-Interval-Seconds").toInt();
  if (seconds >= 60 && seconds <= 86400) {
    poll_interval_ms = static_cast<uint32_t>(seconds) * 1000UL;
    Serial.printf("Poll interval: %ld seconds\n", seconds);
  }
  http.end();

  display.setFullWindow();
  display.firstPage();
  do {
    display.fillScreen(GxEPD_WHITE);
    display.drawBitmap(0, 0, frame_payload, DISPLAY_WIDTH, DISPLAY_HEIGHT, GxEPD_BLACK);
  } while (display.nextPage());
  display.hibernate();
  last_refresh_ms = millis();
  has_refreshed = true;
  if (new_etag.length() > 0) last_etag = new_etag;
  Serial.printf("Displayed frame sequence %lu\n", static_cast<unsigned long>(header.sequence));
  return true;
}

}  // namespace

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("Home Assistant e-paper display starting");
  SPI.begin(EPD_SCK_PIN, -1, EPD_MOSI_PIN, EPD_CS_PIN);
  display.init(115200, true, 2, false);
  display.setRotation(0);
#if DISPLAY_TEST_PATTERN
  display_test_pattern();
  Serial.println("Display test pattern complete");
#endif
  connect_wifi();
}

void loop() {
  connect_wifi();
  if (WiFi.status() == WL_CONNECTED) refresh_from_renderer();
  delay(poll_interval_ms);
}
