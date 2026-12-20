"""Een echte context voor tests van een stap (ontwerp §4.6, CTX).

``make_context`` maakt alles wat een stap nodig heeft om te lezen en vast te leggen: een project, een
inzending, een lopende productie, instellingen, de stap (``running``) en een lopende uitvoering. De rijen
komen er met de bouwers van ``tests/schema_rows.py`` (S0), dus zonder services van latere rondes en zonder
regel in het logboek. De stap zelf schrijft daarna gewoon via de backend (``ctx.save_artifact``).

Met een scope ``scene:<id>`` of ``review:<id>`` hoort de context bij het project van die scène of
beoordeling; heeft dat project al een lopende productie, dan gebruikt de context die. Een andere scope
geeft een nieuw, fictief project. ``sibling_context`` maakt een tweede stap in dezelfde productie, en
``finish_run`` rondt een uitvoering af zoals de runner (O1) dat later doet.

Een gateway is er alleen als de test er een meegeeft (bijvoorbeeld ``services.testing.ScriptedGateway``);
zonder gateway weigert elke aanroep, zodat een stap nooit ongemerkt een model aanroept. Alle gegevens zijn
fictief.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import schema_rows

from kinderboek.core import Backend
from kinderboek.core.artifacts import ArtifactService
from kinderboek.core.canonical import canonical_json, sha256_text
from kinderboek.core.db import utc_now
from kinderboek.core.errors import ValidationError
from kinderboek.engine import ENGINE_VERSION, context
from kinderboek.engine.context import Gateway, JobConfig, StepContext

#: Titel en omschrijving van een project dat ``make_context`` zelf maakt (herkenbaar als testvoorbeeld).
PROJECT_TITLE = "Fictief project voor een staptest"
PROJECT_DESCRIPTION = "Fictief: gemaakt door tests/step_helpers.make_context, geen echte klant."


@dataclass(frozen=True)
class FakeStandardSet:
    """INTEGRATIE: vervang deze nep door kinderboek.engine.standards (ST): ``load_set(default_pins())`` als
    ``standards`` ontbreekt. Volgt ``StandardSet`` van ontwerp §4.7: ``get`` (``ValidationError`` als de
    sleutel er niet in zit), ``pins`` en ``not_approved``. Een test kan eigen standaarden meegeven (objecten met
    ``key``, ``version``, ``status``, ``data`` en ``sha256``)."""

    standards: Mapping[str, Any] = field(default_factory=dict)

    def get(self, key: str) -> Any:
        if key not in self.standards:
            raise ValidationError(f"De standaard {key!r} zit niet in deze set (nep-set van een test).")
        return self.standards[key]

    def pins(self) -> dict[str, dict[str, str]]:
        return {key: {"version": item.version, "sha256": item.sha256} for key, item in self.standards.items()}

    def not_approved(self) -> tuple[str, ...]:
        return tuple(key for key, item in self.standards.items() if item.status != "approved")


class NoGateway:
    """De gateway van een context zonder gateway: elke aanroep is een fout in de test, nooit een model."""

    def _refuse(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError(
            "Deze testcontext heeft geen gateway: geef make_context(..., gateway=...) een nep-gateway "
            "(bijvoorbeeld services.testing.ScriptedGateway). Er is niets aangeroepen."
        )

    text = image = vision = _refuse


def make_context(
    backend: Backend,
    *,
    step_key: str,
    scope: str = "",
    mode: str = "mock",
    config: JobConfig | None = None,
    gateway: Gateway | None = None,
    standards: Any = None,
) -> StepContext:
    """Een context van een lopende uitvoering van ``step_key`` met ``scope`` (zie de module-uitleg).

    ``config`` ``None`` = ``JobConfig.default(mode, ...)`` met de pins van ``standards``; een gegeven
    ``config`` moet dezelfde soort productie hebben als ``mode``.
    """
    _attach_artifacts(backend)
    context._check_step(step_key, scope)
    context._check_mode(mode)
    if config is not None and (not isinstance(config, JobConfig) or config.mode != mode):
        raise ValidationError(f"make_context: de instellingen horen bij soort {mode!r} (geef mode mee).")
    standard_set = FakeStandardSet() if standards is None else standards
    if config is None:
        config = JobConfig.default(mode, standards=standard_set.pins(), engine_version=ENGINE_VERSION)
    project_id = _project_of_scope(backend, scope)
    if project_id is None:
        project_id = backend.projects.create(PROJECT_TITLE, PROJECT_DESCRIPTION, actor=schema_rows.TESTER).id
    with backend.db.write() as conn:
        job_id = _running_job(conn, project_id, mode)
        config_id = _config_row(conn, job_id, config)
        run_id = _running_step_and_run(conn, job_id, step_key, scope, config_id)
    return StepContext(
        backend=backend,
        job_id=job_id,
        project_id=project_id,
        step_key=step_key,
        scope=scope,
        run_id=run_id,
        config=config,
        job_config_id=config_id,
        gateway=NoGateway() if gateway is None else gateway,
        standards=standard_set,
        actor=schema_rows.RUNNER,
        is_mock=mode == "mock",
        now=utc_now,
    )


def sibling_context(ctx: StepContext, *, step_key: str, scope: str = "", gateway: Gateway | None = None) -> StepContext:
    """Een lopende uitvoering van een andere stap in dezelfde productie (zelfde project, instellingen en
    standaarden). Bestaat de stap al, dan gaat hij weer lopen; loopt hij nog, dan volgt een fout."""
    context._check_step(step_key, scope)
    with ctx.backend.db.write() as conn:
        run_id = _running_step_and_run(conn, ctx.job_id, step_key, scope, ctx.job_config_id)
    return StepContext(
        backend=ctx.backend,
        job_id=ctx.job_id,
        project_id=ctx.project_id,
        step_key=step_key,
        scope=scope,
        run_id=run_id,
        config=ctx.config,
        job_config_id=ctx.job_config_id,
        gateway=ctx.gateway if gateway is None else gateway,
        standards=ctx.standards,
        actor=ctx.actor,
        is_mock=ctx.is_mock,
        now=ctx.now,
    )


def make_book_review(backend: Backend, project_id: int, decision: str = "changes_requested") -> int:
    """Een beoordeling van het boek door een mens (``book_reviews``), met de review-PDF die zij vraagt; geeft het
    id (voor de scope ``review:<id>`` van ``feedback``). De PDF is een fictief testbestand van dit project."""
    pdf = backend.files.store_pdf(f"%PDF-1.4\n% fictieve review-PDF van project {project_id} (testbestand)\n%%EOF\n".encode())
    fingerprint = sha256_text(f"fictief boek van project {project_id}, {pdf.sha256}")
    with backend.db.write() as conn:
        schema_rows.book_export(
            conn, project_id, kind="review", sha256=pdf.sha256, byte_size=pdf.byte_size, fingerprint=fingerprint
        )
        return schema_rows.book_review(conn, project_id, decision, fingerprint)


def finish_run(ctx: StepContext, *, status: str = "succeeded", outputs: Mapping[str, Any] | None = None) -> None:
    """Rond de uitvoering van ``ctx`` af en zet de stap op dezelfde status, zoals ``complete_run`` (C1) dat
    later in één transactie doet. Daarna legt ``ctx`` niets meer vast (de uitvoering loopt niet meer)."""
    if ctx.run_id is None:
        raise ValidationError("finish_run: deze context heeft geen uitvoering.")
    values = {"outputs": dict(outputs or {})}
    with ctx.backend.db.write() as conn:
        (step_id,) = conn.execute("SELECT step_id FROM step_runs WHERE id = ?", (ctx.run_id,)).fetchone()
        schema_rows.advance(conn, "step_runs", ctx.run_id, status, **values)
        schema_rows.advance(conn, "production_steps", step_id, status, **values)


# ----------------------------------------------------------------------------
# Hulpfuncties
# ----------------------------------------------------------------------------


def _attach_artifacts(backend: Backend) -> None:
    """INTEGRATIE: vervang deze nep door kinderboek.core.backend.Backend.artifacts (C1, een luie eigenschap
    die ``ArtifactService(self.db)`` geeft); daarna kan deze functie weg. Tot dan krijgt de backend van de test
    hier dezelfde service."""
    if not hasattr(type(backend), "artifacts") and "artifacts" not in vars(backend):
        backend.artifacts = ArtifactService(backend.db)


def _project_of_scope(backend: Backend, scope: str) -> int | None:
    """Het project van de scène of beoordeling uit de scope; ``None`` bij een andere scope."""
    kind = context.scope_kind(scope)
    if kind == "scene":
        return backend.scenes.get(int(scope.removeprefix("scene:"))).project_id
    if kind == "review":
        review_id = int(scope.removeprefix("review:"))
        with backend.db.read() as conn:
            row = conn.execute("SELECT project_id FROM book_reviews WHERE id = ?", (review_id,)).fetchone()
        if row is None:
            raise ValidationError(f"Beoordeling van het boek {review_id} bestaat niet.")
        return int(row[0])
    return None


def _running_job(conn: Any, project_id: int, mode: str) -> int:
    """De lopende productie van het project (zo nodig weer ``running``), of een nieuwe."""
    found = conn.execute(
        "SELECT id, mode, status FROM production_jobs WHERE project_id = ? AND status NOT IN ('completed', 'cancelled')",
        (project_id,),
    ).fetchone()
    if found is not None:
        job_id, job_mode, status = int(found[0]), found[1], found[2]
        if job_mode != mode:
            raise ValidationError(
                f"Project {project_id} heeft al een productie van soort {job_mode!r}; make_context vroeg {mode!r}."
            )
        if status != "running":
            schema_rows.advance(conn, "production_jobs", job_id, "running")
        return job_id
    latest = conn.execute(
        "SELECT id FROM intake_submissions WHERE project_id = ? ORDER BY intake_version DESC, id DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    submission_id = int(latest[0]) if latest else schema_rows.submission(conn, project_id)
    return schema_rows.job(conn, project_id, submission_id, mode=mode, status="running")


def _config_row(conn: Any, job_id: int, config: JobConfig) -> int:
    """De nieuwste instellingenversie als die precies ``config`` is, anders een nieuwe versie."""
    wanted = config.to_dict()
    latest = conn.execute(
        "SELECT id, config FROM production_job_configs WHERE job_id = ? ORDER BY version_no DESC LIMIT 1", (job_id,)
    ).fetchone()
    if latest is not None and canonical_json(json.loads(latest[1])) == canonical_json(wanted):
        return int(latest[0])
    return schema_rows.job_config(conn, job_id, config=wanted)


def _running_step_and_run(conn: Any, job_id: int, step_key: str, scope: str, config_id: int) -> int:
    """De stap (nieuw, of weer ``running``) en een nieuwe lopende uitvoering; geeft het id van de uitvoering."""
    found = conn.execute(
        "SELECT id, status FROM production_steps WHERE job_id = ? AND step_key = ? AND scope = ?",
        (job_id, step_key, scope),
    ).fetchone()
    if found is None:
        step_id = schema_rows.step(conn, job_id, step_key, scope=scope, status="running")
    else:
        step_id, status = int(found[0]), found[1]
        if status == "running":
            raise ValidationError(
                f"Stap {step_key!r} {scope!r} loopt al; rond de uitvoering eerst af met finish_run(ctx)."
            )
        schema_rows.advance(conn, "production_steps", step_id, "running")
    return schema_rows.run(conn, step_id, job_config_id=config_id)
