from __future__ import annotations

from math import cos, pi, sin
from typing import Any

from PIL import ImageDraw


WEATHER_ICON_NAMES = {
    "clear-night": "moon",
    "cloudy": "cloud",
    "exceptional": "alert",
    "fog": "fog",
    "hail": "hail",
    "lightning": "lightning",
    "lightning-rainy": "lightning-rain",
    "partlycloudy": "partly-cloudy",
    "pouring": "heavy-rain",
    "rainy": "rain",
    "snowy": "snow",
    "snowy-rainy": "sleet",
    "sunny": "sun",
    "windy": "wind",
    "windy-variant": "wind",
}

ICON_NAMES = (
    "auto",
    "none",
    "sun",
    "moon",
    "cloud",
    "partly-cloudy",
    "rain",
    "heavy-rain",
    "snow",
    "sleet",
    "fog",
    "hail",
    "lightning",
    "lightning-rain",
    "wind",
    "temperature",
    "humidity",
    "person",
    "door",
    "alert",
    "check",
    "home",
    "clock",
)


def weather_icon_for_state(state: Any) -> str:
    return WEATHER_ICON_NAMES.get(str(state or "").lower(), "cloud")


def automatic_entity_icon(entity_id: Any, item: dict[str, Any] | None = None) -> str:
    entity = str(entity_id or "")
    domain = entity.split(".", 1)[0]
    attributes = (item or {}).get("attributes", {}) or {}
    device_class = str(attributes.get("device_class", "")).lower()
    if domain == "weather":
        return weather_icon_for_state((item or {}).get("state"))
    if device_class == "temperature" or "temperature" in entity:
        return "temperature"
    if device_class == "humidity" or "humidity" in entity:
        return "humidity"
    if domain == "person" or device_class in {"occupancy", "presence"}:
        return "person"
    if device_class in {"door", "garage_door", "opening", "window"} or "door" in entity:
        return "door"
    if device_class in {"problem", "safety", "smoke", "gas"}:
        return "alert"
    if domain == "binary_sensor":
        return "check"
    return "home"


def _scaled(box: tuple[int, int, int, int], x: float, y: float) -> tuple[int, int]:
    left, top, right, bottom = box
    return round(left + (right - left) * x), round(top + (bottom - top) * y)


def _line(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    points: list[tuple[float, float]],
    fill: int,
    width: int,
) -> None:
    draw.line([_scaled(box, x, y) for x, y in points], fill=fill, width=width, joint="curve")


def _cloud(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], fill: int, width: int) -> None:
    left, top, right, bottom = box
    cloud_top = top + (bottom - top) * 0.33
    draw.arc((left + (right - left) * 0.05, cloud_top, left + (right - left) * 0.48, bottom * 0.98 + top * 0.02), 145, 315, fill=fill, width=width)
    draw.arc((left + (right - left) * 0.28, top + (bottom - top) * 0.10, left + (right - left) * 0.76, bottom * 0.82 + top * 0.18), 170, 350, fill=fill, width=width)
    draw.arc((left + (right - left) * 0.55, cloud_top, right - 1, bottom * 0.98 + top * 0.02), 210, 35, fill=fill, width=width)
    _line(draw, box, [(0.17, 0.78), (0.85, 0.78)], fill, width)


def _sun(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], fill: int, width: int) -> None:
    left, top, right, bottom = box
    size = min(right - left, bottom - top)
    cx, cy = _scaled(box, 0.5, 0.5)
    radius = size * 0.20
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=fill, width=width)
    for index in range(8):
        angle = index * pi / 4
        inner = radius + size * 0.09
        outer = radius + size * 0.22
        draw.line(
            (
                cx + cos(angle) * inner,
                cy + sin(angle) * inner,
                cx + cos(angle) * outer,
                cy + sin(angle) * outer,
            ),
            fill=fill,
            width=width,
        )


