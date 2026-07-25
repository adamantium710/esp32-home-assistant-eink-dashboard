import base64
from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

from renderer.app.protocol import HEIGHT, PAYLOAD_LENGTH, WIDTH, decode
from renderer.app.rendering import render_dashboard


def fixture_states() -> dict:
    return {
        "sensor.indoor_temperature": {
            "entity_id": "sensor.indoor_temperature",
            "state": "21.5",
            "attributes": {"unit_of_measurement": "°C"},
        },
        "sensor.indoor_humidity": {
            "entity_id": "sensor.indoor_humidity",
            "state": "48",
            "attributes": {"unit_of_measurement": "%"},
        },
        "weather.home": {
            "entity_id": "weather.home",
            "state": "partlycloudy",
            "attributes": {"temperature": 18, "unit_of_measurement": "°C"},
        },
        "person.alice": {"entity_id": "person.alice", "state": "home", "attributes": {}},
        "binary_sensor.front_door": {
            "entity_id": "binary_sensor.front_door",
            "state": "off",
            "attributes": {},
        },
    }


def test_render_is_deterministic_and_correct_size() -> None:
    config = {
        "title": "Home",
        "weather_entity": "weather.home",
        "indoor_temperature_entity": "sensor.indoor_temperature",
        "indoor_humidity_entity": "sensor.indoor_humidity",
        "presence_entities": ["person.alice"],
        "alert_entities": ["binary_sensor.front_door"],
    }
    now = datetime(2026, 7, 24, 12, 0, tzinfo=ZoneInfo("Europe/Berlin"))
    first = render_dashboard(config, fixture_states(), now, sequence=1)
    second = render_dashboard(config, fixture_states(), now, sequence=1)
    assert first == second
    assert len(first.payload) == PAYLOAD_LENGTH
    assert WIDTH == 400
    assert HEIGHT == 300
    assert decode(first.encode()).payload == first.payload


def test_unavailable_entities_do_not_fail() -> None:
    frame = render_dashboard({"title": "Home", "alert_entities": ["sensor.missing"]}, {}, datetime.now(), 1)
    assert len(frame.payload) == PAYLOAD_LENGTH


def test_configured_layout_renders_generic_blocks() -> None:
    config = {
        "title": "Custom",
        "layout": {
            "show_updated": True,
            "blocks": [
                {"type": "text", "text": "Hello", "x": 5, "y": 5, "w": 120, "h": 30},
                {"type": "entity", "entity_id": "sensor.indoor_temperature", "x": 140, "y": 5, "w": 120, "h": 50},
            ],
        },
    }
    frame = render_dashboard(config, fixture_states(), datetime(2026, 7, 24, 12, 0), sequence=7)
    assert len(frame.payload) == PAYLOAD_LENGTH
    assert frame.sequence == 7


def test_rich_layout_renders_uploaded_image_typography_and_shapes() -> None:
    source = Image.new("L", (24, 24), 255)
    source_draw = ImageDraw.Draw(source)
    source_draw.ellipse((2, 2, 21, 21), fill=0)
    encoded = BytesIO()
    source.save(encoded, format="PNG")
    image_data = "data:image/png;base64," + base64.b64encode(encoded.getvalue()).decode("ascii")
    config = {
        "layout": {
            "blocks": [
                {
                    "type": "text",
                    "text": "Serif italic",
                    "x": 5,
                    "y": 5,
                    "w": 160,
                    "h": 35,
                    "font_family": "serif",
                    "font_size": 18,
                    "italic": True,
                    "align": "center",
                    "border": False,
                },
                {
                    "type": "image",
                    "image_data": image_data,
                    "x": 10,
                    "y": 55,
                    "w": 80,
                    "h": 80,
                    "fit": "cover",
                    "dither": False,
                    "threshold": 150,
                },
                {
                    "type": "shape",
                    "shape": "ellipse",
                    "filled": True,
                    "x": 110,
                    "y": 55,
                    "w": 60,
                    "h": 60,
                },
            ]
        }
    }
    frame = render_dashboard(config, fixture_states(), datetime(2026, 7, 25, 12, 0), sequence=3)
    assert len(frame.payload) == PAYLOAD_LENGTH
    assert any(frame.payload)


def test_clock_uses_render_time_and_hidden_blocks_do_not_render() -> None:
    clock = {
        "layout": {
            "blocks": [
                {
                    "type": "clock",
                    "format": "%H:%M",
                    "x": 0,
                    "y": 0,
                    "w": 180,
                    "h": 60,
                    "font_family": "mono",
                    "font_size": 36,
                    "border": False,
                }
            ]
        }
    }
    noon = render_dashboard(clock, {}, datetime(2026, 7, 25, 12, 0), sequence=1)
    later = render_dashboard(clock, {}, datetime(2026, 7, 25, 12, 1), sequence=1)
    assert noon.payload != later.payload

    blank = render_dashboard({"layout": {"blocks": []}}, {}, datetime(2026, 7, 25, 12, 0), sequence=1)
    hidden = render_dashboard(
        {
            "layout": {
                "blocks": [
                    {
                        "type": "shape",
                        "shape": "rectangle",
                        "filled": True,
                        "x": 0,
                        "y": 0,
                        "w": 400,
                        "h": 300,
                        "hidden": True,
                    }
                ]
            }
        },
        {},
        datetime(2026, 7, 25, 12, 0),
        sequence=1,
    )
    assert blank.payload == hidden.payload


def test_oversized_display_headline_renders_at_180_pixels() -> None:
    config = {
        "layout": {
            "blocks": [
                {
                    "type": "text",
                    "text": "BIG",
                    "x": 0,
                    "y": 0,
                    "w": 400,
                    "h": 260,
                    "font_family": "display",
                    "font_size": 180,
                    "bold": True,
                    "align": "center",
                    "valign": "middle",
                    "border": False,
                }
            ]
        }
    }
    frame = render_dashboard(config, {}, datetime(2026, 7, 25, 12, 0), sequence=1)
    black_bytes = sum(byte.bit_count() for byte in frame.payload)
    assert black_bytes > 5000
