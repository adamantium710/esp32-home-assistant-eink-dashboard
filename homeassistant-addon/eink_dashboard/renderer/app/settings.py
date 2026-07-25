from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

MIN_POLL_INTERVAL_SECONDS = 60
MAX_POLL_INTERVAL_SECONDS = 86400


@dataclass(frozen=True)
class Settings:
    ha_url: str
    ha_token: str
    device_id: str
    device_token: str
    timezone: str
    poll_interval_seconds: int
    config_path: Path
    data_path: Path
    editor_token: str

    @classmethod
    def from_env(cls) -> "Settings":
        data_path = Path(os.getenv("DATA_PATH", "/app/data"))
        poll_interval_seconds = int(os.getenv("POLL_INTERVAL_SECONDS", "600"))
        runtime_path = data_path / "settings.yaml"
        if runtime_path.exists():
            try:
                with runtime_path.open("r", encoding="utf-8") as handle:
                    runtime = yaml.safe_load(handle) or {}
                poll_interval_seconds = int(runtime.get("poll_interval_seconds", poll_interval_seconds))
            except (OSError, TypeError, ValueError, yaml.YAMLError):
                pass
        return cls(
            ha_url=os.getenv("HA_URL", "http://homeassistant.local:8123").rstrip("/"),
            ha_token=os.getenv("HA_TOKEN", ""),
            device_id=os.getenv("DEVICE_ID", "home-display"),
            device_token=os.getenv("DEVICE_TOKEN", ""),
            timezone=os.getenv("TIMEZONE", "UTC"),
            poll_interval_seconds=poll_interval_seconds,
            config_path=Path(os.getenv("CONFIG_PATH", "/app/config/dashboard.yaml")),
            data_path=data_path,
            editor_token=os.getenv("EDITOR_TOKEN", ""),
        )

    def load_dashboard(self) -> dict:
        override_path = self.data_path / "dashboard.yaml"
        source_path = override_path if override_path.exists() else self.config_path
        if not source_path.exists():
            return {"title": "Home"}
        with source_path.open("r", encoding="utf-8") as handle:
            document = yaml.safe_load(handle) or {}
        return document.get("dashboard", {}) or {}

    def save_dashboard(self, dashboard: dict) -> None:
        self.data_path.mkdir(parents=True, exist_ok=True)
        target = self.data_path / "dashboard.yaml"
        temporary = target.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            yaml.safe_dump({"dashboard": dashboard}, handle, sort_keys=False, allow_unicode=True)
        temporary.replace(target)

    def save_poll_interval(self, seconds: int) -> None:
        if not MIN_POLL_INTERVAL_SECONDS <= seconds <= MAX_POLL_INTERVAL_SECONDS:
            raise ValueError(
                f"poll interval must be between {MIN_POLL_INTERVAL_SECONDS} and {MAX_POLL_INTERVAL_SECONDS} seconds"
            )
        self.data_path.mkdir(parents=True, exist_ok=True)
        target = self.data_path / "settings.yaml"
        temporary = target.with_suffix(".tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            yaml.safe_dump({"poll_interval_seconds": seconds}, handle, sort_keys=False)
        temporary.replace(target)