def draw_icon(
    draw: ImageDraw.ImageDraw,
    name: str,
    box: tuple[int, int, int, int],
    *,
    fill: int = 0,
    width: int | None = None,
) -> None:
    left, top, right, bottom = box
    if right <= left or bottom <= top or name in {"none", ""}:
        return
    stroke = width or max(1, min(right - left, bottom - top) // 12)

    if name == "sun":
        _sun(draw, box, fill, stroke)
        return
    if name == "moon":
        draw.ellipse((left + 2, top + 2, right - 2, bottom - 2), outline=fill, width=stroke)
        draw.ellipse(
            (left + (right - left) * 0.38, top - 1, right + (right - left) * 0.08, bottom - (bottom - top) * 0.18),
            fill=255 if fill == 0 else 0,
        )
        return
    if name == "partly-cloudy":
        sun_box = (left, top, left + round((right - left) * 0.62), top + round((bottom - top) * 0.62))
        _sun(draw, sun_box, fill, stroke)
        cloud_box = (left + round((right - left) * 0.12), top + round((bottom - top) * 0.26), right, bottom)
        _cloud(draw, cloud_box, fill, stroke)
        return
    if name in {"cloud", "rain", "heavy-rain", "snow", "sleet", "hail", "lightning", "lightning-rain"}:
        cloud_box = (left, top, right, top + round((bottom - top) * 0.69))
        _cloud(draw, cloud_box, fill, stroke)
        if name in {"rain", "heavy-rain", "sleet", "lightning-rain"}:
            rain_width = stroke + (1 if name == "heavy-rain" else 0)
            for x in (0.25, 0.5, 0.75):
                _line(draw, box, [(x, 0.72), (x - 0.07, 0.94)], fill, rain_width)
        if name in {"snow", "sleet", "hail"}:
            for x in (0.28, 0.52, 0.76):
                cx, cy = _scaled(box, x, 0.86)
                radius = max(1, stroke)
                if name == "hail":
                    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=fill)
                else:
                    draw.line((cx - radius * 2, cy, cx + radius * 2, cy), fill=fill, width=stroke)
                    draw.line((cx, cy - radius * 2, cx, cy + radius * 2), fill=fill, width=stroke)
        if name in {"lightning", "lightning-rain"}:
            draw.polygon(
                [_scaled(box, *point) for point in ((0.55, 0.59), (0.41, 0.80), (0.53, 0.80), (0.44, 1.0), (0.72, 0.72), (0.58, 0.72))],
                fill=fill,
            )
        return
    if name == "fog":
        _cloud(draw, (left, top, right, top + round((bottom - top) * 0.62)), fill, stroke)
        for y, start, end in ((0.70, 0.10, 0.82), (0.83, 0.22, 0.95), (0.95, 0.08, 0.72)):
            _line(draw, box, [(start, y), (end, y)], fill, stroke)
        return
    if name == "wind":
        _line(draw, box, [(0.08, 0.33), (0.72, 0.33), (0.85, 0.23), (0.92, 0.31), (0.84, 0.40)], fill, stroke)
        _line(draw, box, [(0.16, 0.58), (0.82, 0.58)], fill, stroke)
        _line(draw, box, [(0.04, 0.80), (0.62, 0.80), (0.74, 0.89)], fill, stroke)
        return
    if name == "temperature":
        cx, _ = _scaled(box, 0.50, 0.50)
        bulb_y = top + round((bottom - top) * 0.77)
        bulb_r = max(2, round(min(right - left, bottom - top) * 0.14))
        draw.rounded_rectangle(
            (cx - bulb_r // 2, top + stroke, cx + bulb_r // 2, bulb_y),
            radius=bulb_r // 2,
            outline=fill,
            width=stroke,
        )
        draw.ellipse((cx - bulb_r, bulb_y - bulb_r, cx + bulb_r, bulb_y + bulb_r), outline=fill, fill=fill, width=stroke)
        draw.line((cx, top + round((bottom - top) * 0.28), cx, bulb_y), fill=fill, width=max(stroke, bulb_r // 2))
        return
    if name == "humidity":
        draw.polygon([_scaled(box, *point) for point in ((0.5, 0.04), (0.17, 0.52), (0.20, 0.78), (0.36, 0.94), (0.64, 0.94), (0.80, 0.78), (0.83, 0.52))], outline=fill)
        draw.arc((left + (right - left) * 0.25, top + (bottom - top) * 0.45, right - (right - left) * 0.18, bottom - (bottom - top) * 0.10), 20, 145, fill=fill, width=stroke)
        return
    if name == "person":
        cx, cy = _scaled(box, 0.5, 0.26)
        radius = max(2, round(min(right - left, bottom - top) * 0.15))
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=fill, width=stroke)
        draw.arc((left + (right - left) * 0.18, top + (bottom - top) * 0.42, right - (right - left) * 0.18, bottom), 180, 360, fill=fill, width=stroke)
        _line(draw, box, [(0.50, 0.42), (0.50, 0.84)], fill, stroke)
        return
    if name == "door":
        draw.rectangle((*_scaled(box, 0.18, 0.08), *_scaled(box, 0.82, 0.94)), outline=fill, width=stroke)
        draw.line((*_scaled(box, 0.30, 0.20), *_scaled(box, 0.30, 0.94)), fill=fill, width=stroke)
        cx, cy = _scaled(box, 0.68, 0.55)
        draw.ellipse((cx - stroke, cy - stroke, cx + stroke, cy + stroke), fill=fill)
        return
    if name == "alert":
        draw.polygon([_scaled(box, *point) for point in ((0.5, 0.05), (0.95, 0.91), (0.05, 0.91))], outline=fill)
        _line(draw, box, [(0.50, 0.33), (0.50, 0.66)], fill, stroke)
        cx, cy = _scaled(box, 0.50, 0.79)
        draw.ellipse((cx - stroke, cy - stroke, cx + stroke, cy + stroke), fill=fill)
        return
    if name == "check":
        draw.ellipse((left + stroke, top + stroke, right - stroke, bottom - stroke), outline=fill, width=stroke)
        _line(draw, box, [(0.25, 0.52), (0.43, 0.70), (0.76, 0.32)], fill, stroke)
        return
    if name == "home":
        draw.polygon([_scaled(box, *point) for point in ((0.08, 0.48), (0.50, 0.10), (0.92, 0.48))], outline=fill)
        draw.rectangle((*_scaled(box, 0.20, 0.45), *_scaled(box, 0.80, 0.92)), outline=fill, width=stroke)
        draw.rectangle((*_scaled(box, 0.43, 0.65), *_scaled(box, 0.58, 0.92)), outline=fill, width=stroke)
        return
    if name == "clock":
        draw.ellipse((left + stroke, top + stroke, right - stroke, bottom - stroke), outline=fill, width=stroke)
        _line(draw, box, [(0.50, 0.50), (0.50, 0.24)], fill, stroke)
        _line(draw, box, [(0.50, 0.50), (0.72, 0.62)], fill, stroke)
