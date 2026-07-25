from pathlib import Path

import yaml


ROOT = Path(__file__).parents[2]
RESERVED_NAMES = {"index.md", "log.md"}
GENERATED_DIRS = {
    ".git",
    ".pio",
    ".pytest_cache",
    ".test-deps",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
}


def _frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path} is missing OKF frontmatter"
    _, metadata, _ = text.split("---\n", 2)
    parsed = yaml.safe_load(metadata)
    assert isinstance(parsed, dict), f"{path} frontmatter is not a mapping"
    assert isinstance(parsed.get("type"), str) and parsed["type"].strip()
    return parsed


def test_markdown_bundle_conforms_to_okf() -> None:
    markdown_files = sorted(
        path
        for path in ROOT.rglob("*.md")
        if not any(part in GENERATED_DIRS for part in path.relative_to(ROOT).parts)
    )
    assert markdown_files

    for path in markdown_files:
        if path.name in RESERVED_NAMES:
            continue
        _frontmatter(path)


def test_root_index_declares_okf_version_when_present() -> None:
    index_path = ROOT / "index.md"
    if index_path.exists():
        metadata = _frontmatter(index_path)
        assert metadata["okf_version"] == "0.1"
