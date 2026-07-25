from pathlib import Path


ROOT = Path(__file__).parents[2]
ADDON = ROOT / "homeassistant-addon" / "eink_dashboard"


def test_home_assistant_addon_contains_current_renderer_sources() -> None:
    for relative in (
        Path("requirements.txt"),
        Path("config/dashboard.yaml"),
        Path("renderer/app/ha.py"),
        Path("renderer/app/main.py"),
        Path("renderer/app/protocol.py"),
        Path("renderer/app/rendering.py"),
        Path("renderer/app/settings.py"),
        Path("renderer/app/__init__.py"),
        Path("renderer/app/editor.html"),
        Path("renderer/app/icons.py"),
    ):
        assert (ADDON / relative).read_bytes() == (ROOT / relative).read_bytes(), relative
