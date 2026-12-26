"""De startcommit van ronde 5 (door de hoofdsessie): kleine wijzigingen in gedeelde bestanden, vóór de zes bouwers.

Gebruik: python3 -I basiscommit.py <map van de code> [--schrijf]
Pas uitvoeren als ronde 5a is samengevoegd. Elke vervanging moet precies één keer passen (of het aantal dat erbij staat).
"""
import sys
from pathlib import Path

WORTEL = Path(sys.argv[1])
V = []


def v(bestand, oud, nieuw, aantal=1):
    V.append((bestand, oud, nieuw, aantal))


TESTS_ANKER = "def test_context_imports_only_types_from_core_at_runtime() -> None:\n"
TESTS = '''def test_sequence_base_counts_only_content_retries(backend: Backend) -> None:
    """Het nummer van een vraag begint opnieuw als een mens 'opnieuw' kiest nadat de INHOUD is afgekeurd (§6.3 punt 1)."""
    ctx = make_context(backend, step_key="manuscript")
    assert ctx.sequence_base() == 0

    def decide(to: StepContext, kind: str = "retry", reason: str = "editorial_not_passed", **data: object) -> None:
        values = {"step_key": to.step_key, "scope": to.scope, **data}
        backend.artifacts.save(
            to.project_id, "human_decision",
            {"kind": kind, "actor": schema_rows.TESTER, "reason": "Fictieve reden", "status_reason": reason, "cause": "",
             "data": {key: value for key, value in values.items() if value is not None}},
            basis="human", is_mock=False, job_id=to.job_id, actor=schema_rows.TESTER,
        )

    # Wat niet telt: een storing, een ander besluit, een andere stap, een ander project en een besluit zonder stap.
    decide(ctx, reason="provider_unavailable")
    decide(ctx, reason="budget_exceeded")
    decide(ctx, kind="resolve_open_decision")
    decide(ctx, step_key="storyboard")
    decide(ctx, step_key=None)
    decide(make_context(backend, step_key="manuscript"))
    assert ctx.sequence_base() == 0

    # Wat wel telt: elk besluit na afgekeurde inhoud, ook als er daarna weer een storing was.
    decide(ctx)
    assert ctx.sequence_base() == 100
    decide(ctx, reason="provider_unavailable")
    assert ctx.sequence_base() == 100
    decide(ctx, reason="book_check_failed", scope=None)
    assert ctx.sequence_base() == 200

    # Per scope: een besluit over de ene plaat telt niet voor de andere.
    scenes = [backend.scenes.create(ctx.project_id, f"Fictieve scène {nr}") for nr in (1, 2)]
    first, second = (make_context(backend, step_key="scene_art", scope=scene_scope(scene.id)) for scene in scenes)
    decide(first, reason="visual_qa_not_passed")
    assert (first.sequence_base(), second.sequence_base()) == (100, 0)


'''


# 1. de vraag "waar staat dit op de plaat?" (Zoek mee, ronde 6)
v("src/kinderboek/services/types.py", '"integral_qa", "reference_qa")', '"integral_qa", "reference_qa", "search_places")')
# 2. ruimte voor een antwoord: het denken van het model telt mee (spec 04 §3.3 en §11.2)
v("src/kinderboek/services/types.py", "    max_tokens: int = 4096\n",
  "    max_tokens: int = 16000  # denken telt mee; een vangnet, geen manier om een korter antwoord te krijgen\n")
v("src/kinderboek/engine/context.py", "    max_tokens: int = 4096\n",
  "    max_tokens: int = 16000  # denken telt mee (spec 04 §11.2); hoger dan 21.333 vraagt streamen\n")
