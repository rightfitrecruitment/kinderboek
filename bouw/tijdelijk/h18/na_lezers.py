"""Wijzigingen in hoofdstuk 18 en §4 na de kruislezing. Elke vervanging moet precies één keer passen."""
import sys
from pathlib import Path

REPO = Path("/home/user/kinderboek")
ONTWERP = REPO / "docs/ONTWERP-PRODUCTIE-ENGINE.md"
TEST = REPO / "tests/test_interfaces.py"

V = []   # (bestand, oud, nieuw)


def v(oud, nieuw, bestand=ONTWERP):
    V.append((bestand, oud, nieuw))


# --- §4.8: de taak image_note
v('''    "storyboard": "kinderboek.engine.storyboard:mock_storyboard",
''', '''    "storyboard": "kinderboek.engine.storyboard:mock_storyboard",
    "image_note": "kinderboek.engine.promptcompiler:mock_image_note",
''')

# --- §4.9: E-BRIEF krijgt de merkwoorden, E-VIS1 de vertaling van een opmerking
v('''def build_brief(analysis: Mapping[str, Any], *, standard: Standard, decisions: Sequence[Mapping[str, Any]]) -> dict
''', '''def build_brief(analysis: Mapping[str, Any], *, standard: Standard, editorial: Standard,
                decisions: Sequence[Mapping[str, Any]]) -> dict      # editorial: brand_words, de soortnaam naast een merk
''')
v('''def compile_for_scene(backend: Backend, project_id: int, scene_id: int, *, standards: StandardSet | None = None) -> CompiledPrompt   # het Lab: dezelfde compiler
''', '''def image_note(ctx: StepContext, note: str, *, target: str, sequence: int = 0) -> list[dict]
    # een opmerking van een mens (Nederlands) -> [{slot, text}] in het Engels voor de beeldopdracht (§18.7); rol storyboard,
    # purpose en taak 'image_note'; target 'scene' | 'cover' | 'portrait' | 'object'; voor E-REF en E-FB
def mock_image_note(request: TextRequest, context: CallContext) -> dict
def compile_for_scene(backend: Backend, project_id: int, scene_id: int, *, standards: StandardSet | None = None) -> CompiledPrompt   # het Lab: dezelfde compiler
''')

# --- §18.3: het kind houdt zijn vaste plek in de analyse, met de richtwaarden erbij
v('''**`personalization_analysis`** krijgt in plaats van `usage_route` en `family`:

```json
{"route":''', '''**`personalization_analysis`** krijgt in plaats van `usage_route` en `family` (en `child` krijgt `length` erbij: de
richtwaarden van zijn leeftijd, letterlijk uit `length_profiles@0.2`, zodat de brief ze niet opzoekt):

```json
{"child": {"name": "Lucas", "age": 3, "age_profile": "age_3",
           "length": {"words_total": [200, 320], "longest_sentence": 12, "words_per_plate": [25, 40]}},
 "route":''')

# --- §18.4: merken en open beslissingen krijgen een vaste vorm; een wijziging van een mens blijft
v('''De brief bewaart wat
  de ouder schreef en zet de soortnaam ernaast. Staat een merkwoord letterlijk in `must_include`, dan wil de ouder het
  misschien echt terugzien: dat is een open beslissing voor een mens (`brief_open_decision`).
- `resolve_open_decision` blijft bestaan voor een open beslissing in de brief.
''', '''Het feit bewaart wat
  de ouder schreef; `story_brief.brands[{fact_id, word, plain, use}]` zet de soortnaam ernaast. `use` is `plain`, tenzij
  een mens `keep` koos. Een merkwoord met `keep` is in de tekst geen bevinding. Staat een merkwoord letterlijk in
  `must_include`, dan wil de ouder het misschien echt terugzien: dat is een open beslissing voor een mens.
- **Een open beslissing** staat in `story_brief.open_decisions[{key, question, options[{key, label}], answer, decided_by,
  reason}]`, bijvoorbeeld `key = "brand:<woord>"` met de keuzes `keep` en `plain`. Is er een zonder antwoord, dan eindigt de
  stap `waiting_input` met reden `brief_open_decision` en dezelfde vragen in `status_detail`. Het antwoord is
  `resolve_open_decision` met `answers = {"brand:<woord>": "plain"}`; een antwoord op een vraag die er niet is, weigert de
  stap met een duidelijke melding.
''')
v('''`field_destinations` in `story_brief@0.2` noemt elke sleutel van `intake_contract@1.2`.
''', '''`field_destinations` in `story_brief@0.2` noemt elke sleutel van `intake_contract@1.2`.

**Wat een mens wijzigt, blijft.** De stap begint bij de huidige versie van een onderdeel en vult alleen zijn eigen
velden. Is een eigen veld het laatst door een mens veranderd (`created_by` van die versie begint niet met `engine:`), dan
blijft die waarde staan en noemt de stap het verschil met de vragenlijst (`outputs.kept_by_human`). Niets wordt
stilletjes teruggezet.
''')

