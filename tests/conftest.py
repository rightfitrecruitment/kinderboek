"""Gedeelde fixtures voor alle tests.

Elke test krijgt een eigen, lege datamap (``tmp_path`` van pytest). Tests raken dus nooit
de echte data in ``data/`` en beïnvloeden elkaar niet.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kinderboek.core import Backend, Project


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def backend(data_dir: Path) -> Backend:
    return Backend(data_dir)


@pytest.fixture
def project(backend: Backend) -> Project:
    return backend.projects.create("Mila en de verdwenen ster", "Fictief testproject")
