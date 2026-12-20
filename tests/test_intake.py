"""Tests voor bevestigde inzendingen van de vragenlijst (core/intake.py; ontwerp §4.3, A5).

Alle gegevens zijn fictief: een verzonnen kind, verzonnen bestelnummers.
"""

from __future__ import annotations

import json

import pytest

from kinderboek.core import Backend, NotFoundError, ValidationError
from kinderboek.core import intake as intake_module
from kinderboek.core.canonical import canonical_json, sha256_text
from kinderboek.core.intake import INTAKE_SOURCES, IntakeReceipt, IntakeService, IntakeSubmission
from kinderboek.core.models import Event

ACTOR = "Tester"  # fictieve medewerker


def payload(**changes: object) -> dict:
    """Een fictieve, bevestigde vragenlijst."""
    data: dict = {
        "contract_version": "1.0",
        "child": {"first_name": "Mila", "age": 5},
        "wishes": ["sterren", "een draak"],
        "dedication": "Voor Mila, van opa en oma.",
    }
    data.update(changes)
    return data


def receive(
    service: IntakeService,
    *,
    external_id: str = "ORDER-0001",
    version: int = 1,
    data: dict | None = None,
    source: str = "test",
    title: str = "Mila en de draak (fictief)",
    contract: str = "1.0",
    actor: str = ACTOR,
) -> IntakeReceipt:
    return service.receive(
        source=source,
        external_id=external_id,
        intake_version=version,
        contract_version=contract,
        payload=payload() if data is None else data,
        title=title,
        actor=actor,
    )


@pytest.fixture
def intake(backend: Backend) -> IntakeService:
    return IntakeService(backend.db)


def events(backend: Backend, project_id: int, action: str | None = None) -> list[Event]:
    """Het logboek van een project, het oudste eerst (eventueel alleen één soort regel)."""
    found = list(reversed(backend.projects.events(project_id, limit=1000)))
    return [event for event in found if action is None or event.action == action]


def counts(backend: Backend) -> tuple[int, int, int]:
    """Aantal projecten, inzendingen en logregels: om te zien dat een weigering niets achterlaat."""
    with backend.db.read() as conn:
        return tuple(
            int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in ("projects", "intake_submissions", "events")
        )


# ----------------------------------------------------------------------------
# De regels van het ontwerp (acceptatietests)
# ----------------------------------------------------------------------------


def test_new_identity_new_project(backend: Backend, intake: IntakeService) -> None:
    data = payload()
    receipt = receive(intake, data=data)

    assert receipt.created is True
    assert receipt.project_created is True
    submission = receipt.submission
    assert isinstance(submission, IntakeSubmission)
    assert (submission.source, submission.external_id, submission.intake_version) == ("test", "ORDER-0001", 1)
    assert submission.contract_version == "1.0"
    assert submission.payload == data
    assert submission.payload_sha256 == sha256_text(canonical_json(data))
    assert submission.received_by == ACTOR

    project = backend.projects.get(submission.project_id)
    assert project.title == "Mila en de draak (fictief)"
    assert project.status == "draft"
    assert [event.action for event in events(backend, project.id)] == ["project.created", "intake.received"]
    received = events(backend, project.id, "intake.received")[0]
    assert received.subject_type == "intake_submission"
    assert received.subject_id == submission.id
    assert received.actor == ACTOR
    # Geen persoonsgegevens in het logboek: het nummer alleen als hash, de inhoud alleen als hash.
    assert received.details == {
        "source": "test",
        "external_id_sha256": sha256_text("ORDER-0001"),
        "intake_version": 1,
        "contract_version": "1.0",
        "payload_sha256": submission.payload_sha256,
    }
    assert "ORDER-0001" not in json.dumps(received.details)
    assert "Mila" not in json.dumps(received.details)

    assert intake.get(submission.id) == submission
    assert intake.latest(project.id) == submission
    assert intake.for_project(project.id) == [submission]
    assert intake.for_identity("test", "ORDER-0001") == [submission]
    assert backend.check_integrity() == []


def test_duplicate_returns_existing(backend: Backend, intake: IntakeService) -> None:
    first = receive(intake)
    before = counts(backend)

    again = receive(intake)  # opnieuw versturen na een storing
    # Dezelfde inhoud met de velden in een andere volgorde is dezelfde inhoud (vaste JSON-schrijfwijze).
    reordered = receive(intake, data=dict(reversed(list(payload().items()))))

    for receipt in (again, reordered):
        assert receipt.created is False
        assert receipt.project_created is False
        assert receipt.submission == first.submission
    assert counts(backend) == before  # geen project, geen inzending en geen logregel erbij
    # Een andere titel of persoon verandert daar niets aan: de inzending zelf is gelijk.
    assert receive(intake, title="Andere titel", actor="Iemand anders").submission == first.submission
    assert counts(backend) == before