v("src/kinderboek/services/pricing.py", "VISION_OUTPUT_TOKENS = 4096", "VISION_OUTPUT_TOKENS = 16000")
v("tests/test_services_mock.py", "schema=None, max_tokens=4096, effort=", "schema=None, max_tokens=16000, effort=")
v("tests/test_services_mock.py", '        "max_tokens": 4096,\n', '        "max_tokens": 16000,\n')
O = "docs/ONTWERP-PRODUCTIE-ENGINE.md"
v(O, "    max_tokens: int = 4096\n    effort: str = \"\"\n", "    max_tokens: int = 16000\n    effort: str = \"\"\n")
v(O, "env: Mapping[str, str], max_tokens: int = 4096,\n", "env: Mapping[str, str], max_tokens: int = 16000,\n")
v(O, '    max_tokens: int = 4096; effort: str = ""\n', '    max_tokens: int = 16000; effort: str = ""     # het denken van het model telt mee (spec 04 §11.2)\n')
# 2b. een dienst die geen 2:1 kent (Google) maakt 16:9: de bytes blijven zoals ze kwamen, content_box zegt welk deel gevraagd was
v("src/kinderboek/services/types.py", '''    possibly_paid: bool = False

    def __post_init__(self) -> None:
        if self.outcome not in RESPONSE_OUTCOMES:
''', '''    possibly_paid: bool = False
    # Het gevraagde deel van het beeld (links, boven, rechts, onder, in beeldpunten) als de dienst een andere verhouding
    # maakt dan gevraagd. De bytes zelf blijven precies zoals ze binnenkwamen; paint_image (ontwerp §18.9) snijdt bij.
    content_box: tuple[int, int, int, int] | None = None

    def __post_init__(self) -> None:
        if self.outcome not in RESPONSE_OUTCOMES:
''')
v("src/kinderboek/services/types.py", '''        _require_bool(self.possibly_paid, "possibly_paid")


@dataclass(frozen=True)
class CallContext:
''', '''        _require_bool(self.possibly_paid, "possibly_paid")
        if self.content_box is not None:
            box = tuple(self.content_box)
            if self.image is None or len(box) != 4:
                raise ValueError("content_box hoort bij een beeld en heeft vier getallen: links, boven, rechts en onder.")
            for value in box:
                _require_int(value, "content_box", minimum=0)
            if box[0] >= box[2] or box[1] >= box[3]:
                raise ValueError("content_box moet een breedte en een hoogte hebben.")
            _set(self, "content_box", box)


@dataclass(frozen=True)
class CallContext:
''')
v("tests/test_services_mock.py", '''    assert ProviderResponse(outcome="refusal", served_model="").served_model == ""
''', '''    assert ProviderResponse(outcome="refusal", served_model="").served_model == ""
    image = {"outcome": "image", "served_model": "m", "image": b"beeld", "image_mime": "image/png"}
    assert ProviderResponse(**image).content_box is None
    assert ProviderResponse(**image, content_box=[0, 170, 5440, 2890]).content_box == (0, 170, 5440, 2890)
    for box in ((0, 0, 10), (0, 0, 0, 10), (0, 10, 10, 10), (-1, 0, 10, 10), (0.0, 0, 10, 10), (True, 0, 10, 10)):
        with pytest.raises((TypeError, ValueError)):
            ProviderResponse(**image, content_box=box)
    with pytest.raises(ValueError, match="content_box hoort bij een beeld"):
        ProviderResponse(outcome="ok", served_model="m", content_box=(0, 0, 10, 10))
''')
v(O, '''    retirement_time: str = ""; sdk: str = ""; cost_micros: int | None = None; possibly_paid: bool = False
''', '''    retirement_time: str = ""; sdk: str = ""; cost_micros: int | None = None; possibly_paid: bool = False
    content_box: tuple[int, int, int, int] | None = None   # het gevraagde deel (links, boven, rechts, onder, in beeldpunten)
    # als de dienst een andere verhouding maakt; de bytes blijven zoals ze kwamen, paint_image snijdt bij (§18.9)
''')
# 3. één vaste tekst bij een open beslissing (intake, verhaal en beeld gebruiken hem)
v("src/kinderboek/core/taxonomy.py", '"brief_open_decision": "De Story Brief heeft een open beslissing"',
  '"brief_open_decision": "Er is een beslissing nodig voordat we verder kunnen"')
