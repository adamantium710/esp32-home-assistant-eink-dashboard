from __future__ import annotations

import base64
import re
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .icons import automatic_entity_icon, draw_icon, weather_icon_for_state
from .protocol import Frame, pixels_to_payload

WIDTH = 400
HEIGHT = 300
BLACK = 0
WHITE = 255
WEATHER_LABELS = {
    "clear-night": "Clear night",
    "cloudy": "Cloudy",
    "exceptional": "Exceptional",
    "fog": "Fog",
    "hail": "Hail",
    "lightning": "Lightning",
    "lightning-rainy": "Thunderstorms",
    "partlycloudy": "Partly cloudy",
    "pouring": "Heavy rain",
    "rainy": "Rain",
    "snowy": "Snow",
    "snowy-rainy": "Sleet",
    "sunny": "Sunny",
    "windy": "Windy",
    "windy-variant": "Windy",
}


FONT_FAMILIES = {
    "sans": {
        "regular": ("/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"),
        "bold": ("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        "italic": ("/usr/share/fonts/TTF/DejaVuSans-Oblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf", "C:/Windows/Fonts/ariali.ttf"),
        "bold_italic": ("/usr/share/fonts/TTF/DejaVuSans-BoldOblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf", "C:/Windows/Fonts/arialbi.ttf"),
    },
    "sans_condensed": {
        "regular": ("/usr/share/fonts/TTF/DejaVuSansCondensed.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf", "C:/Windows/Fonts/arialn.ttf"),
        "bold": ("/usr/share/fonts/TTF/DejaVuSansCondensed-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf", "C:/Windows/Fonts/arialnb.ttf"),
        "italic": ("/usr/share/fonts/TTF/DejaVuSansCondensed-Oblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Oblique.ttf", "C:/Windows/Fonts/arialni.ttf"),
        "bold_italic": ("/usr/share/fonts/TTF/DejaVuSansCondensed-BoldOblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-BoldOblique.ttf", "C:/Windows/Fonts/arialnbi.ttf"),
    },
    "serif": {
        "regular": ("/usr/share/fonts/TTF/DejaVuSerif.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "C:/Windows/Fonts/times.ttf"),
        "bold": ("/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "C:/Windows/Fonts/timesbd.ttf"),
        "italic": ("/usr/share/fonts/TTF/DejaVuSerif-Italic.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf", "C:/Windows/Fonts/timesi.ttf"),
        "bold_italic": ("/usr/share/fonts/TTF/DejaVuSerif-BoldItalic.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf", "C:/Windows/Fonts/timesbi.ttf"),
    },
    "mono": {
        "regular": ("/usr/share/fonts/TTF/DejaVuSansMono.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "C:/Windows/Fonts/consola.ttf"),
        "bold": ("/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "C:/Windows/Fonts/consolab.ttf"),
        "italic": ("/usr/share/fonts/TTF/DejaVuSansMono-Oblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Oblique.ttf", "C:/Windows/Fonts/consolai.ttf"),
        "bold_italic": ("/usr/share/fonts/TTF/DejaVuSansMono-BoldOblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-BoldOblique.ttf", "C:/Windows/Fonts/consolaz.ttf"),
    },
    "noto_sans": {
        "regular": ("/usr/share/fonts/noto/NotoSans-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"),
        "bold": ("/usr/share/fonts/noto/NotoSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        "italic": ("/usr/share/fonts/noto/NotoSans-Italic.ttf", "/usr/share/fonts/TTF/DejaVuSans-Oblique.ttf", "C:/Windows/Fonts/ariali.ttf"),
        "bold_italic": ("/usr/share/fonts/noto/NotoSans-BoldItalic.ttf", "/usr/share/fonts/TTF/DejaVuSans-BoldOblique.ttf", "C:/Windows/Fonts/arialbi.ttf"),
    },
    "noto_serif": {
        "regular": ("/usr/share/fonts/noto/NotoSerif-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSerif.ttf", "C:/Windows/Fonts/times.ttf"),
        "bold": ("/usr/share/fonts/noto/NotoSerif-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf", "C:/Windows/Fonts/timesbd.ttf"),
        "italic": ("/usr/share/fonts/noto/NotoSerif-Italic.ttf", "/usr/share/fonts/TTF/DejaVuSerif-Italic.ttf", "C:/Windows/Fonts/timesi.ttf"),
        "bold_italic": ("/usr/share/fonts/noto/NotoSerif-BoldItalic.ttf", "/usr/share/fonts/TTF/DejaVuSerif-BoldItalic.ttf", "C:/Windows/Fonts/timesbi.ttf"),
    },
    "noto_mono": {
        "regular": ("/usr/share/fonts/noto/NotoSansMono-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSansMono.ttf", "C:/Windows/Fonts/consola.ttf"),
        "bold": ("/usr/share/fonts/noto/NotoSansMono-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf", "C:/Windows/Fonts/consolab.ttf"),
        "italic": ("/usr/share/fonts/noto/NotoSansMono-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSansMono-Oblique.ttf", "C:/Windows/Fonts/consolai.ttf"),
        "bold_italic": ("/usr/share/fonts/noto/NotoSansMono-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSansMono-BoldOblique.ttf", "C:/Windows/Fonts/consolaz.ttf"),
    },
    "display": {
        "regular": ("/usr/share/fonts/noto/NotoSerifDisplay-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSerif.ttf", "C:/Windows/Fonts/georgia.ttf"),
        "bold": ("/usr/share/fonts/noto/NotoSerifDisplay-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf", "C:/Windows/Fonts/georgiab.ttf"),
        "italic": ("/usr/share/fonts/noto/NotoSerifDisplay-Italic.ttf", "/usr/share/fonts/TTF/DejaVuSerif-Italic.ttf", "C:/Windows/Fonts/georgiai.ttf"),
        "bold_italic": ("/usr/share/fonts/noto/NotoSerifDisplay-BoldItalic.ttf", "/usr/share/fonts/TTF/DejaVuSerif-BoldItalic.ttf", "C:/Windows/Fonts/georgiaz.ttf"),
    },
}


def _font(
    size: int,
    bold: bool = False,
    family: str = "sans",
    italic: bool = False,
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    style = "bold_italic" if bold and italic else "bold" if bold else "italic" if italic else "regular"
    candidates = FONT_FAMILIES.get(family, FONT_FAMILIES["sans"])[style]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def _state(states: dict[str, dict[str, Any]], entity_id: Any) -> dict[str, Any] | None:
    return states.get(entity_id) if isinstance(entity_id, str) else None


def _value(states: dict[str, dict[str, Any]], entity_id: Any, default: str = "—") -> str:
    item = _state(states, entity_id)
    if not item or item.get("state") in {None, "unknown", "unavailable"}:
        return default
    value = str(item["state"])
    unit = item.get("attributes", {}).get("unit_of_measurement")
    return f"{value} {unit}" if unit else value


def _weather_temperature(states: dict[str, dict[str, Any]], entity_id: Any) -> str:
    item = _state(states, entity_id)
    if not item:
        return "—"
    attributes = item.get("attributes", {}) or {}
    value = attributes.get("temperature")
    if value is None:
        return "—"
    unit = attributes.get("temperature_unit") or attributes.get("unit_of_measurement") or ""
    return f"{value} {unit}".strip()


def _label(entity_id: str) -> str:
    return entity_id.split(".", 1)[-1].replace("_", " ").title()


def _wrapped_lines(draw: ImageDraw.ImageDraw, text: str, width: int, font: Any) -> list[str]:
    lines: list[str] = []
    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if current and draw.textlength(candidate, font=font) > width:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
    return lines or [""]


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    xy: tuple[int, int],
    width: int,
    font: Any,
    *,
    height: int | None = None,
    align: str = "left",
    valign: str = "top",
    fill: int = BLACK,
) -> None:
    lines = _wrapped_lines(draw, text, max(1, width), font)
    bounds = draw.textbbox((0, 0), "Ag", font=font)
    line_height = max(1, bounds[3] - bounds[1] + 2)
    if height is not None:
        max_lines = max(1, height // line_height)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            last = lines[-1]
            while last and draw.textlength(f"{last}…", font=font) > width:
                last = last[:-1]
            lines[-1] = f"{last}…"
    text_height = len(lines) * line_height
    y = xy[1]
    if height is not None and valign == "middle":
        y += max(0, (height - text_height) // 2)
    elif height is not None and valign == "bottom":
        y += max(0, height - text_height)
    for line in lines:
        line_width = draw.textlength(line, font=font)
        x = xy[0]
        if align == "center":
            x += max(0, int((width - line_width) / 2))
        elif align == "right":
            x += max(0, int(width - line_width))
        draw.text((x, y), line, fill=fill, font=font)
        y += line_height


def _draw_measurement(
    draw: ImageDraw.ImageDraw,
    value: str,
    xy: tuple[int, int],
    width: int,
    font: Any,
    *,
    align: str = "left",
    fill: int = BLACK,
) -> None:
    match = re.fullmatch(r"(.*?)\s*°([CF])", value.strip())
    if not match:
        _draw_wrapped(draw, value, xy, width, font, height=None, align=align, fill=fill)
        return
    number, unit = match.groups()
    number_width = draw.textlength(number, font=font)
    unit_width = draw.textlength(unit, font=font)
    bounds = draw.textbbox((0, 0), "0", font=font)
    text_height = max(6, bounds[3] - bounds[1])
    degree_diameter = max(3, round(text_height * 0.22))
    gap = max(1, degree_diameter // 2)
    total_width = number_width + degree_diameter + gap + unit_width
    x = xy[0]
    if align == "center":
        x += max(0, int((width - total_width) / 2))
    elif align == "right":
        x += max(0, int(width - total_width))
    draw.text((x, xy[1]), number, fill=fill, font=font)
    degree_left = round(x + number_width + gap // 2)
    degree_top = xy[1] + max(0, round(text_height * 0.06))
    draw.ellipse(
        (
            degree_left,
            degree_top,
            degree_left + degree_diameter,
            degree_top + degree_diameter,
        ),
        outline=fill,
        width=max(1, degree_diameter // 3),
    )
    draw.text((degree_left + degree_diameter + gap, xy[1]), unit, fill=fill, font=font)


def _draw_card_style(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    block: dict[str, Any],
    foreground: int,
) -> None:
    left, top, right, bottom = box
    style = str(block.get("card_style", "outline" if block.get("border", True) else "none"))
    border_width = max(1, min(6, int(block.get("border_width", 1))))
    radius = max(0, min(18, int(block.get("corner_radius", 0))))
    if style == "filled":
        draw.rounded_rectangle((left, top, right, bottom), radius=radius, fill=BLACK)
    elif style == "outline":
        draw.rounded_rectangle((left, top, right, bottom), radius=radius, outline=foreground, width=border_width)
    elif style == "underline":
        draw.line((left, bottom - border_width, right, bottom - border_width), fill=foreground, width=border_width)
    elif style == "accent":
        accent_width = max(3, min(10, int(block.get("accent_width", 5))))
        draw.rounded_rectangle((left, top, left + accent_width, bottom), radius=min(radius, accent_width // 2), fill=foreground)


def _box(block: dict[str, Any]) -> tuple[int, int, int, int]:
    x = max(0, min(WIDTH - 1, int(block.get("x", 0))))
    y = max(0, min(HEIGHT - 1, int(block.get("y", 0))))
    w = max(1, min(WIDTH - x, int(block.get("w", 100))))
    h = max(1, min(HEIGHT - y, int(block.get("h", 50))))
    return x, y, x + w, y + h


def _block_font(block: dict[str, Any], default: int = 16) -> Any:
    return _font(
        max(6, min(180, int(block.get("font_size", default)))),
        bool(block.get("bold", False)),
        str(block.get("font_family", "sans")),
        bool(block.get("italic", False)),
    )


def _image_from_data_url(value: Any) -> Image.Image | None:
    if not isinstance(value, str) or not value.startswith("data:image/") or "," not in value:
        return None
    try:
        raw = base64.b64decode(value.split(",", 1)[1], validate=True)
        if len(raw) > 1_500_000:
            return None
        image = Image.open(BytesIO(raw))
        image.load()
        return image.convert("L")
    except (OSError, ValueError):
        return None


def _fit_image(source: Image.Image, size: tuple[int, int], fit: str) -> Image.Image:
    target_w, target_h = max(1, size[0]), max(1, size[1])
    if fit == "stretch":
        return source.resize((target_w, target_h), Image.Resampling.LANCZOS)
    if fit == "cover":
        return ImageOps.fit(source, (target_w, target_h), method=Image.Resampling.LANCZOS)
    contained = ImageOps.contain(source, (target_w, target_h), method=Image.Resampling.LANCZOS)
    target = Image.new("L", (target_w, target_h), WHITE)
    target.paste(contained, ((target_w - contained.width) // 2, (target_h - contained.height) // 2))
    return target


def _draw_layout_block(
    draw: ImageDraw.ImageDraw,
    block: dict[str, Any],
    states: dict[str, dict[str, Any]],
    now: datetime,
) -> None:
    if not isinstance(block, dict):
        return
    left, top, right, bottom = _box(block)
    padding = max(0, min(24, int(block.get("padding", 6))))
    card_style = str(block.get("card_style", "outline" if block.get("border", True) else "none"))
    inverted = bool(block.get("invert", False)) or card_style == "filled"
    foreground = WHITE if inverted else BLACK
    if inverted:
        radius = max(0, min(18, int(block.get("corner_radius", 0))))
        draw.rounded_rectangle((left, top, right, bottom), radius=radius, fill=BLACK)
    _draw_card_style(draw, (left, top, right, bottom), block, foreground)
    kind = str(block.get("type", "text"))
    font = _block_font(block)
    label_block = dict(block)
    label_block["font_size"] = block.get("label_font_size", 11)
    label_font = _block_font(label_block, 11)
    content_width = max(1, right - left - 2 * padding)
    content_height = max(1, bottom - top - 2 * padding)
    align = str(block.get("align", "left"))
    valign = str(block.get("valign", "top"))
    if kind == "divider":
        line_width = max(1, min(8, int(block.get("line_width", 1))))
        if block.get("orientation") == "vertical":
            x = left + (right - left) // 2
            draw.line((x, top, x, bottom), fill=foreground, width=line_width)
        else:
            y = top + (bottom - top) // 2
            draw.line((left, y, right, y), fill=foreground, width=line_width)
        return
    if kind == "shape":
        shape_box = (left, top, max(left, right - 1), max(top, bottom - 1))
        shape_fill = foreground if block.get("filled", False) else None
        shape_width = max(1, min(8, int(block.get("border_width", 1))))
        if block.get("shape") == "ellipse":
            draw.ellipse(shape_box, outline=foreground, fill=shape_fill, width=shape_width)
        else:
            draw.rectangle(shape_box, outline=foreground, fill=shape_fill, width=shape_width)
        return
    if kind == "icon":
        icon_name = str(block.get("icon_name", "home"))
        draw_icon(
            draw,
            icon_name,
            (left + padding, top + padding, right - padding, bottom - padding),
            fill=foreground,
            width=max(1, int(block.get("icon_stroke", 2))),
        )
        return
    if kind == "image":
        source = _image_from_data_url(block.get("image_data"))
        if source is None:
            _draw_wrapped(
                draw,
                "Choose an image",
                (left + padding, top + padding),
                content_width,
                label_font,
                height=content_height,
                align="center",
                valign="middle",
                fill=foreground,
            )
            return
        fitted = _fit_image(source, (content_width, content_height), str(block.get("fit", "contain")))
        if inverted:
            fitted = ImageOps.invert(fitted)
        threshold = max(0, min(255, int(block.get("threshold", 160))))
        if block.get("dither", True):
            monochrome = fitted.convert("1", dither=Image.Dither.FLOYDSTEINBERG)
        else:
            monochrome = fitted.point(lambda pixel: 255 if pixel >= threshold else 0, mode="1")
        draw._image.paste(monochrome, (left + padding, top + padding))
        return
    if kind == "text":
        text = str(block.get("text", ""))
        _draw_wrapped(
            draw,
            text,
            (left + padding, top + padding),
            content_width,
            font,
            height=content_height,
            align=align,
            valign=valign,
            fill=foreground,
        )
        return
    if kind == "clock":
        _draw_wrapped(
            draw,
            now.strftime(str(block.get("format", "%H:%M"))),
            (left + padding, top + padding),
            content_width,
            font,
            height=content_height,
            align=align,
            valign=valign,
            fill=foreground,
        )
        return

    entity_id = block.get("entity_id")
    value = _value(states, entity_id, str(block.get("fallback", "—")))
    if kind == "weather":
        value = _weather_temperature(states, entity_id)
        item = _state(states, entity_id)
        raw_state = str(item.get("state", "")) if item else ""
        state = WEATHER_LABELS.get(raw_state.lower(), raw_state.replace("_", " ").title()) or "—"
        label = str(block.get("label", "Weather"))
        draw.text((left + padding, top + padding), label, fill=foreground, font=label_font)
        text_left = left + padding
        text_width = content_width
        if block.get("show_icon", True):
            icon_size = max(18, min(int(block.get("icon_size", 48)), content_height - 16, content_width // 2))
            icon_top = top + padding + 18
            icon_name = str(block.get("icon_name", "auto"))
            if icon_name == "auto":
                icon_name = weather_icon_for_state(raw_state)
            draw_icon(
                draw,
                icon_name,
                (left + padding, icon_top, left + padding + icon_size, icon_top + icon_size),
                fill=foreground,
                width=max(1, int(block.get("icon_stroke", 2))),
            )
            text_left += icon_size + 8
            text_width = max(1, right - padding - text_left)
        value_top = top + padding + 18
        _draw_measurement(draw, value, (text_left, value_top), text_width, font, align=align, fill=foreground)
        state_top = value_top + max(19, int(block.get("font_size", 16)) + 5)
        _draw_wrapped(
            draw,
            state,
            (text_left, state_top),
            text_width,
            label_font,
            height=max(1, bottom - padding - state_top),
            align=align,
            fill=foreground,
        )
        return
    if kind == "presence":
        entity_ids = block.get("entity_ids", []) or []
        lines = []
        for item_id in entity_ids[:6]:
            item = _state(states, item_id)
            state = str(item.get("state", "unknown")) if item else "unknown"
            friendly_name = str((item or {}).get("attributes", {}).get("friendly_name") or _label(str(item_id)))
            lines.append(f"{friendly_name}  {state.upper()}")
        presence_left = left + padding
        presence_width = content_width
        if block.get("show_icon", True):
            icon_size = max(18, min(int(block.get("icon_size", 34)), content_height, content_width // 3))
            presence_icon = str(block.get("icon_name", "person"))
            if presence_icon == "auto":
                presence_icon = "person"
            draw_icon(
                draw,
                presence_icon,
                (presence_left, top + padding, presence_left + icon_size, top + padding + icon_size),
                fill=foreground,
                width=max(1, int(block.get("icon_stroke", 2))),
            )
            presence_left += icon_size + 8
            presence_width = max(1, right - padding - presence_left)
        _draw_wrapped(draw, "\n".join(lines) or "No one configured", (presence_left, top + padding), presence_width, font, height=content_height, align=align, valign=valign, fill=foreground)
        return
    if kind == "alert":
        entity_ids = block.get("entity_ids", []) or []
        active = []
        for item_id in entity_ids[:8]:
            item = _state(states, item_id)
            state = str(item.get("state", "unknown")).lower() if item else "unknown"
            if state not in {"off", "closed", "clear", "idle", "unknown", "unavailable"}:
                active.append(f"{_label(str(item_id))}: {state}")
        alert_left = left + padding
        alert_width = content_width
        if block.get("show_icon", True):
            icon_size = max(16, min(int(block.get("icon_size", 26)), content_height, content_width // 3))
            alert_icon = str(block.get("icon_name", "auto"))
            if alert_icon == "auto":
                alert_icon = "alert" if active else "check"
            draw_icon(
                draw,
                alert_icon,
                (alert_left, top + padding, alert_left + icon_size, top + padding + icon_size),
                fill=foreground,
                width=max(1, int(block.get("icon_stroke", 2))),
            )
            alert_left += icon_size + 7
            alert_width = max(1, right - padding - alert_left)
        _draw_wrapped(draw, "\n".join(active) or str(block.get("clear_text", "All clear")), (alert_left, top + padding), alert_width, font, height=content_height, align=align, valign=valign, fill=foreground)
        return
    item = _state(states, entity_id)
    label = str(block.get("label", _label(str(entity_id)) if entity_id else "Entity"))
    entity_left = left + padding
    entity_width = content_width
    icon_name = str(block.get("icon_name", "auto"))
    if block.get("show_icon", False) and icon_name != "none":
        if icon_name == "auto":
            icon_name = automatic_entity_icon(entity_id, item)
        icon_size = max(16, min(int(block.get("icon_size", 30)), content_height, content_width // 3))
        icon_top = top + padding + max(0, (content_height - icon_size) // 2)
        draw_icon(
            draw,
            icon_name,
            (entity_left, icon_top, entity_left + icon_size, icon_top + icon_size),
            fill=foreground,
            width=max(1, int(block.get("icon_stroke", 2))),
        )
        entity_left += icon_size + 8
        entity_width = max(1, right - padding - entity_left)
    if block.get("show_label", True):
        draw.text((entity_left, top + padding), label, fill=foreground, font=label_font)
        value_top = top + padding + max(14, int(block.get("label_font_size", 11)) + 4)
        value_height = max(1, bottom - padding - value_top)
    else:
        value_top = top + padding
        value_height = content_height
    value = f"{block.get('prefix', '')}{value}{block.get('suffix', '')}"
    if re.fullmatch(r".*°[CF]", value.strip()):
        _draw_measurement(draw, value, (entity_left, value_top), entity_width, font, align=align, fill=foreground)
    else:
        _draw_wrapped(
            draw,
            value,
            (entity_left, value_top),
            entity_width,
            font,
            height=value_height,
            align=align,
            valign=valign,
            fill=foreground,
        )


def _render_configured_layout(
    config: dict[str, Any],
    states: dict[str, dict[str, Any]],
    now: datetime,
) -> Image.Image | None:
    layout = config.get("layout")
    if not isinstance(layout, dict) or not isinstance(layout.get("blocks"), list):
        return None
    image = Image.new("1", (WIDTH, HEIGHT), 1)
    draw = ImageDraw.Draw(image)
    for block in layout["blocks"]:
        if isinstance(block, dict) and block.get("hidden", False):
            continue
        _draw_layout_block(draw, block, states, now)
    if layout.get("show_updated", False):
        draw.text((6, HEIGHT - 16), now.strftime("%H:%M"), fill=BLACK, font=_font(10))
    return image


def _frame_from_image(image: Image.Image, sequence: int) -> Frame:
    pixels = [[image.getpixel((x, y)) == 0 for x in range(WIDTH)] for y in range(HEIGHT)]
    return Frame(payload=pixels_to_payload(pixels), sequence=sequence)


def render_dashboard(
    config: dict[str, Any],
    states: dict[str, dict[str, Any]],
    now: datetime,
    sequence: int = 0,
) -> Frame:
    configured = _render_configured_layout(config, states, now)
    if configured is not None:
        return _frame_from_image(configured, sequence)
    image = Image.new("1", (WIDTH, HEIGHT), 1)
    draw = ImageDraw.Draw(image)
    title_font = _font(22, bold=True)
    section_font = _font(13, bold=True)
    body_font = _font(16)
    small_font = _font(11)
    large_font = _font(24, bold=True)

    title = str(config.get("title", "Home"))
    zone = ZoneInfo(getattr(now.tzinfo, "key", "Europe/Berlin")) if getattr(now.tzinfo, "key", None) else now.tzinfo
    local_now = now.astimezone(zone) if zone else now
    draw.text((10, 7), title, fill=BLACK, font=title_font)
    draw.text((245, 10), local_now.strftime("%a %d %b %H:%M"), fill=BLACK, font=small_font)
    draw.line((10, 37, 390, 37), fill=BLACK, width=2)

    # Two-column cards.
    cards = [(10, 48, 195, 126), (205, 48, 390, 126), (10, 136, 195, 228), (205, 136, 390, 228)]
    for card in cards:
        draw.rectangle(card, outline=BLACK, width=1)

    draw.text((18, 55), "INDOORS", fill=BLACK, font=section_font)
    temperature = _value(states, config.get("indoor_temperature_entity"))
    humidity = _value(states, config.get("indoor_humidity_entity"))
    draw.text((18, 78), temperature, fill=BLACK, font=large_font)
    draw.text((18, 106), f"Humidity {humidity}", fill=BLACK, font=body_font)

    draw.text((213, 55), "OUTDOORS", fill=BLACK, font=section_font)
    weather_id = config.get("weather_entity")
    weather = _state(states, weather_id)
    weather_state = weather.get("state", "—") if weather else "—"
    weather_temp = _weather_temperature(states, weather_id)
    draw.text((213, 78), weather_temp, fill=BLACK, font=large_font)
    draw.text((213, 108), str(weather_state).replace("_", " ").title(), fill=BLACK, font=body_font)

    draw.text((18, 143), "PRESENCE", fill=BLACK, font=section_font)
    presence = config.get("presence_entities", []) or []
    if not presence:
        draw.text((18, 170), "No entities configured", fill=BLACK, font=small_font)
    else:
        for index, entity_id in enumerate(presence[:3]):
            item = _state(states, entity_id)
            value = item.get("state", "unknown") if item else "unknown"
            draw.text((18, 166 + index * 18), f"{_label(entity_id)}: {value}", fill=BLACK, font=small_font)

    draw.text((213, 143), "ATTENTION", fill=BLACK, font=section_font)
    alerts = config.get("alert_entities", []) or []
    active: list[str] = []
    unavailable: list[str] = []
    for entity_id in alerts:
        item = _state(states, entity_id)
        if not item or item.get("state") in {"unknown", "unavailable"}:
            unavailable.append(_label(entity_id))
        elif str(item.get("state")).lower() in {"on", "open", "detected", "unlocked", "problem", "alarm"}:
            active.append(_label(entity_id))
    messages = active + [f"{item} unavailable" for item in unavailable]
    if not messages:
        draw.text((213, 170), "All clear", fill=BLACK, font=body_font)
    else:
        _draw_wrapped(draw, "\n".join(messages[:3]), (213, 166), 165, small_font)

    draw.line((10, 240, 390, 240), fill=BLACK, width=2)
    status = config.get("status_entities", []) or []
    status_text = "  •  ".join(f"{_label(item)}: {_value(states, item)}" for item in status[:3])
    draw.text((10, 250), status_text or "Status entities not configured", fill=BLACK, font=small_font)
    draw.text((10, 280), f"Updated {local_now.strftime('%Y-%m-%d %H:%M:%S %Z')}", fill=BLACK, font=small_font)

    pixels = [[image.getpixel((x, y)) == 0 for x in range(WIDTH)] for y in range(HEIGHT)]
    return Frame(payload=pixels_to_payload(pixels), sequence=sequence)