# --- §18.7: één poort voor alle vrije tekst, geen namen, en opmerkingen van een mens
v('''- **Gevolg:** een andere titel of een andere formulering verandert geen enkele beeldopdracht.''',
'''- **Geen namen.** Een figuur heet in een beeldopdracht naar zijn vaste Engelse woorden (`the child`, `the woman with brown
  hair in a bun`), nooit naar zijn naam. Dat lokt geen letters uit, en de naam van een kind gaat zo niet naar een
  beelddienst.
- **Eén poort voor alle vrije tekst** die een model of een mens aan een opdracht toevoegt (handeling, houding, blik,
  compositie, kleren, de woorden voor een ding, een correctie, `evidence.fix` van de kijker): Engels, zonder
  aanhalingstekens, zonder een stuk van het verhaal of de titel (vier woorden of meer achter elkaar), zonder merk en
  zonder naam uit het gezin. De woordenlijst waaraan code een Nederlandse zin herkent, staat in `prompt_template@2.0`.
  Wat er niet door komt, is bij een brief een bevinding van `brief_checks` en bij het samenstellen een
  `PromptCompileError`; er wordt nooit stilletjes iets weggelaten. De poort is één functie (`free_text_problems`), en
  elke `compile_*` houdt aan het eind de hele opdracht nog eens naast `never_in_prompt`.
- **Een opmerking van een mens** (een reden bij het portret, een opmerking bij een beeld) is Nederlands en gaat nooit
  letterlijk naar de schilder. `image_note` vraagt de rol `storyboard` om er één tot drie korte Engelse opdrachten van te
  maken, elk met een vak, en haalt het antwoord door dezelfde poort. De woorden van de mens blijven ernaast bewaard. In
  mock is het antwoord één vaste Engelse zin met de eerste acht tekens van de sha256 van de opmerking: een andere
  opmerking geeft zo een andere opdracht.
- **Gevolg:** een andere titel of een andere formulering verandert geen enkele beeldopdracht.''')

# --- §18.8: het portret krijgt nooit een status van de engine; een verzoek om een andere versie
v('''`names[]` volgt die volgorde met de aanspreeknamen; heeft de knuffel een naam, dan staat er “Lucas met Beer”.
''', '''`names[]` volgt die volgorde met de aanspreeknamen; heeft de knuffel een naam, dan staat er “Lucas met Beer”.
De engine geeft het portret nooit een status (§17.5): het blijft `candidate`, ook na een mislukte poging, want dan komt
er een nieuwe versie. Alleen een mens zet het op `approved` of `rejected`. Een voorwerp krijgt wel `provisional` of
`rejected` van de engine.
''')
v('''  stappen verouderd; anders wordt het portret `rejected`. De volgende poging krijgt de reden als extra opdracht. Er
  begint een nieuw venster van 3 pogingen.
''', '''  stappen verouderd; anders wordt het portret `rejected`. De volgende poging krijgt de reden als extra opdracht, in het
  Engels (`image_note`, §18.7). Er begint een nieuw venster van 3 pogingen.
''')
v('''staat. In mock geldt hetzelfde wachtmoment: een proefproductie keurt zichzelf niet goed. De tests en de demo gebruiken
een herkenbare voorbeeldnaam.
''', '''staat. Ook `reference_changes` voor K uit elk `revision_plan` van deze productie horen erbij (§18.12). Een versie geeft
antwoord op zo'n verzoek als haar `generation_settings["answers_change"]` het nummer van dat document heeft; een oudere
versie geldt dan niet meer, ook niet als een mens haar eerder goedkeurde. In mock geldt hetzelfde wachtmoment: een
proefproductie keurt zichzelf niet goed. De tests en de demo gebruiken een herkenbare voorbeeldnaam.
''')

