"""Extra integriteitstests uit de analyse van de geparkeerde stresstests (ronde 2).

Elke test hier bewaakt een regel waar eerder geen enkele test op lette (een "overlevende mutant":
de code kon kapot zonder dat een test het zag), of een fout die bij de analyse van
``tests/adversarial`` is gevonden en meteen is opgelost. Uitleg per punt: docs/ADVERSARIAL-ANALYSE.md.

Uitsluitend fictieve gegevens.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from itertools import count
from pathlib import Path

import pytest
from helpers import png_bytes

from kinderboek.core import Backend, KinderboekError, Project, ValidationError
from kinderboek.core import backend as backend_module
from kinderboek.core.models import Event
from kinderboek.engine.printspec import DEFAULT_SPEC

#: De melding van de triggers images_rejected_file_not_selected en images_rejected_file_not_reused.
REJECTED_FILE_MESSAGE = (
    "images: precies dit bestand is in dit project afgekeurd; het komt pas terug na een nieuwe, positieve"
    " beoordeling"
)

_colors = count(1)


def new_png() -> bytes:
    """Elke aanroep een ander klein PNG-bestand (andere kleur, dus een andere hash)."""
    number = next(_colors)
    return png_bytes((number % 256, (number * 7) % 256, (number * 13) % 256))


def raw(backend: Backend) -> sqlite3.Connection:
    """Een kale verbinding buiten de services om, zoals een los script die zou gebruiken."""
    return sqlite3.connect(backend.db.path, isolation_level=None)


def refused(backend: Backend, sql: str, params: tuple = ()) -> str:
    """De database moet deze opdracht weigeren; geeft de melding terug."""
    with closing(raw(backend)) as conn:
        try:
            conn.execute(sql, params)
        except sqlite3.IntegrityError as exc:
            return str(exc)
    raise AssertionError(f"De database had dit moeten weigeren: {sql} {params!r}")


def accepted(backend: Backend, sql: str, params: tuple = ()) -> None:
    with closing(raw(backend)) as conn:
        conn.execute(sql, params)


def logged(backend: Backend, project_id: int, action: str) -> list[Event]:
    """De logregels van één soort, de oudste eerst."""
    return [event for event in reversed(backend.projects.events(project_id, limit=10_000)) if event.action == action]


def flip_middle_byte(path: Path) -> None:
    """Beschadig een bestand zonder dat de grootte verandert (de lastigste soort schade)."""
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 0xFF
    path.write_bytes(bytes(data))


SELECT_SQL = "UPDATE images SET status = 'selected' WHERE id = ?"


# ============================================================================
# N2. De database houdt een afgekeurd bestand buiten het boek (trigger images_rejected_file_not_selected)
# ============================================================================


def test_an_archived_rejected_image_still_keeps_its_file_out_of_the_book_in_the_database(
    backend: Backend, project: Project
) -> None:
    """Archiveren is opruimen, geen nieuwe beoordeling: ook dan mag een kopie van het bestand niet gekozen worden.

    Zet trigger images_rejected_file_not_selected (migratie 0004) vast voor een afgekeurd beeld dat
    daarna is gearchiveerd. Een trigger die gearchiveerde beelden overslaat, laat deze test vallen.
    """
    garden = backend.scenes.create(project.id, "De tuin")
    forest = backend.scenes.create(project.id, "Het bos")
    data = new_png()
    original = backend.images.import_generated(project.id, data, "tuin.png", scene_id=garden.id)
    backend.images.set_status(original.id, "rejected")
    shelved = backend.images.set_archived(original.id, True)
    assert (shelved.status, shelved.is_archived) == ("rejected", True)
    copy = backend.images.import_generated(project.id, data, "bos.png", scene_id=forest.id)

    assert refused(backend, SELECT_SQL, (copy.id,)) == REJECTED_FILE_MESSAGE
    # De service past dezelfde regel toe en noemt het gearchiveerde beeld.
    with pytest.raises(ValidationError, match=f"#{original.id}, gearchiveerd"):
        backend.images.set_status(copy.id, "selected")
    assert backend.images.get(copy.id).status == "candidate"


def test_an_approval_given_before_the_rejection_does_not_bring_the_file_back_in_the_database(
    backend: Backend, project: Project
) -> None:
    """Alleen een positieve beoordeling van ná de laatste afkeuring telt, ook in de database.

    Zet de tijdsvoorwaarde van trigger images_rejected_file_not_selected (migratie 0004) vast: de
    goedkeuring moet een hoger logboeknummer hebben dan de afkeuring. Een trigger die alleen naar de
    nieuwste beoordeling kijkt en niet naar het moment, laat deze test vallen.
    """
    garden = backend.scenes.create(project.id, "De tuin")
    forest = backend.scenes.create(project.id, "Het bos")
    data = new_png()
    original = backend.images.import_generated(project.id, data, "tuin.png", scene_id=garden.id)
    backend.reviews.add_review(original.id, "approved", notes="Eerst goedgekeurd.")
    backend.images.set_status(original.id, "rejected")  # daarna toch afgekeurd
    copy = backend.images.import_generated(project.id, data, "bos.png", scene_id=forest.id)

    assert refused(backend, SELECT_SQL, (copy.id,)) == REJECTED_FILE_MESSAGE
    with pytest.raises(ValidationError, match=f"afbeelding #{original.id}\\)"):
        backend.images.set_status(copy.id, "selected")

    # Pas een nieuwe, positieve beoordeling ná de afkeuring haalt het bestand terug.
    backend.reviews.add_review(original.id, "approved", notes="Bij nader inzien toch goed.")
    accepted(backend, SELECT_SQL, (copy.id,))
    assert backend.images.get(copy.id).status == "selected"


# ============================================================================
# N3. Een herstelregel alleen in het logboek van een project dat het bestand gebruikte
# ============================================================================


def test_a_corrupt_file_repaired_through_a_project_that_never_used_it_is_logged_only_where_it_was_used(
    backend: Backend,
) -> None:
    """Regressie (N3): het beschadigde bestand van project A werd hersteld door een import in project B.

    Voor B is dat gewoon een eerste import. Vroeger kreeg B daarbij ook een regel "file.repaired" over
    een bestand dat B nooit had gebruikt. Bij een ontbrekend bestand ("missing") ging het al goed
    (zie test_integrity_services); nu geldt hetzelfde voor een beschadigd bestand ("corrupt").
    """
    first = backend.projects.create("Project A (fictief)")
    second = backend.projects.create("Project B (fictief)")
    data = new_png()
    damaged = backend.images.import_generated(first.id, data, "a.png")
    flip_middle_byte(backend.images.path(damaged))
    assert any(f"#{damaged.id}" in problem for problem in backend.check_integrity())

    new = backend.images.import_generated(second.id, data, "b.png", actor="tester")

    assert new.id != damaged.id and backend.images.path(damaged).read_bytes() == data
    [repair] = logged(backend, first.id, "file.repaired")
    assert (repair.subject_id, repair.actor, repair.details["image_ids"], repair.details["problem"]) == (
        damaged.id,
        "tester",
        [damaged.id],
        "corrupt",
    )
    # Voor B: geen herstelregel, wel de import zelf.
    assert logged(backend, second.id, "file.repaired") == []
    assert [event.subject_id for event in logged(backend, second.id, "image.imported")] == [new.id]
    assert backend.check_integrity() == []


# ============================================================================
# M2. De tweede leeg-controle bij het terugzetten van een back-up
# ============================================================================


def test_restore_stops_when_something_appears_in_the_target_just_before_copying(
    backend: Backend, project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """De controle "vlak voor het kopiëren" (core/backend.py, _restore_backup) houdt een gelijktijdige actie tegen.

    Tussen de eerste leeg-controle en het kopiëren wordt de back-up nagerekend. Zet iemand anders in
    die tijd iets in de doelmap, dan stopt het terugzetten: er komt niets bij en er gaat niets weg.
    Zonder de tweede controle werd de back-up gewoon naast het vreemde bestand teruggezet.
    """
    backend.images.import_generated(project.id, new_png(), "tuin.png")
    report = backend.create_backup()
    genuine = backend_module._inspect_backup
    target = tmp_path / "doel"

    def someone_else_meanwhile(backup_dir: Path):
        inspection = genuine(backup_dir)
        target.mkdir()
        (target / "van-een-ander.txt").write_text("niet van de back-up", encoding="utf-8")
        return inspection

    with monkeypatch.context() as patch:
        patch.setattr(backend_module, "_inspect_backup", someone_else_meanwhile)
        with pytest.raises(KinderboekError, match="Terugzetten kan alleen in een nieuwe, lege map"):
            Backend.restore_backup(report.path, target)
    assert [path.name for path in target.iterdir()] == ["van-een-ander.txt"]
    assert (target / "van-een-ander.txt").read_text(encoding="utf-8") == "niet van de back-up"

    # Hetzelfde als een tweede terugzetactie in die tijd dezelfde map vult: wat die neerzette blijft heel.
    other_target = tmp_path / "doel-2"
    first_call: list[Path] = []

    def other_restore_meanwhile(backup_dir: Path):
        inspection = genuine(backup_dir)
        if not first_call:
            first_call.append(backup_dir)
            assert Backend.restore_backup(report.path, other_target).ok
        return inspection

    with monkeypatch.context() as patch:
        patch.setattr(backend_module, "_inspect_backup", other_restore_meanwhile)
        with pytest.raises(KinderboekError, match="Terugzetten kan alleen in een nieuwe, lege map"):
            Backend.restore_backup(report.path, other_target)
    assert Backend(other_target).check_integrity() == []


# ============================================================================
# Uit de stresstests: het logboek mist een deel van de geschiedenis van een beeld
# ============================================================================


def test_archiving_a_selected_image_logs_that_it_is_no_longer_selected(backend: Backend, project: Project) -> None:
    """Regressie: archiveren zette een gekozen beeld stil terug naar kandidaat, zonder dat in het logboek.

    Het logboek is de enige geschiedenis van statuswijzigingen (tests/adversarial,
    test_archiving_a_selected_image_logs_the_status_change).
    """
    scene = backend.scenes.create(project.id, "De tuin")
    chosen = backend.images.import_generated(project.id, new_png(), "tuin.png", scene_id=scene.id, status="selected")

    archived = backend.images.set_archived(chosen.id, True, actor="tester")

    assert (archived.status, archived.is_archived) == ("candidate", True)
    [event] = logged(backend, project.id, "image.archived")
    assert (event.subject_id, event.actor, event.details) == (
        chosen.id,
        "tester",
        {"status": {"old": "selected", "new": "candidate"}},
    )
    # Verandert de status niet (een kandidaat archiveren, of terugzetten), dan staat er ook geen status in.
    candidate = backend.images.import_generated(project.id, new_png(), "tuin-2.png", scene_id=scene.id)
    backend.images.set_archived(candidate.id, True)
    backend.images.set_archived(chosen.id, False)
    assert [(event.subject_id, event.details) for event in logged(backend, project.id, "image.archived")][1:] == [
        (candidate.id, {})
    ]
    assert [(event.subject_id, event.details) for event in logged(backend, project.id, "image.unarchived")] == [
        (chosen.id, {})
    ]


def test_moving_an_image_to_another_scene_logs_the_old_and_new_scene_version(
    backend: Backend, project: Project
) -> None:
    """Regressie: verhuizen overschreef de scèneversie van een beeld zonder de oude waarde te loggen.

    De scèneversie is herkomst: zonder logregel is nergens meer te zien voor welke versie van de
    scène het beeld gemaakt was (tests/adversarial, test_moving_an_image_logs_the_old_and_new_scene_version).
    """
    garden = backend.scenes.create(project.id, "De tuin", "eerste versie")
    forest = backend.scenes.create(project.id, "Het bos")
    image = backend.images.import_generated(project.id, new_png(), "tuin.png", scene_id=garden.id)
    backend.scenes.update(garden.id, "De tuin", "tweede versie", "", [])

    moved = backend.images.update_provenance(
        image.id, scene_id=forest.id, prompt_version_id=None, generator="", generation_settings=None
    )

    assert moved.scene_version_id == backend.scenes.get(forest.id).version_id
    [event] = logged(backend, project.id, "image.updated")
    assert event.details["scene_id"] == {"old": garden.id, "new": forest.id}
    assert event.details["scene_version_id"] == {"old": image.scene_version_id, "new": moved.scene_version_id}
    # Blijft de scène dezelfde, dan blijft ook de scèneversie staan en komt die niet in het logboek.
    backend.images.update_provenance(
        image.id, scene_id=forest.id, prompt_version_id=None, generator="Programma Y", generation_settings=None
    )
    assert logged(backend, project.id, "image.updated")[-1].details == {
        "generator": {"old": "", "new": "Programma Y"}
    }
    assert backend.images.get(image.id).scene_version_id == moved.scene_version_id


# ============================================================================
# STR-V1. Archiveren of terugzetten kan alleen met ja of nee (True of False)
# ============================================================================

#: Geen ja of nee, al noemt Python ze "waar" of "onwaar". Vroeger gaven "0" en 0.5 bij beelden, prompts,
#: onderdelen en projecten de logregel "gearchiveerd" terwijl de rij actief bleef (en een gekozen beeld
#: werd stil weer kandidaat); 2, "nee", "" en None gaven daar in de ene richting een rauwe fout en deden
#: in de andere richting stilletjes niets. Een scène deed wat Python
#: "waar" of "onwaar" noemt ("0", 0.5, 2 en "nee" archiveerden; "" en None haalden terug). 0 en 1 werkten.
NOT_A_YES_OR_NO = [
    pytest.param("0", id="tekst-0"),
    pytest.param(0.5, id="half"),
    pytest.param(2, id="twee"),
    pytest.param(1, id="een"),
    pytest.param(0, id="nul"),
    pytest.param(None, id="niets"),
    pytest.param("", id="lege-tekst"),
    pytest.param("nee", id="tekst-nee"),
]


def whole_database(backend: Backend) -> dict[str, list[str]]:
    """Alle rijen van alle tabellen (als tekst, gesorteerd): om te bewijzen dat er niets is veranderd."""
    with backend.db.read() as conn:
        tables = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        return {
            table: sorted(repr(tuple(row)) for row in conn.execute(f'SELECT * FROM "{table}"'))  # noqa: S608
            for table in tables
        }


@pytest.mark.parametrize("value", NOT_A_YES_OR_NO)
def test_set_archived_takes_only_true_or_false_and_otherwise_changes_nothing(backend: Backend, value: object) -> None:
    """Regressie (STR-V1): ``set_archived(…, "0")`` schreef de logregel "gearchiveerd", maar de rij bleef actief.

    Een gekozen beeld raakte daarbij ook zijn plek in het boek kwijt, en elke herhaling gaf weer zo'n
    onware logregel. Nu weigert elke service met ``set_archived`` alles wat geen echte ``True`` of
    ``False`` is, in beide richtingen (archiveren en terugzetten), vóórdat er iets verandert.
    """
    active = backend.projects.create("Actief project (fictief)")
    garden = backend.scenes.create(active.id, "De tuin")
    forest = backend.scenes.create(active.id, "Het bos")
    chosen = backend.images.import_generated(active.id, new_png(), "tuin.png", scene_id=garden.id, status="selected")
    shelved_image = backend.images.import_generated(active.id, new_png(), "tuin-2.png", scene_id=garden.id)
    prompt = backend.prompts.create(active.id, "Tuin", "een zonnige tuin")
    shelved_prompt = backend.prompts.create(active.id, "Bos", "een donker bos")
    mila = backend.bible.create_entity(active.id, "character", "Mila")
    bram = backend.bible.create_entity(active.id, "character", "Bram")
    shelved_project = backend.projects.create("Gearchiveerd project (fictief)")
    backend.images.set_archived(shelved_image.id, True)
    backend.prompts.set_archived(shelved_prompt.id, True)
    backend.bible.set_archived(bram.id, True)
    backend.scenes.set_archived(forest.id, True)
    backend.projects.set_archived(shelved_project.id, True)
    calls = {
        "beeld archiveren": lambda: backend.images.set_archived(chosen.id, value),
        "beeld terugzetten": lambda: backend.images.set_archived(shelved_image.id, value),
        "prompt archiveren": lambda: backend.prompts.set_archived(prompt.id, value),
        "prompt terugzetten": lambda: backend.prompts.set_archived(shelved_prompt.id, value),
        "onderdeel archiveren": lambda: backend.bible.set_archived(mila.id, value),
        "onderdeel terugzetten": lambda: backend.bible.set_archived(bram.id, value),
        "scène archiveren": lambda: backend.scenes.set_archived(garden.id, value),
        "scène terugzetten": lambda: backend.scenes.set_archived(forest.id, value),
        "project archiveren": lambda: backend.projects.set_archived(active.id, value),
        "project terugzetten": lambda: backend.projects.set_archived(shelved_project.id, value),
    }
    before = whole_database(backend)

    for what, call in calls.items():
        with pytest.raises(ValidationError, match="kan alleen met ja of nee"):
            call()
            pytest.fail(f"{what} met {value!r} werd niet geweigerd")
        assert whole_database(backend) == before, f"{what} met {value!r} liet een spoor na"

    assert backend.images.get(chosen.id).status == "selected"
    assert backend.check_integrity() == []
    # Met een echte ja of nee gaat het gewoon, en zeggen de rij en het logboek hetzelfde.
    assert backend.images.set_archived(chosen.id, True).is_archived is True
    assert backend.images.set_archived(shelved_image.id, False).is_archived is False
    assert [event.action for event in backend.projects.events(active.id, limit=2)] == [
        "image.unarchived",
        "image.archived",
    ]


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("0", id="tekst-0"),
        pytest.param("nee", id="tekst-nee"),
        pytest.param(0.5, id="half"),
        pytest.param(1, id="een"),
        pytest.param(None, id="niets"),
    ],
)
def test_confirming_the_printer_dimensions_takes_only_true_or_false(backend: Backend, value: object) -> None:
    """Regressie (zelfde soort fout als STR-V1): ``save_print_spec(confirmed="0")`` legde de maten vast als bevestigd.

    Bevestigde maten zetten de definitieve export open. Dat mag alleen een mens verklaren, met een
    echte ja; de tekst "0" of "nee" telde tot nu toe ook als ja.
    """
    data = {
        "page_width_mm": DEFAULT_SPEC.page_width_mm,
        "page_height_mm": DEFAULT_SPEC.page_height_mm,
        "cover_base_width_mm": DEFAULT_SPEC.cover_base_width_mm,
        "cover_height_mm": DEFAULT_SPEC.cover_height_mm,
        "cover_wrap_mm": DEFAULT_SPEC.cover_wrap_mm,
    }
    source = "productpagina in de portal van de drukker (fictief)"
    before = whole_database(backend)

    with pytest.raises(ValidationError, match="Bevestigen kan alleen met ja of nee"):
        backend.books.save_print_spec(DEFAULT_SPEC.product_id, data, confirmed=value, source_note=source, actor="tester")

    assert whole_database(backend) == before  # geen versie, geen logregel
    # Met een echte ja of nee gaat het gewoon.
    unconfirmed = backend.books.save_print_spec(DEFAULT_SPEC.product_id, data, confirmed=False, source_note=source)
    confirmed = backend.books.save_print_spec(
        DEFAULT_SPEC.product_id, data, confirmed=True, source_note=source, actor="tester"
    )
    assert (unconfirmed.is_confirmed, confirmed.is_confirmed) == (False, True)


# ============================================================================
# Bij STR-V2. Een herstel van een bestand dat beelden gebruiken, staat altijd in het logboek
# ============================================================================

#: Invoer die een import pas ná het opslaan van het bestand liet stuklopen: (invoer, deel van de melding).
REFUSED_IMPORT_INPUT = [
    pytest.param({"generation_settings": ["seed", 1]}, "Instellingen moeten", id="instellingen-geen-namen"),
    pytest.param({"generation_settings": {"seed": "12\ud800"}}, "Een van de instellingen", id="instelling-half-teken"),
    pytest.param({"title": "Tuin \ud83d"}, "De titel", id="titel-half-teken"),
    pytest.param({"notes": "Mooi \ud83d"}, "De notitie", id="notitie-half-teken"),
    pytest.param({"filename": "tuin\ud800.png"}, "De bestandsnaam", id="bestandsnaam-half-teken"),
    pytest.param({"generator": "Programma \ud800"}, "Het programma", id="programma-half-teken"),
    pytest.param({"actor": "Medewerker \ud83d"}, "De naam van wie importeert", id="wie-half-teken"),
]


@pytest.mark.parametrize("importer", ["ander-project", "zelfde-project"])
@pytest.mark.parametrize(("bad_input", "message"), REFUSED_IMPORT_INPUT)
def test_an_import_refused_for_its_text_or_settings_leaves_a_damaged_file_alone(
    backend: Backend, importer: str, bad_input: dict, message: str
) -> None:
    """Regressie: zo'n import liep pas ná het opslaan van het bestand stuk, en herstelde dan zonder spoor.

    Het beschadigde bestand van een beeld in project A was dan al hersteld, maar de logregel over dat
    herstel verdween met de rest van de transactie. Bij instellingen die geen namen met waarden zijn
    kwam er een ValidationError, bij een half teken (een los surrogaat, zoals een afgekapte emoji) een
    rauwe UnicodeEncodeError. Nu wordt zo'n import geweigerd vóórdat het bestand wordt aangeraakt, ook
    als hij een dubbel is in project A zelf (dan zou hij alleen herstellen).
    """
    first = backend.projects.create("Project A (fictief)")
    second = backend.projects.create("Project B (fictief)")
    data = new_png()
    damaged = backend.images.import_generated(first.id, data, "a.png")
    path = backend.images.path(damaged)
    flip_middle_byte(path)
    broken = path.read_bytes()
    target = second if importer == "ander-project" else first
    options = {"filename": "b.png", **bad_input}
    filename = options.pop("filename")
    before = whole_database(backend)

    with pytest.raises(ValidationError, match=message):
        backend.images.import_generated(target.id, data, filename, **options)

    assert path.read_bytes() == broken  # niet stil hersteld
    assert whole_database(backend) == before  # geen rij, geen logregel
    assert any(f"#{damaged.id}" in problem for problem in backend.check_integrity())
    # Met goede invoer herstelt dezelfde import het bestand wél, en dat staat in het logboek van A.
    backend.images.import_generated(target.id, data, "b.png", actor="tester")
    assert path.read_bytes() == data
    [repair] = logged(backend, first.id, "file.repaired")
    assert (repair.details["problem"], repair.actor) == ("corrupt", "tester")
    assert backend.check_integrity() == []


def test_a_damaged_file_that_no_image_used_is_repaired_without_a_repair_row(backend: Backend) -> None:
    """Zet de afweging vast die bij N3 hoort (uitleg bij ``images._import_image``).

    Een bestand dat geen enkel beeld gebruikt, blijft alleen over na een import die ná het opslaan
    misliep (hier nagebootst door het bestand rechtstreeks in de opslag te zetten). Raakt zo'n bestand
    beschadigd en herstelt een gewone import het, dan is er geen project waarvoor dat herstel iets
    betekent: er komt nergens een regel "file.repaired". Vóór N3 (70b3d05) kreeg het importerende
    project er wel een, over een bestand dat het nooit had gebruikt.
    """
    first = backend.projects.create("Project A (fictief)")
    second = backend.projects.create("Project B (fictief)")
    data = new_png()
    leftover = backend.files.put_image(data)
    path = backend.files.path(leftover.sha256, leftover.ext)
    flip_middle_byte(path)
    assert backend.check_integrity() == []  # een bestand dat geen beeld gebruikt, wordt niet nagekeken

    image = backend.images.import_generated(first.id, data, "a.png")

    assert path.read_bytes() == data
    assert [logged(backend, project.id, "file.repaired") for project in (first, second)] == [[], []]
    assert [event.subject_id for event in logged(backend, first.id, "image.imported")] == [image.id]
    assert backend.check_integrity() == []
