"""Zet hoofdstuk 18 in het ontwerp en werkt §4.8 en §4.9 bij. Eén keer draaien."""
from pathlib import Path

ONTWERP = Path("/home/user/kinderboek/docs/ONTWERP-PRODUCTIE-ENGINE.md")
H18 = Path("/tmp/claude-0/s/145802736819/scratchpad/h18/h18.final.md")
t = ONTWERP.read_text(encoding="utf-8")
assert "## 18. Standaard V2 in ronde 5, 6 en 7" not in t


def vervang(oud: str, nieuw: str) -> None:
    global t
    n = t.count(oud)
    assert n == 1, (n, oud[:100])
    t = t.replace(oud, nieuw)


# --- §4.8 ------------------------------------------------------------------------------------------------------
vervang('''    "story_concept": "kinderboek.engine.story:mock_concept",
    "manuscript_write": "kinderboek.engine.story:mock_write",
    "manuscript_revise": "kinderboek.engine.story:mock_write",
    "editorial_review": "kinderboek.engine.story:mock_review",
    "storyboard": "kinderboek.engine.storyboard:mock_storyboard",
    "feedback_classify": "kinderboek.engine.feedback:mock_classify",
    "image_qa": "kinderboek.engine.visualqa:mock_judge",
    "reference_qa": "kinderboek.engine.visualqa:mock_judge",
    "comparative_qa": "kinderboek.engine.visualqa:mock_judge",
    "integral_qa": "kinderboek.engine.visualqa:mock_judge",
}''', '''    "story_concept": "kinderboek.engine.story:mock_concept",
    "story_choice": "kinderboek.engine.story:mock_choice",
    "manuscript_write": "kinderboek.engine.story:mock_write",
    "manuscript_revise": "kinderboek.engine.story:mock_write",
    "facts_reading": "kinderboek.engine.story:mock_review",
    "fresh_reading": "kinderboek.engine.story:mock_review",
    "theme_test": "kinderboek.engine.story:mock_review",
    "followup_reading": "kinderboek.engine.story:mock_review",
    "storyboard": "kinderboek.engine.storyboard:mock_storyboard",
    "back_pages": "kinderboek.engine.bookflow:mock_back_pages",
    "feedback_classify": "kinderboek.engine.feedback:mock_classify",
    "image_qa": "kinderboek.engine.visualqa:mock_judge",
    "reference_qa": "kinderboek.engine.visualqa:mock_judge",
    "comparative_qa": "kinderboek.engine.visualqa:mock_judge",
    "integral_qa": "kinderboek.engine.visualqa:mock_judge",
    "search_places": "kinderboek.engine.bookflow:mock_places",
}''')