# --- §18.12: feedback over beeld wordt een Engelse opdracht; de status van het portret blijft van de mens
v('''  voor, want dit is de duurste weg. De melding noemt hoeveel beelden er opnieuw gemaakt worden.
''', '''  voor, want dit is de duurste weg. De melding noemt hoeveel beelden er opnieuw gemaakt worden. De stap verandert zelf
  geen status van een voorbeeld: het verzoek staat in `reference_changes`, en `ref:<KEY>` maakt een nieuwe versie die weer
  op een mens wacht.
- Bij de routes `image_only`, `cover_image` en `portrait` maakt `image_note` (§18.7) van de opmerking de Engelse opdracht;
  `revision_plan` bewaart beide: `text` (Engels, voor de schilder) en `comment` (de woorden van de mens).
''')

# --- §18.13 en §18.14
v('''erbij: `reference_changes[{ref_key, comment}]` |''', '''`corrections[]` ook met `comment`; erbij: `reference_changes[{ref_key, comment, corrections[{slot, text}]}]` |''')
v('''| `story_brief` | erbij: `card_frame` |''', '''| `story_brief` | erbij: `card_frame`, `brands[]`; `open_decisions[]` met de vorm van §18.4 |''')
v('''| `personalization_analysis` | `route`, `figures[]`, `toy`, `minimum` in plaats van `usage_route` en `family` |''',
  '''| `personalization_analysis` | `route`, `figures[]`, `toy`, `minimum` in plaats van `usage_route` en `family`; `child` met `length{}` |''')
v('''| `story_concept` | ook `rooms`, `editorial` (verboden zinnen, merkwoorden), `roles.editor`.''',
  '''| `story_brief` | ook `editorial` (merkwoorden) |
| `story_concept` | ook `rooms`, `editorial` (verboden zinnen, merkwoorden), `roles.editor`.''')
v('''| `references ref:K` | ook `roles.vision`, `visual_checks`, `style_profile`, `rooms` (portret); de besluiten die K raken (§18.8);''',
  '''| `references ref:K` | ook `roles.vision`, `roles.storyboard` (voor `image_note`), `visual_checks`, `style_profile`, `rooms` (portret); de besluiten en `reference_changes` die K raken (§18.8);''')
v('''| `layout` | ook `roles.writer`,''', '''| `feedback review:N` | ook `roles.storyboard` (voor `image_note`) en `prompt_template` |
| `layout` | ook `roles.writer`,''')
v('''`manuscript_revise`, `facts_reading`, `fresh_reading`, `theme_test`, `followup_reading`, `storyboard`, `back_pages`,
  `feedback_classify`.''', '''`manuscript_revise`, `facts_reading`, `fresh_reading`, `theme_test`, `followup_reading`, `storyboard`, `image_note`,
  `back_pages`, `feedback_classify`.''')

