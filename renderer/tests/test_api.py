import os
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

os.environ["DEVICE_TOKEN"] = "device-secret"
os.environ["DEVICE_ID"] = "home-display"

from renderer.app.main import app  # noqa: E402
from renderer.app import main as main_module  # noqa: E402
from renderer.app.ha import HomeAssistantClient, HomeAssistantError  # noqa: E402
from renderer.app.protocol import PAYLOAD_LENGTH, Frame, decode  # noqa: E402
from renderer.app.settings import Settings  # noqa: E402


@pytest.mark.anyio
async def test_health_does_not_expose_secrets() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/healthz")
    assert response.status_code == 200
    assert "device-secret" not in response.text


@pytest.mark.anyio
async def test_frame_requires_authentication() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/v1/devices/home-display/frame")
    assert response.status_code == 401


@pytest.mark.anyio
async def test_editor_uses_ingress_relative_api_urls() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
    assert response.status_code == 200
    assert "api('api/editor/config')" in response.text
    assert "fetch('/api/editor/config')" not in response.text
    assert "Save and publish" in response.text
    assert "display checks for changes every 10 seconds" in response.text
    assert "Request failed:" in response.text
    assert "Add content" in response.text
    assert "Image file" in response.text
    assert "font_family" in response.text
    assert "Noto Serif Display" in response.text
    assert 'max="180"' in response.text
    assert "addHeadline()" in response.text
    assert "applyTemplate('editorial')" in response.text


def test_frame_cache_key_expires_with_poll_interval() -> None:
    config = {"indoor_temperature_entity": "sensor.visible"}
    states = {"sensor.visible": {"state": "21"}, "sensor.hidden": {"state": "off"}}
    first = main_module._snapshot_key(config, states, datetime(2026, 7, 25, 18, 42, tzinfo=ZoneInfo("Europe/Berlin")))
    same_bucket = main_module._snapshot_key(config, states, datetime(2026, 7, 25, 18, 49, tzinfo=ZoneInfo("Europe/Berlin")))
    next_bucket = main_module._snapshot_key(config, states, datetime(2026, 7, 25, 18, 52, tzinfo=ZoneInfo("Europe/Berlin")))
    hidden_change = main_module._snapshot_key(config, {**states, "sensor.hidden": {"state": "on"}}, datetime(2026, 7, 25, 18, 42, tzinfo=ZoneInfo("Europe/Berlin")))
    visible_change = main_module._snapshot_key(config, {**states, "sensor.visible": {"state": "22"}}, datetime(2026, 7, 25, 18, 42, tzinfo=ZoneInfo("Europe/Berlin")))
    assert first == same_bucket
    assert first != next_bucket
    assert first == hidden_change
    assert first != visible_change


