"""De kern van het systeem: opslag, versiebeheer en de Story Bible.

Belangrijkste regel: **deze map importeert nooit een interface-bibliotheek** (geen Streamlit,
geen webframework). Daardoor kan elke interface dezelfde kern gebruiken.

Gebruik van buitenaf loopt via ``Backend``:

    from kinderboek.core import Backend
    backend = Backend()
"""

from .backend import Backend, SystemInfo
from .errors import KinderboekError, NotFoundError, ValidationError
from .models import (
    Entity,
    EntityVersion,
    Event,
    ImageRecord,
    Issue,
    Project,
    ProjectStats,
    Prompt,
    PromptVersion,
    Review,
    Scene,
    SceneVersion,
    Snapshot,
)

__all__ = [
    "Backend",
    "Entity",
    "EntityVersion",
    "Event",
    "ImageRecord",
    "Issue",
    "KinderboekError",
    "NotFoundError",
    "Project",
    "ProjectStats",
    "Prompt",
    "PromptVersion",
    "Review",
    "Scene",
    "SceneVersion",
    "Snapshot",
    "SystemInfo",
    "ValidationError",
]
