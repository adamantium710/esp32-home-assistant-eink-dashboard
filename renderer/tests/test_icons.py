from PIL import Image, ImageDraw

from renderer.app.icons import ICON_NAMES, automatic_entity_icon, draw_icon, weather_icon_for_state


def test_every_selectable_vector_icon_draws_pixels() -> None:
    for name in (item for item in ICON_NAMES if item not in {"auto", "none"}):
        image = Image.new("1", (64, 64), 1)
        draw_icon(ImageDraw.Draw(image), name, (4, 4, 60, 60), fill=0, width=2)
        assert min(image.getdata()) == 0, name


def test_weather_and_entity_icons_are_selected_semantically() -> None:
    assert weather_icon_for_state("sunny") == "sun"
    assert weather_icon_for_state("partlycloudy") == "partly-cloudy"
    assert weather_icon_for_state("lightning-rainy") == "lightning-rain"
    assert automatic_entity_icon(
        "sensor.room_temperature",
        {"attributes": {"device_class": "temperature"}},
    ) == "temperature"
    assert automatic_entity_icon(
        "sensor.room_humidity",
        {"attributes": {"device_class": "humidity"}},
    ) == "humidity"
    assert automatic_entity_icon("binary_sensor.entry_door", {"attributes": {"device_class": "door"}}) == "door"
