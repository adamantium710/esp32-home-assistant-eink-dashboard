import pytest

from renderer.app.protocol import (
    HEADER_SIZE,
    PAYLOAD_LENGTH,
    Frame,
    FrameError,
    decode,
)


def test_round_trip_frame() -> None:
    frame = Frame(bytes([0xAA]) * PAYLOAD_LENGTH, sequence=7)
    decoded = decode(frame.encode())
    assert decoded == frame
    assert len(frame.encode()) == HEADER_SIZE + PAYLOAD_LENGTH


def test_crc_rejects_corruption() -> None:
    raw = bytearray(Frame(bytes(PAYLOAD_LENGTH)).encode())
    raw[-1] = 1
    with pytest.raises(FrameError, match="CRC"):
        decode(bytes(raw))


@pytest.mark.parametrize("offset", [0, 4, 6, 8, 12, 18])
def test_header_corruption_is_rejected(offset: int) -> None:
    raw = bytearray(Frame(bytes(PAYLOAD_LENGTH)).encode())
    raw[offset] ^= 0xFF
    with pytest.raises(FrameError):
        decode(bytes(raw))
