from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass

WIDTH = 400
HEIGHT = 300
PAYLOAD_LENGTH = WIDTH * HEIGHT // 8
MAGIC = b"EPD1"
VERSION = 1
FORMAT_MONOCHROME = 1
HEADER_FORMAT = "<4sBBHHIII"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)


class FrameError(ValueError):
    """Raised when a frame is malformed or inconsistent."""


@dataclass(frozen=True)
class Frame:
    payload: bytes
    sequence: int = 0

    def __post_init__(self) -> None:
        if len(self.payload) != PAYLOAD_LENGTH:
            raise FrameError(f"payload must be {PAYLOAD_LENGTH} bytes")

    @property
    def crc32(self) -> int:
        return zlib.crc32(self.payload) & 0xFFFFFFFF

    @property
    def etag(self) -> str:
        return f'"{self.crc32:08x}-{self.sequence}"'

    def encode(self) -> bytes:
        header = struct.pack(
            HEADER_FORMAT,
            MAGIC,
            VERSION,
            FORMAT_MONOCHROME,
            WIDTH,
            HEIGHT,
            len(self.payload),
            self.sequence & 0xFFFFFFFF,
            self.crc32,
        )
        return header + self.payload


def decode(raw: bytes) -> Frame:
    if len(raw) < HEADER_SIZE:
        raise FrameError("frame is shorter than its header")
    magic, version, frame_format, width, height, length, sequence, crc32 = struct.unpack(
        HEADER_FORMAT, raw[:HEADER_SIZE]
    )
    if magic != MAGIC:
        raise FrameError("invalid magic")
    if version != VERSION:
        raise FrameError("unsupported frame version")
    if frame_format != FORMAT_MONOCHROME:
        raise FrameError("unsupported frame format")
    if (width, height) != (WIDTH, HEIGHT):
        raise FrameError("unexpected frame dimensions")
    payload = raw[HEADER_SIZE:]
    if length != PAYLOAD_LENGTH or len(payload) != length:
        raise FrameError("unexpected payload length")
    if zlib.crc32(payload) & 0xFFFFFFFF != crc32:
        raise FrameError("payload CRC mismatch")
    return Frame(payload=payload, sequence=sequence)


def pixels_to_payload(pixels: list[list[bool]]) -> bytes:
    if len(pixels) != HEIGHT or any(len(row) != WIDTH for row in pixels):
        raise FrameError("pixel matrix must be 400x300")
    output = bytearray(PAYLOAD_LENGTH)
    offset = 0
    for row in pixels:
        for x in range(0, WIDTH, 8):
            value = 0
            for bit in range(8):
                if row[x + bit]:
                    value |= 1 << (7 - bit)
            output[offset] = value
            offset += 1
    return bytes(output)
