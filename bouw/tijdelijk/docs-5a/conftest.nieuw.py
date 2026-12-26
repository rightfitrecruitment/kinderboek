"""Gedeelde fixtures voor alle tests.

Elke test krijgt een eigen, lege datamap (``tmp_path`` van pytest). Tests raken dus nooit
de echte data in ``data/`` en beïnvloeden elkaar niet.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from kinderboek.core import Backend, Project


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture(scope="session")
def empty_data(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Een lege datamap waarin alle migraties al zijn gedraaid: één keer per testreeks gemaakt.

    Alleen om tijd te sparen (een database vanaf nul kost meer dan de meeste tests zelf). Niemand schrijft erin: elke
    test krijgt een eigen kopie. Tests over de migraties zelf maken hun datamap zelf, vanaf nul.
    """
    folder = tmp_path_factory.mktemp("lege-datamap") / "data"
    Backend(folder)
    return folder


@pytest.fixture
def backend(data_dir: Path, empty_data: Path) -> Backend:
    shutil.copytree(empty_data, data_dir)
    return Backend(data_dir)


@pytest.fixture
def project(backend: Backend) -> Project:
    return backend.projects.create("Mila en de verdwenen ster", "Fictief testproject")
