#pragma once

#include <stddef.h>
#include <stdint.h>

namespace frame_protocol {

constexpr uint8_t VERSION = 1;
constexpr uint8_t FORMAT_MONOCHROME = 1;
constexpr uint16_t WIDTH = 400;
constexpr uint16_t HEIGHT = 300;
constexpr uint32_t PAYLOAD_LENGTH = WIDTH * HEIGHT / 8;
constexpr size_t HEADER_LENGTH = 22;

struct Header {
  uint8_t version;
  uint8_t format;
  uint16_t width;
  uint16_t height;
  uint32_t payload_length;
  uint32_t sequence;
  uint32_t crc32;
};

inline uint16_t read_u16_le(const uint8_t* data) {
  return static_cast<uint16_t>(data[0]) |
         (static_cast<uint16_t>(data[1]) << 8);
}

inline uint32_t read_u32_le(const uint8_t* data) {
  return static_cast<uint32_t>(data[0]) |
         (static_cast<uint32_t>(data[1]) << 8) |
         (static_cast<uint32_t>(data[2]) << 16) |
         (static_cast<uint32_t>(data[3]) << 24);
}

inline uint32_t crc32(const uint8_t* data, size_t length) {
  if (data == nullptr && length != 0) return 0;
  uint32_t crc = 0xFFFFFFFFUL;
  for (size_t i = 0; i < length; ++i) {
    crc ^= data[i];
    for (uint8_t bit = 0; bit < 8; ++bit) {
      crc = (crc >> 1) ^ (0xEDB88320UL & (-(static_cast<int32_t>(crc) & 1)));
    }
  }
  return ~crc;
}

inline bool parse_header(const uint8_t* data, size_t length, Header& header) {
  if (data == nullptr || length < HEADER_LENGTH) return false;
  if (data[0] != 'E' || data[1] != 'P' || data[2] != 'D' || data[3] != '1') return false;
  header.version = data[4];
  header.format = data[5];
  header.width = read_u16_le(data + 6);
  header.height = read_u16_le(data + 8);
  header.payload_length = read_u32_le(data + 10);
  header.sequence = read_u32_le(data + 14);
  header.crc32 = read_u32_le(data + 18);
  return header.version == VERSION &&
         header.format == FORMAT_MONOCHROME &&
         header.width == WIDTH &&
          header.height == HEIGHT &&
          header.payload_length == PAYLOAD_LENGTH;
}

inline bool validate_payload(const Header& header, const uint8_t* payload,
                             size_t length) {
  return payload != nullptr && length == header.payload_length &&
         length == PAYLOAD_LENGTH && crc32(payload, length) == header.crc32;
}

}  // namespace frame_protocol
