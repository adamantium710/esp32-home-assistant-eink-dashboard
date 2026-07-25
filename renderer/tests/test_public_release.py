from __future__ import annotations

import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PRIVATE_IPV4 = re.compile(
    rb"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    rb"192\.168\.\d{1,3}\.\d{1,3}|"
    rb"172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)
EXCLUDED_PREFIXES = (".git/", "node_modules/", ".test-deps/", ".pytest_cache/")
EXCLUDED_NAMES = {".env", "secrets.h"}


def repository_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    paths = (item.decode("utf-8") for item in result.stdout.split(b"\0") if item)
    return [
        ROOT / item
        for item in paths
        if not item.startswith(EXCLUDED_PREFIXES) and Path(item).name not in EXCLUDED_NAMES
    ]


def test_publishable_files_do_not_contain_private_network_addresses() -> None:
    offenders: list[str] = []
    for path in repository_files():
        if path.is_file() and PRIVATE_IPV4.search(path.read_bytes()):
            offenders.append(path.relative_to(ROOT).as_posix())
    assert offenders == [], f"private network addresses found in publishable files: {offenders}"


def test_private_runtime_files_are_ignored() -> None:
    candidates = [
        ".env",
        "firmware/include/secrets.h",
        "data/dashboard.yaml",
        "renderer/data/dashboard.yaml",
        "homeassistant-addon/eink_dashboard/renderer/data/dashboard.yaml",
        "node_modules/example.js",
        "ha-home.png",
        "release.zip",
    ]
    result = subprocess.run(
        ["git", "check-ignore", "--stdin"],
        cwd=ROOT,
        input=("\n".join(candidates) + "\n").encode(),
        check=False,
        capture_output=True,
    )
    ignored = {line.decode() for line in result.stdout.splitlines()}
    assert ignored == set(candidates)


def test_example_configuration_contains_placeholders_only() -> None:
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    firmware_example = (ROOT / "firmware/include/secrets.h.example").read_text(encoding="utf-8")
    assert "replace-with-" in env_example
    assert "replace-with-" in firmware_example
    assert not PRIVATE_IPV4.search(env_example.encode())
    assert not PRIVATE_IPV4.search(firmware_example.encode())