# --- §4.9: de ene poort voor vrije tekst heeft een eigen functie; elke opdracht wordt als geheel nog eens nagekeken
v('''def phrase_problems(text: str, *, editorial: Standard) -> list[dict]
    # {"kind": "forbidden" | "brand", "found", "instead"}; ook voor de verhaalkaart (E-STORY2) en 'Samen praten' (E-BOOK)
''', '''def phrase_problems(text: str, *, editorial: Standard, keep: Collection[str] = ()) -> list[dict]
    # {"kind": "forbidden" | "brand", "found", "instead"}; ook voor de verhaalkaart (E-STORY2) en 'Samen praten' (E-BOOK);
    # keep: merkwoorden waarvoor een mens 'keep' koos (story_brief.brands, §18.4)
''')
v('''def brief_checks(brief: Mapping[str, Any], *, lock: Mapping, figures: Sequence[Mapping], entities: Sequence[Entity],
                 previous: Sequence[Mapping], rooms: Standard) -> list[dict]         # §5.3 en §18.6
''', '''def brief_checks(brief: Mapping[str, Any], *, lock: Mapping, figures: Sequence[Mapping], entities: Sequence[Entity],
                 previous: Sequence[Mapping], rooms: Standard, template: Standard) -> list[dict]     # §5.3, §18.6 en de poort van §18.7
''')
v('''class PromptCompileError(ValidationError): ...      # open plaatshouder, ontbrekende canon, onbekende referentie
def compile_scene_prompt(*, brief: Mapping, view: RoomView, plate: Mapping[str, Any], references: Sequence[ReferenceUse],
                         template: Standard, style: Standard, image_size: str = "4K",
                         corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt
    # plate: het item uit reference_plan.plates {plate_key, sha256, is_mock}; corrections: [{slot, text, question}];
    # geen verhaaltekst en geen titel in de opdracht (§18.7)
def compile_cover_prompt(*, cover_brief: Mapping, references: Sequence[ReferenceUse], template: Standard, style: Standard,
                         image_size: str = "4K", corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt
def compile_reference_prompt(*, plan_item: Mapping, references: Sequence[ReferenceUse], template: Standard, style: Standard,
                             view: RoomView | None = None,''', '''class PromptCompileError(ValidationError): ...      # open plaatshouder, ontbrekende canon, onbekende referentie, vrije tekst
def never_in_prompt(*, lock: Mapping[str, Any], figures: Sequence[Mapping], entities: Sequence[Entity]) -> tuple[str, ...]
    # wat nooit in een beeldopdracht mag staan: titel, ondertitel, de acht teksten en elke naam uit het gezin (§18.7)
def free_text_problems(text: str, *, template: Standard, never: Sequence[str]) -> list[str]
    # de ene poort voor vrije tekst van een model of een mens; NL, leeg = goed
def compile_scene_prompt(*, brief: Mapping, view: RoomView, plate: Mapping[str, Any], references: Sequence[ReferenceUse],
                         template: Standard, style: Standard, never: Sequence[str], image_size: str = "4K",
                         corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt
    # plate: het item uit reference_plan.plates {plate_key, sha256, is_mock}; corrections: [{slot, text, question}];
    # geen verhaaltekst, titel of naam in de opdracht (§18.7): elke compile_* houdt de hele opdracht nog eens naast never
def compile_cover_prompt(*, cover_brief: Mapping, references: Sequence[ReferenceUse], template: Standard, style: Standard,
                         never: Sequence[str], image_size: str = "4K",
                         corrections: Sequence[Mapping[str, str]] = ()) -> CompiledPrompt
def compile_reference_prompt(*, plan_item: Mapping, references: Sequence[ReferenceUse], template: Standard, style: Standard,
                             never: Sequence[str], view: RoomView | None = None,''')

# --- §18.10, §18.11, §18.16: de proef van de controleur krijgt een eigen pakket
v('''- De controleur is pas te vertrouwen als hij de bekende fouten vindt. Dat toetst T14 met de afgekeurde Noah-platen, en
  met een echt model pas na een goedgekeurd budget.
''', '''- De controleur is pas te vertrouwen als hij de bekende fouten vindt. Dat toetst PROEF (§18.16) met de afgekeurde
  Noah-platen, en met een echt model pas na een goedgekeurd budget. Tot dan is `visual_checks` voorlopig en zegt het
  reviewpakket dat (§18.11).
''')
v('''naam’ of anders: ‘let op hoe er over [naam] wordt gesproken’ (deel 12, antwoord 10 bij specificatie 02).''', '''naam’ of anders: ‘let op hoe er over [naam] wordt gesproken’ (deel 12, antwoord 10 bij specificatie 02). Zolang
`visual_checks` voorlopig is, staat er ook: ‘de automatische beeldcontrole is nog niet getest met de bekende fouten; kijk
zelf naar elke plaat’ (`checker_unproven`).''')
v('''| T14 | een volledige proefproductie voor alle zes gezinnen (met een gemaakt geval voor `baby_joins_in`); de afgekeurde Noah-platen en Noah A en B moeten afvallen en de goedgekeurde slagen, zover code dat zonder echt model kan zien |
''', '''| T14 | een volledige proefproductie voor alle zes gezinnen (met een gemaakt geval voor `baby_joins_in`); een generale repetitie: elke vraag van een volledige proefproductie gaat zonder netwerk langs de echte adapters |
| PROEF (nieuw) | `python -m kinderboek.orchestrator.trials`: `plate` (dezelfde proefplaat bij Google en OpenAI), `checker` (de afgekeurde Noah-platen en Noah A en B moeten afvallen, de goedgekeurde slagen, met precies dezelfde vragen als in een boek) en `series` (1, 6 of 18 boeken; elke fout, correctie, aanroep en kostenpost geteld naast de grens van deel 7). Alles buiten de boeken om, met een eigen budget; kiezen en vrijgeven doet een mens |
| KERN2 (nieuw) | de achterstand van de kern met migratie 0008 (§9.1): alleen extra bewaking, geen bestaande rij verandert |

De volgorde: SV2 en PROEF eerst, want zonder die twee kan het echte testboek Noah niet; daarna LAB, T14 en KERN2.
''')
v('''## Bijlage A. De migratie `NNNN_production_engine.sql` (pakket S0)''', (Path(__file__).parent / "dekking.txt").read_text(encoding="utf-8").rstrip("\n") + '''

## Bijlage A. De migratie `NNNN_production_engine.sql` (pakket S0)''')