def test_same_identity_other_content_refused(backend: Backend, intake: IntakeService) -> None:
    first = receive(intake)
    project_id = first.submission.project_id
    projects, submissions, _ = counts(backend)

    with pytest.raises(ValidationError, match="hogere intakeversie"):
        receive(intake, data=payload(wishes=["een eenhoorn"]))

    assert counts(backend)[:2] == (projects, submissions)
    assert intake.for_identity("test", "ORDER-0001") == [first.submission]
    refused = events(backend, project_id, "intake.refused")
    assert len(refused) == 1
    assert refused[0].details["reason"] == "same_version_other_content"
    assert refused[0].details["intake_version"] == 1


def test_lower_version_refused_event(backend: Backend, intake: IntakeService) -> None:
    receive(intake, version=1)
    newest = receive(intake, version=3, data=payload(wishes=["een vuurtoren"])).submission
    projects, submissions, _ = counts(backend)

    with pytest.raises(ValidationError, match="versie 3"):
        receive(intake, version=2, data=payload(wishes=["een molen"]))

    assert counts(backend)[:2] == (projects, submissions)
    assert [item.intake_version for item in intake.for_identity("test", "ORDER-0001")] == [1, 3]
    assert intake.latest(newest.project_id) == newest
    refused = events(backend, newest.project_id, "intake.refused")
    assert len(refused) == 1
    event = refused[0]
    assert event.project_id == newest.project_id
    assert event.subject_type == "project"
    assert event.subject_id == newest.project_id
    assert event.actor == ACTOR
    assert event.details == {
        "reason": "lower_version",
        "source": "test",
        "external_id_sha256": sha256_text("ORDER-0001"),
        "intake_version": 2,
        "newest_version": 3,
        # Sinds de controle van C2 (bevinding M4) ook de aangeboden contractversie: een weigering kan daarover gaan.
        "contract_version": "1.0",
        "payload_sha256": sha256_text(canonical_json(payload(wishes=["een molen"]))),
    }
    assert "molen" not in json.dumps(event.details)  # de inhoud zelf staat er niet in
    # Ook versie 1 nog eens met dezelfde inhoud blijft een geldige herhaling (geen weigering).
    assert receive(intake, version=1).created is False


def test_higher_version_same_project(backend: Backend, intake: IntakeService) -> None:
    first = receive(intake).submission
    second = receive(intake, version=2, data=payload(wishes=["een vuurtoren"]), title="Wordt genegeerd")

    assert second.created is True
    assert second.project_created is False
    assert second.submission.project_id == first.project_id
    assert backend.projects.get(first.project_id).title == "Mila en de draak (fictief)"  # het project blijft
    assert [item.intake_version for item in intake.for_project(first.project_id)] == [1, 2]
    assert intake.latest(first.project_id) == second.submission
    # Een versie overslaan mag: de bron telt, niet deze service.
    fifth = receive(intake, version=5, data=payload(wishes=["een ballon"]))
    assert fifth.submission.project_id == first.project_id
    assert [event.action for event in events(backend, first.project_id)] == [
        "project.created",
        "intake.received",
        "intake.received",
        "intake.received",
    ]


def test_two_external_ids_never_merged(backend: Backend, intake: IntakeService) -> None:
    same = payload()
    first = receive(intake, external_id="ORDER-0001", data=same)
    second = receive(intake, external_id="ORDER-0002", data=same)  # tweede bestelling, zelfde antwoorden
    other_source = receive(intake, external_id="ORDER-0001", source="webshop", data=same)

    project_ids = {r.submission.project_id for r in (first, second, other_source)}
    assert len(project_ids) == 3
    assert all(r.project_created for r in (first, second, other_source))
    assert first.submission.payload_sha256 == second.submission.payload_sha256
    # Een nummer met een spatie is niet "bijna hetzelfde nummer": het wordt geweigerd, niet samengevoegd.
    with pytest.raises(ValidationError, match="spaties"):
        receive(intake, external_id="ORDER-0001 ")
    assert len(project_ids | {p.id for p in backend.projects.list()}) == 3


