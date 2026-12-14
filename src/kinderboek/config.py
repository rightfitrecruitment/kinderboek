"""Configuratie: waar staat de data van dit systeem?

Alle projectdata (database + afbeeldingen) staat in één map, de *datamap*.
Die map hoort niet in git. Je kiest hem zo:

1. Omgevingsvariabele ``KINDERBOEK_DATA_DIR`` (handig voor tests en later voor een server).
2. Anders: de map ``data/`` in de projectmap (als je vanuit de broncode werkt).
3. Anders: ``~/.kinderboek/data``.

Geheimen zoals API-sleutels komen hier later óók uit omgevingsvariabelen,
nooit uit de broncode.
"""

from __future__ import annotations

import os
from pathlib import Path

ENV_DATA_DIR = "KINDERBOEK_DATA_DIR"


def default_data_dir() -> Path:
    """Bepaal de datamap volgens de volgorde uit de module-uitleg."""
    from_env = os.environ.get(ENV_DATA_DIR, "").strip()
    if from_env:
        return Path(from_env).expanduser().resolve()

    # src/kinderboek/config.py -> parents[2] is de projectmap bij een broncode-installatie.
    project_root = Path(__file__).resolve().parents[2]
    if (project_root / "pyproject.toml").is_file():
        return project_root / "data"

    return Path.home() / ".kinderboek" / "data"