v('''16:9 bijsnijden naar 2:1 als de dienst geen 2:1 kent; dezelfde proefplaat met Google en OpenAI, pas na een goedgekeurd budget; prijzen opnieuw nakijken''',
  '''16:9 bijsnijden naar 2:1 als de dienst geen 2:1 kent; prijzen opnieuw nakijken''')

# --- §4.10 en §4.11: de opdrachtregel en de drie proeven
v('''| `resume JOB --actor NAAM --reason TEKST` | `resume_job` |
''', '''| `resume JOB --actor NAAM --reason TEKST` | `resume_job` |
| `decide JOB --kind SOORT --actor NAAM --reason TEKST [--data JSON]` | `decide`; zonder `--kind` toont hij welke beslissing er wacht en met welke opdracht je die neemt (ook het gezinsportret) |
| `budget JOB --project EURO\\|--job EURO --actor NAAM --reason TEKST` | het budget van het project of van de productie, via `decide` en `backend.production` |
| `masters list\\|import\\|release\\|retire …` | de merkmasters (`backend.references`) en de kamerplaten (`backend.rooms`); vrijgeven vraagt altijd een naam |
''')
v('''volledige mockproductie tot `awaiting_human_review` en drukt job_id, de paden van de review-PDF en het manifest, en
de waarschuwing dat alles MOCK is.
''', '''volledige mockproductie tot `awaiting_human_review` en drukt job_id, de paden van de review-PDF en het manifest, en
de waarschuwing dat alles MOCK is. Bij het gezinsportret stopt hij en zegt hij hoe je verder gaat; met
`--approve-as NAAM` gaat hij door onder die naam (de engine verzint nooit een naam).

`kinderboek.orchestrator.trials` (PROEF): `main(argv: Sequence[str] | None = None) -> int`; `python -m
kinderboek.orchestrator.trials plate|checker|series` (§18.16): de proefplaat bij twee diensten, de proef van de
controleur en de testreeks. Live weigert hij met één lijst van wat nog ontbreekt.
''')

# --- §4.5 en §18.11: een plek op een plaat, overal in dezelfde vorm
v('''"image_index": int?}]}`; de gateway weigert een andere vorm als `malformed`.
''', '''"image_index": int?}]}`; de gateway weigert een andere vorm als `malformed`. `region` is altijd `{"x", "y", "w",
"h"}` in procenten van het beeld met nummer `image_index` (§2.2). Geen enkele vraag noemt een eenheid: een model kan
geen procenten schatten, dus de echte adapter vraagt beeldpunten van het beeld zoals hij het verstuurt en rekent ze om
(spec 04 §11).
''')
v('''3. Eén vraag aan de rol `vision` (`search_places`): waar staat dit op de plaat? Het antwoord heeft `region = {"x",
   "y"}` (deel van de plaat). Alleen `pass` met zekerheid `medium` of `high`, en alleen een plek binnen de
   geschilderde vlakken of een vaste plek van de kamer. De eerste vijf die kloppen, komen in het boek.''',
  '''3. Eén vraag aan de rol `vision` (`search_places`): waar staat dit op de plaat? Het antwoord heeft `region` in de
   vaste vorm (§4.5); het midden daarvan, als deel van de plaat, wordt `x` en `y` van het zoekding. Alleen `pass` met
   zekerheid `medium` of `high`, en alleen een midden binnen de geschilderde vlakken of op een vaste plek van de
   kamer. De eerste vijf die kloppen, komen in het boek.''')


def main(schrijf: bool) -> int:
    teksten = {}
    fout = 0
    for nr, (bestand, oud, nieuw) in enumerate(V, 1):
        tekst = teksten.setdefault(bestand, bestand.read_text(encoding="utf-8"))
        aantal = tekst.count(oud)
        if aantal != 1:
            fout += 1
            print(f"FOUT {nr}: {aantal} keer gevonden in {bestand.name}: {oud[:90]!r}")
            continue
        teksten[bestand] = tekst.replace(oud, nieuw)
    print(f"{len(V)} vervangingen, {fout} fout")
    if schrijf and not fout:
        for bestand, tekst in teksten.items():
            bestand.write_text(tekst, encoding="utf-8")
            print("geschreven:", bestand)
    return fout


if __name__ == "__main__":
    raise SystemExit(main("--schrijf" in sys.argv))