def test_completed_project_refuses_new_version(backend: Backend, intake: IntakeService) -> None:
    first = receive(intake).submission
    for status in ("in_production", "in_review", "completed"):
        backend.projects.update(first.project_id, status=status)

    with pytest.raises(ValidationError, match="afgerond"):
        receive(intake, version=2, data=payload(wishes=["een vuurtoren"]))
    assert intake.for_project(first.project_id) == [first]
    refused = events(backend, first.project_id, "intake.refused")
    assert [event.details["reason"] for event in refused] == ["project_locked"]
    # Precies dezelfde inzending nog eens is geen wijziging: die komt gewoon terug.
    assert receive(intake).submission == first

    # Na heropenen kan de nieuwe versie wel.
    backend.projects.reopen(first.project_id, "Ouder past de wensen aan (fictief).")
    accepted = receive(intake, version=2, data=payload(wishes=["een vuurtoren"]))
    assert accepted.created is True
    assert accepted.submission.project_id == first.project_id

    # Een gearchiveerd project ligt ook vast.
    other = receive(intake, external_id="ORDER-0002").submission
    backend.projects.set_archived(other.project_id, True)
    with pytest.raises(ValidationError, match="gearchiveerd"):
        receive(intake, external_id="ORDER-0002", version=2, data=payload(wishes=["een molen"]))
    assert intake.for_project(other.project_id) == [other]


# ----------------------------------------------------------------------------
# Foute invoer, herhaling, onderbreking, twee projecten naast elkaar
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"source": "shopify"}, "Onbekende bron"),
        ({"source": ""}, "niet leeg"),
        ({"source": 3}, "tekst"),
        ({"external_id": ""}, "niet leeg"),
        ({"external_id": "   "}, "niet leeg"),
        ({"external_id": " ORDER-1"}, "spaties"),
        ({"external_id": "ORDER\n1"}, "regeleinden"),
        ({"external_id": "X" * 201}, "hooguit 200"),
        ({"external_id": "ORDER-\ud800"}, "niet kan worden opgeslagen"),
        ({"external_id": None}, "tekst"),
        ({"contract": ""}, "niet leeg"),
        ({"contract": "2.0"}, "contractversie"),  # de inzending zegt 1.0
        ({"version": 0}, "intakeversie"),
        ({"version": -1}, "intakeversie"),
        ({"version": True}, "intakeversie"),
        ({"version": 1.0}, "intakeversie"),
        ({"version": "1"}, "intakeversie"),
        ({"version": 2**63}, "intakeversie"),
        ({"data": ["geen", "object"]}, "JSON-object"),
        ({"data": payload(wishes=("een", "tuple"))}, "geen gewone JSON"),
        ({"data": payload(scores={1: "x"})}, "geen gewone JSON"),
        ({"data": payload(age=float("nan"))}, "geen gewone JSON"),
        ({"data": payload(note="half teken \udc00")}, "geen gewone JSON"),
        ({"data": payload(wishes={"een", "verzameling"})}, "geen gewone JSON"),
        ({"data": payload(born=object())}, "geen gewone JSON"),
        ({"title": "   "}, "titel"),
        ({"actor": ""}, "doorgeeft"),
        ({"actor": None}, "doorgeeft"),
    ],
)
def test_receive_refuses_invalid_input(
    backend: Backend, intake: IntakeService, changes: dict, message: str
) -> None:
    before = counts(backend)
    with pytest.raises(ValidationError, match=message):
        receive(intake, **changes)
    assert counts(backend) == before


def test_payload_is_stored_exactly_and_can_be_recomputed(backend: Backend, intake: IntakeService) -> None:
    data = payload(notes="Één regel met accenten: café, naïef.", nested={"b": [1, 2.5, None, True], "a": {}})
    submission = receive(intake, data=data).submission
    with backend.db.read() as conn:
        row = conn.execute(
            "SELECT payload, payload_sha256 FROM intake_submissions WHERE id = ?", (submission.id,)
        ).fetchone()
    assert row["payload"] == canonical_json(data)
    assert sha256_text(row["payload"]) == row["payload_sha256"] == submission.payload_sha256
    assert intake.get(submission.id).payload == data
    # Zonder contractversie in de inhoud zelf geldt die van de aanbieding.
    bare = {"child": {"first_name": "Noor", "age": 7}}
    assert receive(intake, external_id="ORDER-0002", data=bare, contract="2.1").submission.contract_version == "2.1"


