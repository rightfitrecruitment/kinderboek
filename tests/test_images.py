"""Tests voor afbeeldingen: importeren, herkomst, status en de bestandsopslag."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import jpeg_bytes, png_bytes

from kinderboek.core import Backend, Project, ValidationError
from kinderboek.core.filestore import FileStore, inspect_image


@pytest.fixture
def world(backend: Backend, project: Project) -> dict[str, int]:
    mila = backend.bible.create_entity(project.id, "character", "Mila")
    scene = backend.scenes.create(project.id, "Wakker worden", entity_ids=[mila.id])
    prompt = backend.prompts.create(project.id, "Scène 1", "Een meisje wordt wakker", scene_id=scene.id)
    return {
        "mila": mila.id,
        "scene": scene.id,
        "prompt_version": backend.prompts.versions(prompt.id)[0].id,
    }


# ------------------------------------------------------------------ importeren


def test_import_reference_stores_file_and_links(backend: Backend, project: Project, world: dict[str, int]) -> None:
    data = png_bytes("red", (120, 90))
    image = backend.images.import_reference(
        project.id, data, "C:\\Users\\anna\\Desktop\\mila.png", title="Mila van voren", entity_ids=[world["mila"]]
    )

    assert (image.kind, image.status, image.scene_id) == ("reference", None, None)
    assert (image.width, image.height, image.byte_size) == (120, 90, len(data))
    assert (image.file_ext, image.mime_type) == ("png", "image/png")
    assert image.original_filename == "mila.png"  # alleen de naam, geen pad van de computer
    assert image.entity_ids == (world["mila"],)
    assert backend.images.path(image).read_bytes() == data


def test_import_generated_records_provenance(backend: Backend, project: Project, world: dict[str, int]) -> None:
    scene_before = backend.scenes.get(world["scene"])
    image = backend.images.import_generated(
        project.id,
        png_bytes("blue"),
        "resultaat.png",
        scene_id=world["scene"],
        prompt_version_id=world["prompt_version"],
        generator="Extern programma X",
        generation_settings={"seed": 7, "aspect": "1:1"},
    )
    assert image.status == "candidate"
    assert image.prompt_version_id == world["prompt_version"]
    assert image.generator == "Extern programma X"
    assert image.generation_settings == {"seed": "7", "aspect": "1:1"}
    # De scèneversie van het moment van importeren ligt vast...
    assert image.scene_version_id == scene_before.version_id

    # ...en verandert niet mee als de scène daarna wordt aangepast.
    backend.scenes.update(world["scene"], "Wakker worden", "nieuwe tekst", "", [world["mila"]])
    assert backend.images.get(image.id).scene_version_id == scene_before.version_id


def test_failed_generation_can_be_kept_as_rejected(backend: Backend, project: Project, world: dict[str, int]) -> None:
    image = backend.images.import_generated(
        project.id, png_bytes("black"), scene_id=world["scene"], status="rejected", notes="zes vingers"
    )
    assert image.status == "rejected" and image.notes == "zes vingers"
    assert image in backend.images.list(project.id, status="rejected")


def test_invalid_files_are_refused_and_leave_nothing_behind(backend: Backend, project: Project) -> None:
    for bad in (b"", b"dit is geen plaatje", png_bytes()[:40]):
        with pytest.raises(ValidationError):
            backend.images.import_reference(project.id, bad, "x.png")
    assert backend.images.list(project.id) == []
    assert not any(backend.files.files_dir.rglob("*.png"))


def test_extension_comes_from_content_not_from_filename(backend: Backend, project: Project) -> None:
    image = backend.images.import_reference(project.id, jpeg_bytes(), "../../etc/passwd.png")
    assert (image.file_ext, image.mime_type, image.original_filename) == ("jpg", "image/jpeg", "passwd.png")
    assert backend.images.path(image).parent.parent == backend.files.files_dir


def test_same_file_twice_is_refused_but_stored_once(backend: Backend, project: Project, world: dict[str, int]) -> None:
    data = png_bytes("green")
    first = backend.images.import_generated(project.id, data, scene_id=world["scene"])
    with pytest.raises(ValidationError, match=f"#{first.id}"):
        backend.images.import_generated(project.id, data, scene_id=world["scene"])

    # Hetzelfde bestand als referentie of in een ander project mag wel; op schijf staat het één keer.
    backend.images.import_reference(project.id, data)
    other = backend.projects.create("Ander boek")
    backend.images.import_generated(other.id, data)
    assert len(list(backend.files.files_dir.rglob("*.png"))) == 1

    # Na archiveren van het eerste beeld mag het opnieuw.
    backend.images.set_archived(first.id, True)
    backend.images.import_generated(project.id, data, scene_id=world["scene"])


def test_links_must_stay_inside_the_project(backend: Backend, project: Project, world: dict[str, int]) -> None:
    other = backend.projects.create("Ander boek")
    foreign_entity = backend.bible.create_entity(other.id, "character", "Vreemde")
    foreign_scene = backend.scenes.create(other.id, "Vreemde scène")
    foreign_prompt = backend.prompts.create(other.id, "Vreemd", "x")
    foreign_version = backend.prompts.versions(foreign_prompt.id)[0]

    with pytest.raises(ValidationError, match="ander project"):
        backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[foreign_entity.id])
    with pytest.raises(ValidationError, match="ander project"):
        backend.images.import_generated(project.id, png_bytes("red"), scene_id=foreign_scene.id)
    with pytest.raises(ValidationError, match="ander project"):
        backend.images.import_generated(project.id, png_bytes("red"), prompt_version_id=foreign_version.id)
    assert backend.images.list(project.id) == []


# ------------------------------------------------------------ status en beheer


def test_only_one_image_per_scene_is_selected(backend: Backend, project: Project, world: dict[str, int]) -> None:
    first = backend.images.import_generated(project.id, png_bytes("red"), scene_id=world["scene"])
    second = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=world["scene"])

    backend.images.set_status(first.id, "selected")
    backend.images.set_status(second.id, "selected")  # kiest de tweede, de eerste wordt weer kandidaat

    assert backend.images.get(first.id).status == "candidate"
    assert backend.images.get(second.id).status == "selected"
    assert backend.projects.events(project.id)[0].details["replaces_image_id"] == first.id

    third = backend.images.import_generated(project.id, png_bytes("green"), scene_id=world["scene"], status="selected")
    assert backend.images.get(second.id).status == "candidate" and third.status == "selected"


def test_selecting_requires_a_scene_and_a_generated_image(backend: Backend, project: Project) -> None:
    loose = backend.images.import_generated(project.id, png_bytes("red"))
    reference = backend.images.import_reference(project.id, png_bytes("blue"))
    with pytest.raises(ValidationError, match="scène"):
        backend.images.set_status(loose.id, "selected")
    with pytest.raises(ValidationError):
        backend.images.set_status(reference.id, "rejected")
    with pytest.raises(ValidationError):
        backend.images.set_status(loose.id, "onbekend")


def test_archiving_a_selected_image_frees_the_slot(backend: Backend, project: Project, world: dict[str, int]) -> None:
    chosen = backend.images.import_generated(project.id, png_bytes("red"), scene_id=world["scene"], status="selected")
    archived = backend.images.set_archived(chosen.id, True)
    assert archived.is_archived and archived.status == "candidate"
    assert backend.images.list(project.id) == []
    assert [image.id for image in backend.images.list(project.id, include_archived=True)] == [chosen.id]
    assert backend.images.file_exists(archived)  # het bestand blijft bestaan
    with pytest.raises(ValidationError):
        backend.images.set_status(chosen.id, "selected")


def test_provenance_can_be_corrected_and_is_logged(backend: Backend, project: Project, world: dict[str, int]) -> None:
    other_scene = backend.scenes.create(project.id, "De tuin")
    image = backend.images.import_generated(project.id, png_bytes("red"), scene_id=world["scene"], status="selected")

    moved = backend.images.update_provenance(
        image.id,
        scene_id=other_scene.id,
        prompt_version_id=world["prompt_version"],
        generator="Programma Y",
        generation_settings={"seed": "3"},
    )
    assert moved.scene_id == other_scene.id
    assert moved.scene_version_id == backend.scenes.get(other_scene.id).version_id
    assert moved.status == "candidate"  # 'gekozen' gold voor de oude scène
    details = backend.projects.events(project.id)[0].details
    assert details["scene_id"] == {"old": world["scene"], "new": other_scene.id}
    assert details["generator"] == {"old": "", "new": "Programma Y"}


def test_reference_links_and_details_can_be_edited(backend: Backend, project: Project, world: dict[str, int]) -> None:
    lamp = backend.bible.create_entity(project.id, "object", "Sterrenlamp")
    style = backend.bible.save_singleton(project.id, "style", {"medium": "aquarel"})
    image = backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[world["mila"]])

    relinked = backend.images.set_entities(image.id, [lamp.id, style.id])
    assert relinked.entity_ids == tuple(sorted([lamp.id, style.id]))
    renamed = backend.images.update_details(image.id, title="Lamp en stijl", notes="van opzij")
    assert (renamed.title, renamed.notes) == ("Lamp en stijl", "van opzij")

    generated = backend.images.import_generated(project.id, png_bytes("blue"))
    with pytest.raises(ValidationError):
        backend.images.set_entities(generated.id, [lamp.id])


def test_generated_image_can_become_a_reference(backend: Backend, project: Project, world: dict[str, int]) -> None:
    generated = backend.images.import_generated(
        project.id, png_bytes("red"), scene_id=world["scene"], prompt_version_id=world["prompt_version"], title="Mila"
    )
    reference = backend.images.add_reference_from(generated.id, [world["mila"]])

    assert (reference.kind, reference.sha256, reference.title) == ("reference", generated.sha256, "Mila")
    assert reference.prompt_version_id == world["prompt_version"]  # herkomst gaat mee
    assert reference.entity_ids == (world["mila"],)
    assert len(list(backend.files.files_dir.rglob("*.png"))) == 1  # geen kopie van het bestand


def test_for_entity_returns_references_then_scene_images_in_book_order(
    backend: Backend, project: Project, world: dict[str, int]
) -> None:
    second_scene = backend.scenes.create(project.id, "De tuin", entity_ids=[world["mila"]])
    without_mila = backend.scenes.create(project.id, "Lege kamer")
    reference = backend.images.import_reference(project.id, png_bytes("red"), entity_ids=[world["mila"]])
    late = backend.images.import_generated(project.id, png_bytes("blue"), scene_id=second_scene.id)
    early = backend.images.import_generated(project.id, png_bytes("green"), scene_id=world["scene"])
    backend.images.import_generated(project.id, png_bytes("black"), scene_id=without_mila.id)

    assert [image.id for image in backend.images.for_entity(world["mila"])] == [reference.id, early.id, late.id]


# --------------------------------------------------------------- bestandsopslag


def test_filestore_is_content_addressed_and_immutable(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    data = png_bytes("red")
    first, second = store.put_image(data), store.put_image(data)

    assert first.is_new and not second.is_new
    assert first.sha256 == second.sha256 and len(first.sha256) == 64
    assert store.path(first.sha256, first.ext).name == f"{first.sha256}.png"
    assert store.read(first.sha256, first.ext) == data
    assert store.check(first.sha256, first.ext) == "ok"


def test_filestore_detects_missing_and_corrupt_files(backend: Backend, project: Project) -> None:
    good = backend.images.import_reference(project.id, png_bytes("red"))
    gone = backend.images.import_reference(project.id, png_bytes("blue"))
    damaged = backend.images.import_reference(project.id, png_bytes("green"))
    assert backend.check_integrity() == []

    backend.images.path(gone).unlink()
    backend.images.path(damaged).write_bytes(b"kapot")

    problems = dict((image.id, problem) for image, problem in backend.images.file_problems(project.id))
    assert problems == {gone.id: "missing", damaged.id: "corrupt"}
    assert good.id not in problems
    assert len(backend.check_integrity()) == 2


def test_filestore_rejects_unsafe_references(tmp_path: Path) -> None:
    store = FileStore(tmp_path)
    for sha256, ext in (("../../etc/passwd", "png"), ("a" * 64, "exe"), ("A" * 64, "png"), ("a" * 63, "png")):
        with pytest.raises(ValidationError):
            store.path(sha256, ext)


def test_preview_is_smaller_and_cached(backend: Backend, project: Project) -> None:
    big = backend.images.import_reference(project.id, png_bytes("red", (1200, 600)))
    small = backend.images.import_reference(project.id, png_bytes("blue", (100, 50)))

    preview = backend.images.preview(big, 300)
    assert preview != backend.images.path(big) and preview.is_file()
    assert inspect_image(preview.read_bytes())[1:] == (300, 150)
    assert backend.images.preview(big, 300) == preview  # tweede keer uit de cache

    assert backend.images.preview(small, 300) == backend.images.path(small)  # al klein genoeg


def test_unsupported_image_format_is_refused(tmp_path: Path) -> None:
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (10, 10), "red").save(buffer, "GIF")
    with pytest.raises(ValidationError, match="niet ondersteund"):
        FileStore(tmp_path).put_image(buffer.getvalue())