# 4. de pakketten van ronde 5a zijn gebouwd: hun signaturen worden altijd vergeleken
v("tests/test_interfaces.py", 'ALWAYS = frozenset({"L1", "S0", "CTX", "C1", "C2", "SV1", "ST", "L2"})',
  'ALWAYS = frozenset({\n    "L1", "S0", "CTX", "C1", "C2", "SV1", "ST", "L2", "V2-STD", "V2-KERN", "V2-BEELD", "V2-OPM",\n})')
# 5. het nummer van een vraag na "opnieuw proberen" (ontwerp §6.3 punt 1)
C = "src/kinderboek/engine/context.py"
v(C, '''    def artifact(self, kind: str, scope: str = "") -> ArtifactRecord | None:
        """De nieuwste versie van een document van dit project (of ``None``)."""
        return self.backend.artifacts.latest(self.project_id, kind, scope)
''', '''    def artifact(self, kind: str, scope: str = "") -> ArtifactRecord | None:
        """De nieuwste versie van een document van dit project (of ``None``)."""
        return self.backend.artifacts.latest(self.project_id, kind, scope)

    def sequence_base(self) -> int:
        """Waar de nummering van de vragen van deze stap begint: 100 keer het aantal besluiten ``retry`` van een mens
        over deze stap in dit project die vielen nadat de inhoud was afgekeurd (ontwerp §6.3 punt 1).

        Het grootboek geeft een vraag met hetzelfde nummer en dezelfde inhoud het oude antwoord terug. Dat is goed na een
        storing (wat betaald is, blijft bruikbaar), maar niet als een mens de inhoud afkeurde en om iets nieuws vraagt.
        """
        again = 0
        for record in self.backend.artifacts.list(self.project_id, kind="human_decision"):
            decision = record.content
            data = decision.get("data")
            if (
                isinstance(data, Mapping)
                and decision.get("kind") == "retry"
                and decision.get("status_reason") in CONTENT_REFUSALS
                and data.get("step_key") == self.step_key
                and (data.get("scope") or "") == self.scope
            ):
                again += 1
        return 100 * again
''')
v(C, '''@dataclass(frozen=True)
class StepContext:
''', '''# Waarom een productie stilstaat als de INHOUD is afgekeurd (en niet de techniek): dan vraagt "opnieuw proberen" iets nieuws.
CONTENT_REFUSALS = frozenset({"editorial_not_passed", "visual_qa_not_passed", "book_check_failed"})


@dataclass(frozen=True)
class StepContext:
''')
v(O, '''    def target(self) -> str  ''', '''    def sequence_base(self) -> int                      # 100 x het aantal besluiten 'retry' na afgekeurde inhoud (§6.3 punt 1)
    def target(self) -> str  ''')
v("tests/test_context.py", TESTS_ANKER, TESTS + TESTS_ANKER)

# Elke test met `backend` bouwde de database vanaf nul op (alle migraties, ongeveer 2000 keer per testreeks). Nu gebeurt dat
# één keer; elke test krijgt een eigen kopie. Dat scheelt ongeveer driekwart van die tijd per test. Niets wordt minder getest.
F = "tests/conftest.py"
v(F, """from __future__ import annotations

from pathlib import Path
""", """from __future__ import annotations

import shutil
from pathlib import Path
""")
v(F, '''@pytest.fixture
def backend(data_dir: Path) -> Backend:
    return Backend(data_dir)
''', '''@pytest.fixture(scope="session")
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
''')

fout = 0
teksten = {}
for bestand, oud, nieuw, aantal in V:
    tekst = teksten.setdefault(bestand, (WORTEL / bestand).read_text(encoding="utf-8"))
    n = tekst.count(oud)
    if n != aantal:
        fout += 1
        print(f"PAST NIET ({n}x) {bestand}: {oud[:90]!r}")
        continue
    teksten[bestand] = tekst.replace(oud, nieuw)
print(len(V), "vervangingen,", fout, "fout")
if "--schrijf" in sys.argv and not fout:
    for bestand, tekst in teksten.items():
        (WORTEL / bestand).write_text(tekst, encoding="utf-8")
    print("geschreven:", ", ".join(teksten))