def test_crash_halfway_leaves_nothing_and_retry_works(
    backend: Backend, intake: IntakeService, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = intake_module.record_event

    def crash_on_receipt(conn, **kwargs):  # type: ignore[no-untyped-def]
        if kwargs["action"] == "intake.received":
            raise RuntimeError("stroom uitgevallen (gesimuleerd)")
        return real(conn, **kwargs)

    before = counts(backend)
    monkeypatch.setattr(intake_module, "record_event", crash_on_receipt)
    with pytest.raises(RuntimeError):
        receive(intake)
    assert counts(backend) == before  # ook het nieuwe project is teruggedraaid

    monkeypatch.setattr(intake_module, "record_event", real)
    receipt = receive(intake)
    assert receipt.created is True and receipt.project_created is True
    assert counts(backend) == (before[0] + 1, before[1] + 1, before[2] + 2)


def test_database_refusal_is_a_clean_input_error(
    backend: Backend, intake: IntakeService, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Weigert de database toch iets (hier: de service ziet een bestaande inzending over het hoofd), dan
    volgt een nette Nederlandse fout en is er niets opgeslagen, ook niet het nieuwe project."""
    receive(intake)
    before = counts(backend)
    monkeypatch.setattr(intake_module, "_for_identity", lambda conn, source, external_id: [])
    with pytest.raises(ValidationError, match="De database weigert deze inzending"):
        receive(intake)
    assert counts(backend) == before


def test_two_projects_side_by_side(backend: Backend, intake: IntakeService) -> None:
    mila = receive(intake, external_id="ORDER-0001").submission
    noor = receive(intake, external_id="ORDER-0002", data=payload(child={"first_name": "Noor", "age": 7})).submission
    mila2 = receive(intake, external_id="ORDER-0001", version=2, data=payload(wishes=["een vuurtoren"])).submission
    noor2 = receive(intake, external_id="ORDER-0002", version=2, data=payload(wishes=["een molen"])).submission
    with pytest.raises(ValidationError):
        receive(intake, external_id="ORDER-0001", version=1, data=payload(wishes=["anders"]))

    assert mila.project_id != noor.project_id
    assert [s.id for s in intake.for_project(mila.project_id)] == [mila.id, mila2.id]
    assert [s.id for s in intake.for_project(noor.project_id)] == [noor.id, noor2.id]
    assert len(events(backend, mila.project_id, "intake.refused")) == 1
    assert events(backend, noor.project_id, "intake.refused") == []
    assert backend.check_integrity() == []


def test_lookups(backend: Backend, intake: IntakeService) -> None:
    with pytest.raises(NotFoundError):
        intake.get(987_654)
    with pytest.raises(NotFoundError):
        intake.latest(987_654)
    with pytest.raises(NotFoundError):
        intake.for_project(987_654)
    assert intake.for_identity("test", "ORDER-9999") == []
    with pytest.raises(ValidationError, match="tekst"):
        intake.for_identity("test", ["ORDER-9999"])  # type: ignore[arg-type]
    handmade = backend.projects.create("Zonder inzending (fictief)")
    assert intake.latest(handmade.id) is None
    assert intake.for_project(handmade.id) == []
    assert set(INTAKE_SOURCES) == {"lab", "webshop", "test"}


# ----------------------------------------------------------------------------
# Na de onafhankelijke controle (controle-C2)
# ----------------------------------------------------------------------------


def test_same_version_other_contract_refused(backend: Backend, intake: IntakeService) -> None:
    """Bevinding M4 (controle-C2): dezelfde inzending (zonder contractversie in de inhoud) met een andere
    contractversie gaf stil de bestaande terug, alsof er niets anders was."""
    bare = {"child": {"first_name": "Mila", "age": 5}}
    first = receive(intake, data=bare, contract="1.1").submission
    before = counts(backend)[:2]

    with pytest.raises(ValidationError, match="contractversie '1.1' in plaats van '1.2'"):
        receive(intake, data=bare, contract="1.2")

    assert counts(backend)[:2] == before
    assert intake.for_identity("test", "ORDER-0001") == [first]
    (refused,) = events(backend, first.project_id, "intake.refused")
    assert refused.details["reason"] == "same_version_other_contract"
    assert refused.details["contract_version"] == "1.2"
    assert "Mila" not in json.dumps(refused.details)
    # Precies dezelfde aanbieding blijft een veilige herhaling; een hogere versie met het nieuwe contract kan.
    assert receive(intake, data=bare, contract="1.1").created is False
    assert receive(intake, data=bare, contract="1.2", version=2).submission.contract_version == "1.2"


def test_ids_of_the_wrong_kind_give_a_clean_error(backend: Backend, intake: IntakeService) -> None:
    """Bevinding M3 (controle-C2): een te groot nummer gaf een ruwe OverflowError. Nu een nette fout."""
    submission = receive(intake).submission
    big = 2**70
    for call in (lambda: intake.get(big), lambda: intake.latest(big), lambda: intake.for_project(-big)):
        with pytest.raises(NotFoundError, match="bestaat niet"):
            call()
    for call in (lambda: intake.get(str(submission.id)), lambda: intake.latest(None), lambda: intake.for_project(True)):
        with pytest.raises(ValidationError, match="nummer"):
            call()
    assert intake.get(submission.id) == submission
