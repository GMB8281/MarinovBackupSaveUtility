from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def icon_path(name: str) -> Path:
    return ASSETS_DIR / f"{name}.png"