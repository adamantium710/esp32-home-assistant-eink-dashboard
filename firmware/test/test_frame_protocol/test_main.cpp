#include <unity.h>

#include "frame_protocol.h"

void setUp() {}
void tearDown() {}

void test_valid_header() {
  uint8_t header[frame_protocol::HEADER_LENGTH] = {
      'E', 'P', 'D', '1', 1, 1, 0x90, 0x01, 0x2C, 0x01,
      0x98, 0x3A, 0x00, 0x00, 7, 0, 0, 0, 0, 0, 0, 0};
  frame_protocol::Header parsed{};
  TEST_ASSERT_TRUE(frame_protocol::parse_header(header, sizeof(header), parsed));
  TEST_ASSERT_EQUAL_UINT32(7, parsed.sequence);
}

void test_invalid_magic() {
  uint8_t header[frame_protocol::HEADER_LENGTH] = {
      'B', 'A', 'D', '!', 1, 1, 0x90, 0x01, 0x2C, 0x01,
      0x98, 0x3A, 0x00, 0x00, 0, 0, 0, 0, 0, 0, 0, 0};
  frame_protocol::Header parsed{};
  TEST_ASSERT_FALSE(frame_protocol::parse_header(header, sizeof(header), parsed));
}

void test_invalid_header_fields() {
  uint8_t header[frame_protocol::HEADER_LENGTH] = {
      'E', 'P', 'D', '1', 1, 1, 0x90, 0x01, 0x2C, 0x01,
      0x98, 0x3A, 0x00, 0x00, 0, 0, 0, 0, 0, 0, 0, 0};
  frame_protocol::Header parsed{};

  header[4] = 2;
  TEST_ASSERT_FALSE(frame_protocol::parse_header(header, sizeof(header), parsed));
  header[4] = 1;
  header[5] = 2;
  TEST_ASSERT_FALSE(frame_protocol::parse_header(header, sizeof(header), parsed));
  header[5] = 1;
  header[6] = 0;
  TEST_ASSERT_FALSE(frame_protocol::parse_header(header, sizeof(header), parsed));
  header[6] = 0x90;
  header[10] = 0;
  TEST_ASSERT_FALSE(frame_protocol::parse_header(header, sizeof(header), parsed));
}

void test_short_and_null_headers() {
  uint8_t header[frame_protocol::HEADER_LENGTH] = {};
  frame_protocol::Header parsed{};
  TEST_ASSERT_FALSE(frame_protocol::parse_header(header, sizeof(header) - 1, parsed));
  TEST_ASSERT_FALSE(frame_protocol::parse_header(nullptr, 0, parsed));
}

void test_payload_validation() {
  uint8_t payload[frame_protocol::PAYLOAD_LENGTH] = {};
  uint8_t header_bytes[frame_protocol::HEADER_LENGTH] = {
      'E', 'P', 'D', '1', 1, 1, 0x90, 0x01, 0x2C, 0x01,
      0x98, 0x3A, 0x00, 0x00, 7, 0, 0, 0, 0, 0, 0, 0};
  const uint32_t expected_crc = frame_protocol::crc32(payload, sizeof(payload));
  header_bytes[18] = static_cast<uint8_t>(expected_crc);
  header_bytes[19] = static_cast<uint8_t>(expected_crc >> 8);
  header_bytes[20] = static_cast<uint8_t>(expected_crc >> 16);
  header_bytes[21] = static_cast<uint8_t>(expected_crc >> 24);

  frame_protocol::Header header{};
  TEST_ASSERT_TRUE(frame_protocol::parse_header(header_bytes, sizeof(header_bytes), header));
  TEST_ASSERT_TRUE(frame_protocol::validate_payload(header, payload, sizeof(payload)));

  payload[sizeof(payload) - 1] = 0x01;
  TEST_ASSERT_FALSE(frame_protocol::validate_payload(header, payload, sizeof(payload)));
  TEST_ASSERT_FALSE(frame_protocol::validate_payload(header, payload, sizeof(payload) - 1));
  TEST_ASSERT_FALSE(frame_protocol::validate_payload(header, nullptr, sizeof(payload)));
}

void test_crc_known_vector() {
  const uint8_t data[] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
  TEST_ASSERT_EQUAL_HEX32(0xCBF43926, frame_protocol::crc32(data, sizeof(data)));
}

int run_tests() {
  UNITY_BEGIN();
  RUN_TEST(test_valid_header);
  RUN_TEST(test_invalid_magic);
  RUN_TEST(test_invalid_header_fields);
  RUN_TEST(test_short_and_null_headers);
  RUN_TEST(test_payload_validation);
  RUN_TEST(test_crc_known_vector);
  return UNITY_END();
}

#ifdef ARDUINO
void setup() {
  run_tests();
}

void loop() {}
#else
int main() {
  return run_tests();
}
#endif