@pytest.mark.anyio
async def test_frame_etag_and_fake_home_assistant_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_home_assistant(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/states"
        assert request.headers["authorization"] == "Bearer ha-secret"
        return httpx.Response(
            200,
            json=[
                {
                    "entity_id": "sensor.example_temperature",
                    "state": "21.5",
                    "attributes": {"unit_of_measurement": "C"},
                }
            ],
        )

    monkeypatch.setattr(main_module, "cached_frame", None)
    monkeypatch.setattr(main_module, "cached_snapshot", None)
    monkeypatch.setattr(main_module, "sequence", 0)
    monkeypatch.setattr(main_module, "_save_cached", lambda frame: None)
    monkeypatch.setattr(
        main_module,
        "ha_client",
        HomeAssistantClient(
            "http://fake-home-assistant",
            "ha-secret",
            transport=httpx.MockTransport(fake_home_assistant),
        ),
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.get(
            "/v1/devices/home-display/frame",
            headers={"Authorization": "Bearer device-secret"},
        )
        second = await client.get(
            "/v1/devices/home-display/frame",
            headers={
                "Authorization": "Bearer device-secret",
                "If-None-Match": first.headers["etag"],
            },
        )

    assert first.status_code == 200
    assert decode(first.content).sequence == 1
    assert b"ha-secret" not in first.content
    assert first.headers["x-refresh-interval-seconds"] == "600"
    assert second.status_code == 304
    assert second.headers["etag"] == first.headers["etag"]


@pytest.mark.anyio
async def test_cached_frame_survives_home_assistant_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    cached = Frame(bytes(PAYLOAD_LENGTH), sequence=42)

    async def unavailable() -> dict:
        raise HomeAssistantError("fake outage")

    class FakeClient:
        async def fetch_states(self) -> dict:
            return await unavailable()

    monkeypatch.setattr(main_module, "cached_frame", cached)
    monkeypatch.setattr(main_module, "ha_client", FakeClient())

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/v1/devices/home-display/frame",
            headers={"Authorization": "Bearer device-secret"},
        )

    assert response.status_code == 200
    assert decode(response.content) == cached


@pytest.mark.anyio
async def test_editor_config_entities_and_preview(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_states() -> dict:
        return {
            "sensor.example_temperature": {
                "entity_id": "sensor.example_temperature",
                "state": "22",
                "attributes": {"friendly_name": "Living room", "unit_of_measurement": "°C"},
            }
        }

    class FakeClient:
        async def fetch_states(self) -> dict:
            return await fake_states()

    saved: list[dict] = []
    original_config = main_module.dashboard_config
    monkeypatch.setattr(main_module, "ha_client", FakeClient())
    monkeypatch.setattr(Settings, "save_dashboard", lambda self, value: saved.append(value))
    payload = {"title": "Edited", "layout": {"blocks": [{"type": "text", "text": "Hello"}]}}

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            config = await client.get("/api/editor/config")
            entities = await client.get("/api/editor/entities")
            update = await client.put("/api/editor/config", json=payload)
            preview = await client.post("/api/editor/preview", json=payload)

        assert config.status_code == 200
        assert entities.status_code == 200
        assert entities.json()[0]["entity_id"] == "sensor.example_temperature"
        assert update.status_code == 200
        assert saved == [payload]
        assert preview.status_code == 200
        assert preview.headers["content-type"] == "image/png"
    finally:
        main_module.dashboard_config = original_config


@pytest.mark.anyio
async def test_editor_validates_rich_layout_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    valid = {
        "layout": {
            "blocks": [
                {
                    "type": "image",
                    "image_data": "data:image/png;base64,iVBORw0KGgo=",
                    "fit": "contain",
                    "threshold": 160,
                },
                {
                    "type": "clock",
                    "font_family": "mono",
                    "align": "right",
                    "valign": "middle",
                },
                {
                    "type": "icon",
                    "icon_name": "partly-cloudy",
                    "card_style": "filled",
                    "corner_radius": 8,
                },
                {
                    "type": "text",
                    "text": "Large headline",
                    "font_family": "display",
                    "font_size": 180,
                },
            ]
        }
    }
    invalid = {"layout": {"blocks": [{"type": "icon", "icon_name": "made-up"}]}}
    original_config = main_module.dashboard_config
    monkeypatch.setattr(Settings, "save_dashboard", lambda self, value: None)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            valid_response = await client.put("/api/editor/config", json=valid)
            invalid_response = await client.put("/api/editor/config", json=invalid)
        assert valid_response.status_code == 200
        assert invalid_response.status_code == 400
    finally:
        main_module.dashboard_config = original_config


@pytest.mark.anyio
async def test_editor_status_manual_refresh_and_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeClient:
        async def fetch_states(self) -> dict:
            return {}

    original_settings = main_module.settings
    original_pending = main_module.force_refresh_requested
    original_last_request = main_module.last_device_request_at
    saved_intervals: list[int] = []
    monkeypatch.setattr(main_module, "ha_client", FakeClient())
    monkeypatch.setattr(Settings, "save_poll_interval", lambda self, value: saved_intervals.append(value))
    main_module.last_device_request_at = None
    main_module.force_refresh_requested = False

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            status = await client.get("/api/editor/status")
            refresh = await client.post("/api/editor/refresh")
            pending = await client.get("/api/editor/status")
            update = await client.put("/api/editor/settings", json={"poll_interval_seconds": 300})
            updated = await client.get("/api/editor/status")

        assert status.status_code == 200
        assert status.json()["device_status"] == "waiting"
        assert refresh.status_code == 200
        assert pending.json()["manual_refresh_pending"] is True
        assert update.status_code == 200
        assert saved_intervals == [300]
        assert updated.json()["poll_interval_seconds"] == 300
    finally:
        main_module.settings = original_settings
        main_module.force_refresh_requested = original_pending
        main_module.last_device_request_at = original_last_request