# --- §4.9 ------------------------------------------------------------------------------------------------------
vervang('''Elke module levert `StepDefinition`-constanten (§4.6) en losse, testbare functies. Signaturen die een ander
pakket gebruikt:
''', '''Elke module levert `StepDefinition`-constanten (§4.6) en losse, testbare functies. Bijgewerkt voor Standaard V2 op
26-12-2026; wat de functies doen staat in §18. Signaturen die een ander pakket gebruikt:
''')
vervang('''    normalized: dict                                # inhoud van intake_normalized (§2.3)
''', '''    normalized: dict                                # inhoud van intake_normalized (§2.3, met de route van §18.3)
''')
vervang('''    # marker 'empty_in_later_version'; nooit stil overnemen of wissen (spec 01 §3.5)
def mock_judgement(request: TextRequest, context: CallContext) -> dict
# engine/personalization.py (E-IN)
PERSONALIZATION_STEP: StepDefinition                # ('personalization', ('',))
def analyse(normalized: Mapping[str, Any], *, rules: Standard, length_profiles: Mapping[str, Any]) -> dict   # inhoud personalization_analysis
''', '''    # marker 'empty_in_later_version'; nooit stil overnemen of wissen (spec 01 §3.5)
def choose_route(fields: Mapping[str, Any], *, rules: Standard, proceed: bool = False) -> dict
    # {"key", "label", "reason", "questions", "parents_tell_first"}; key "" = nog niet te kiezen, met de reden;
    # proceed: een mens besliste door te gaan bij een baby ouder dan een jaar (§18.3)
def mock_judgement(request: TextRequest, context: CallContext) -> dict
# engine/personalization.py (E-IN)
PERSONALIZATION_STEP: StepDefinition                # ('personalization', ('',))
def build_figures(normalized: Mapping[str, Any], *, contract: Standard, rules: Standard,
                  identity: tuple[str, str]) -> list[dict]          # figures[] van §18.3, met vaste Engelse woorden
def analyse(normalized: Mapping[str, Any], *, contract: Standard, rules: Standard, length_profiles: Mapping[str, Any],
            identity: tuple[str, str]) -> dict                      # inhoud personalization_analysis
''')
vervang('''def revision_scope(review: Mapping[str, Any]) -> list[int]   # spreads die herzien moeten
def fit_problems(spreads: Sequence[Mapping[str, Any]], *, spec: PrintSpec, layout: Mapping[str, Any]) -> list[dict]
    # VR-27: past elke spreadtekst in het tekstvak bij de lettergrootte van de opmaak (typeset + layout.text_zone_frame);
    # {"check": "text_fits", "severity": "critical", "spread_no", "detail", "basis": "deterministic"}; nooit inkorten of verkleinen
''', '''def revision_scope(review: Mapping[str, Any]) -> list[int]   # spreads die herzien moeten
def fit_problems(spreads: Sequence[Mapping[str, Any]]) -> list[dict]
    # VR-27: past elke spreadtekst met haar nadruk in het tekstvak van V2 (layout.measure_story; spread 1 met opening=True);
    # {"check": "text_fits" | "emphasis", "severity": "critical", "spread_no", "detail", "basis": "deterministic"}; nooit
    # inkorten of verkleinen; de melding zegt hoeveel regels korter het moet
def phrase_problems(text: str, *, editorial: Standard) -> list[dict]
    # {"kind": "forbidden" | "brand", "found", "instead"}; ook voor de verhaalkaart (E-STORY2) en 'Samen praten' (E-BOOK)
def reading_findings(review: Mapping[str, Any], *, manuscript: Mapping[str, Any], standards: StandardSet) -> list[dict]
    # 'weet niet' is nee (§18.5): de zes onderdelen, de lachplekken, 'wat wil het kind' en de themavervangingstest als
    # bevindingen in de vorm van editorial_review.findings, minstens major
''')
vervang('''MANUSCRIPT_STEP: StepDefinition                     # ('manuscript', ('',)): schrijven -> beoordelen -> herzien, begrensd
def writer_request(*, brief: Mapping, concept: Mapping, analysis: Mapping, standards: StandardSet,
                   revision: Mapping | None) -> TextRequest
def reviewer_request(*, manuscript: Mapping, brief: Mapping, analysis: Mapping, code_checks: Sequence[Mapping],
                     standards: StandardSet, previous_review: Mapping | None = None) -> TextRequest
    # beide met analysis.usage_route letterlijk in de invoer (H3; test op de vraag); de tweede ronde vraagt per
    # vorige bevinding een uitkomst (previous_findings)
def mock_concept(request: TextRequest, context: CallContext) -> dict
def mock_write(request: TextRequest, context: CallContext) -> dict
def mock_review(request: TextRequest, context: CallContext) -> dict
''', '''MANUSCRIPT_STEP: StepDefinition                     # ('manuscript', ('',)): schrijven -> beoordelen -> herzien, begrensd
def cards_request(*, brief: Mapping, analysis: Mapping, standards: StandardSet, available: Collection[str] | None = None,
                  problems: Sequence[Mapping] = ()) -> TextRequest       # drie verhaalkaarten in één vraag (§18.4)
def card_problems(card: Mapping, *, brief: Mapping, analysis: Mapping, standards: StandardSet,
                  available: Collection[str] | None = None) -> list[dict]   # {"check", "severity", "detail"}; alleen code
def choose_card_request(*, cards: Sequence[Mapping], brief: Mapping, standards: StandardSet) -> TextRequest
def writer_request(*, brief: Mapping, card: Mapping, plates: Sequence[Mapping], analysis: Mapping, standards: StandardSet,
                   revision: Mapping | None = None) -> TextRequest       # met de route letterlijk in de invoer (H3)
def facts_request(*, manuscript: Mapping, brief: Mapping, analysis: Mapping, code_checks: Sequence[Mapping],
                  standards: StandardSet) -> TextRequest                 # lezer 2: de tekst naast de antwoorden (§18.5)
def fresh_request(*, manuscript: Mapping, age: int, standards: StandardSet) -> TextRequest   # lezer 3: alleen titel, tekst, leeftijd
def theme_request(*, manuscript: Mapping, theme: str, standards: StandardSet) -> TextRequest  # lezer 4: themavervangingstest
def followup_request(*, manuscript: Mapping, previous: Mapping, findings: Sequence[Mapping], scope: Sequence[int],
                     standards: StandardSet) -> TextRequest              # alleen vanaf versie 2, ná de losse lezingen
def mock_concept(request: TextRequest, context: CallContext) -> dict
def mock_choice(request: TextRequest, context: CallContext) -> dict
def mock_write(request: TextRequest, context: CallContext) -> dict
def mock_review(request: TextRequest, context: CallContext) -> dict      # kiest de vorm op request.task
''')
vervang('''def brief_checks(brief: Mapping[str, Any], *, lock: Mapping, entities: Sequence[Entity], previous: Sequence[Mapping]) -> list[dict]   # spec 03 punt 19 (§5.3)
''', '''def brief_checks(brief: Mapping[str, Any], *, lock: Mapping, figures: Sequence[Mapping], entities: Sequence[Entity],
                 previous: Sequence[Mapping], rooms: Standard) -> list[dict]         # §5.3 en §18.6
def book_checks(briefs: Sequence[Mapping], *, rooms: Standard, available: Collection[str] | None = None) -> list[dict]
def used_zones(brief: Mapping[str, Any], view: RoomView) -> tuple[RoomZone, ...]     # waar op deze plaat geschilderd wordt
''')
vervang('''def compile_scene_prompt(*, brief: Mapping, lock_spread: Mapping, title: str, references: Sequence[ReferenceUse],
                         template: Standard, corrections: Sequence[Mapping[str, str]] = (),
                         crop: Mapping[str, Any] | None = None) -> CompiledPrompt   # corrections: [{slot, text}] (§5.4)
def compile_cover_prompt(*, cover_brief: Mapping, references: Sequence[ReferenceUse], template: Standard,
                         corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt
def compile_reference_prompt(*, plan_item: Mapping, references: Sequence[ReferenceUse], template: Standard) -> CompiledPrompt
''', '''def compile_scene_prompt(*, brief: Mapping, view: RoomView, plate: Mapping[str, Any], references: Sequence[ReferenceUse],
                         template: Standard, style: Standard, image_size: str = "4K",
                         corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt
    # plate: het item uit reference_plan.plates {plate_key, sha256, is_mock}; corrections: [{slot, text, question}];
    # geen verhaaltekst en geen titel in de opdracht (§18.7)
def compile_cover_prompt(*, cover_brief: Mapping, references: Sequence[ReferenceUse], template: Standard, style: Standard,
                         image_size: str = "4K", corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt
def compile_reference_prompt(*, plan_item: Mapping, references: Sequence[ReferenceUse], template: Standard, style: Standard,
                             view: RoomView | None = None, plate: Mapping[str, Any] | None = None, image_size: str = "4K",
                             corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt   # view en plate: het portret
''')
vervang('''def plan_references(entities: Sequence[Entity], storyboard: Mapping, *, standard: Standard) -> dict   # inhoud reference_plan; elke ref_key in de vorm van ref_scope (§4.6)
def resolve_masters(backend: Backend, config: JobConfig, *, is_mock: bool) -> dict[str, ReferenceUse | None]   # None in live = master_missing
''', '''def plan_references(entities: Sequence[Entity], storyboard: Mapping, *, figures: Sequence[Mapping], plates: Sequence[Mapping],
                    standard: Standard) -> dict     # inhoud reference_plan (§18.8); elke ref_key in de vorm van ref_scope (§4.6)
def portrait_order(figures: Sequence[Mapping]) -> list[dict]        # van links naar rechts: {"figure_id", "name"}
def resolve_masters(backend: Backend, config: JobConfig, *, is_mock: bool) -> dict[str, ReferenceUse | None]   # None in live = master_missing
@dataclass(frozen=True)
class PlateUse:
    plate_key: str; sha256: str; is_mock: bool; plate_id: int | None; data: bytes    # plate_id: room_plates.id, alleen live
def resolve_plate(backend: Backend, project_id: int, plate_key: str, *, image_size: str, is_mock: bool) -> PlateUse | None
    # live de vrijgegeven versie, mock de proefkamer MOCK-<plate_key>, NONE-PAPER-DAY altijd paper_plate; None = master_missing
@dataclass(frozen=True)
class PaintedImage:
    data: bytes                                     # teruggeplakt; het ruwe antwoord als plakken niet kon of als er geen basis is
    usable: bool                                    # False: niet 2 op 1 of te klein; telt als poging, met een critical op vraag 1
    result: GatewayResult
    base: bytes | None; mask: bytes | None          # voor ImageCheckInput
    settings: dict[str, str]                        # voor generation_settings (§18.9)
def paint_image(ctx: StepContext, request: ImageRequest, *, plate: PlateUse | None = None, mask: bytes | None = None,
                sequence: int = 0) -> PaintedImage
    # §18.9 punt 2 en 3, voor het portret, de voorwerpen, elke plaat en de kaft; zet base_image en mask zelf in de aanvraag
''')
vervang('''def correction_for(findings: Sequence[QAResult], *, brief: Mapping[str, Any],
                   checks: Standard) -> dict | None    # {slot, text}: gerichte instructie, alleen uit bevindingen; slot uit de controle
def regression(''', '''def regression(''')
vervang('''    image: ImageRecord; data: bytes; target: str     # 'scene' | 'cover' | 'reference'
    brief: Mapping[str, Any]; spec: PrintSpec; zone: Mapping[str, float]; requested_aspect: str
def printed_region(''', '''    image: ImageRecord; data: bytes; target: str     # 'scene' | 'cover' | 'portrait' | 'object'
    brief: Mapping[str, Any]; spec: PrintSpec; requested_aspect: str    # brief: scènebrief, kaftbrief of plan-item
    base: bytes | None = None; mask: bytes | None = None                # vraag 2: niets veranderd buiten het vlak
    approved: Mapping[str, str] = field(default_factory=dict)           # vraag 6: goedgekeurde versies, sleutel -> sha256
    used: Mapping[str, str] = field(default_factory=dict)               # vraag 6: wat het manifest gebruikte
def printed_region(''')
vervang('''def vision_checks(target: str, *, standard: Standard, cover_standard: Standard) -> tuple[VisionCheck, ...]
def findings_from_judgement(result: GatewayResult, checks: Sequence[VisionCheck], *, image_ids: Sequence[int],
                            scene_id: int | None, level: str, target_type: str) -> list[QAFinding]
''', '''def vision_checks(target: str, *, standard: Standard, cover_standard: Standard, first_plate: bool = False) -> tuple[VisionCheck, ...]
def findings_from_readings(readings: Sequence[GatewayResult], checks: Sequence[VisionCheck], *, image_ids: Sequence[int],
                           scene_id: int | None, level: str, target_type: str) -> list[QAFinding]
    # één of twee lezingen van dezelfde vragen; alleen goed als elke lezing 'pass' geeft met zekerheid medium of high (§18.10)
def judge_image(ctx: StepContext, inp: ImageCheckInput, *, story_text: str = "", references: Sequence[ImageInput] = (),
                first_plate: bool = False) -> list[QAFinding]
    # eerst code; na een critical van de code geen betaalde lezing, anders twee losse (sequence 1 en 2); bouwt de vraag zelf
    # (beeld, basis, voorbeelden, detailvakken, tekst en brief) en slaat niets op; voor E-REF en E-ART
def corrections_from(findings: Sequence[QAResult], *, brief: Mapping[str, Any], checks: Standard) -> list[dict]
    # [{slot, text, question}] (Engels), ernstigste eerst: elke blokkerende vraag één opdracht, alleen uit bevindingen
''')
vervang('''def build_layout(backend: Backend, project_id: int, *, lock: ArtifactRecord, cover_image_id: int | None,
                 page_target: int) -> dict          # gaat naar BookService.save_layout
''', '''def build_layout(*, lock: Mapping[str, Any], cover_image_id: int | None, portrait: Mapping[str, Any] | None, dedication: str,
                 search: Sequence[Mapping[str, Any]], talk: Mapping[str, Any], colophon: str) -> dict
    # het V2-boek (v2_layout, §18.11); gaat naar BookService.save_layout
def back_pages_request(*, lock: Mapping, briefs: Sequence[Mapping], standards: StandardSet, comments: Sequence[str] = (),
                       problems: Sequence[str] = ()) -> TextRequest      # 'Zoek mee' en 'Samen praten'
def back_page_problems(answer: Mapping[str, Any], *, lock: Mapping, briefs: Sequence[Mapping],
                       standards: StandardSet) -> list[str]
def places_request(*, items: Sequence[Mapping], plates: Sequence[ImageInput], standard: Standard) -> VisionRequest   # taak search_places
def mock_back_pages(request: TextRequest, context: CallContext) -> dict
def mock_places(request: VisionRequest, context: CallContext) -> dict
''')
vervang('''def analyse_feedback(review: BookReview, *, lock: Mapping, storyboard: Mapping, classify: Callable[[Sequence[FeedbackItem]], list[dict]]) -> dict   # feedback_analysis
''', '''def analyse_feedback(review: BookReview, *, lock: Mapping, storyboard: Mapping, package: Mapping,
                     classify: Callable[[Sequence[FeedbackItem]], list[dict]]) -> dict   # feedback_analysis; package: review_package
''')

# --- hoofdstuk 18 ----------------------------------------------------------------------------------------------
vervang("\n## Bijlage A. De migratie `NNNN_production_engine.sql` (pakket S0)\n",
        "\n" + H18.read_text(encoding="utf-8").rstrip("\n") + "\n\n## Bijlage A. De migratie `NNNN_production_engine.sql` (pakket S0)\n")
ONTWERP.write_text(t, encoding="utf-8")
print("klaar", len(t.split("\n")), "regels")
