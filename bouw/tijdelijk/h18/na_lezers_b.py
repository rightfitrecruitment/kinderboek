"""Tweede reeks wijzigingen in het ontwerp na de kruislezing: de 31 besluiten. Elke vervanging past precies één keer.

Raakt §17 en §4.6 niet: die veranderen samen met de code, bij het samenvoegen van ronde 5a en in de startcommit van ronde 5.
"""
import sys
from pathlib import Path

REPO = Path("/home/user/kinderboek")
ONTWERP = REPO / "docs/ONTWERP-PRODUCTIE-ENGINE.md"

V = []   # (bestand, oud, nieuw)


def v(oud, nieuw, bestand=ONTWERP):
    V.append((bestand, oud, nieuw))


# ---------------------------------------------------------------------------------------------- §2.3
v('''| `human_decision` | '' | human | `kind, actor, reason, cause, data{}` (kolom `job_id` = de productie; nooit samengevoegd met een gelijk besluit) |''',
  '''| `human_decision` | '' | human | `kind, actor, reason, status_reason, cause, data{}` (kolom `job_id` = de productie; `status_reason` en `cause` = waarom de productie stilstond toen het besluit viel, leeg als zij niet stilstond; nooit samengevoegd met een gelijk besluit) |''')

# ---------------------------------------------------------------------------------------------- §4.9
v('''def build_lock(manuscript: ArtifactRecord, review: ArtifactRecord, *,
               previous: Mapping[str, Any] | None = None) -> dict   # zonder scene_ids (die vult LOCK_STEP); impact t.o.v. previous
''', '''def build_lock(manuscript: ArtifactRecord, review: ArtifactRecord, *, previous: Mapping[str, Any] | None = None,
               waived: Sequence[Mapping[str, Any]] = ()) -> dict   # zonder scene_ids (die vult LOCK_STEP); impact t.o.v. previous
    # waived = de uitkomst van waived_findings; de vergrendeling bewaart haar (§18.5)
def waived_findings(review: Mapping[str, Any], *, results: Sequence[QAResult], labels: Sequence[QALabel],
                    decisions: Sequence[Mapping[str, Any]] = ()) -> list[dict]
    # wat een mens aanvaardde of onterecht noemde: [{finding_id, label, actor, reason}]; ook 'accept' bij twijfel over het
    # thema (decisions: de inhoud van de human_decision-documenten); voor passes, build_lock en MANUSCRIPT_STEP (E-STORY2)
def plate_problems(plate: Mapping[str, Any], *, figures: Sequence[Mapping[str, Any]], things: Sequence[Mapping[str, Any]],
                   rooms: Standard) -> list[dict]
    # wie en wat er op één plaat staat (§18.5): [{"check", "detail"}], leeg = goed; ook voor de kaart (E-STORY2) en een
    # brief_change (E-VIS1)
''')
v('''def tidy_quotes(text: str) -> str                   # rechte aanhalingstekens en apostrofs gekruld: ‘Kijk!’, auto’s, ’s avonds
''', '''def tidy_quotes(text: str, *, editorial: Standard) -> str   # rechte aanhalingstekens en apostrofs gekruld: ‘Kijk!’, auto’s,
    # ’s avonds; welke afgekorte woorden met een apostrof beginnen, staat als lijst in editorial@1.1
''')
v('''def brief_checks(brief: Mapping[str, Any], *, lock: Mapping, figures: Sequence[Mapping], entities: Sequence[Entity],
                 previous: Sequence[Mapping], rooms: Standard, template: Standard) -> list[dict]     # §5.3, §18.6 en de poort van §18.7
''', '''def brief_checks(brief: Mapping[str, Any], *, plate: Mapping[str, Any], lock: Mapping, figures: Sequence[Mapping],
                 entities: Sequence[Entity], previous: Sequence[Mapping], rooms: Standard, template: Standard,
                 editorial: Standard) -> list[dict]
    # §5.3, §18.6 en de poort van §18.7; plate = het item van deze bladzijde uit storyboard.plates
''')
v('''def never_in_prompt(*, lock: Mapping[str, Any], figures: Sequence[Mapping], entities: Sequence[Entity]) -> tuple[str, ...]
    # wat nooit in een beeldopdracht mag staan: titel, ondertitel, de acht teksten en elke naam uit het gezin (§18.7)
''', '''def never_in_prompt(*, lock: Mapping[str, Any], figures: Sequence[Mapping], entities: Sequence[Entity],
                    editorial: Standard) -> tuple[str, ...]
    # wat nooit in een beeldopdracht mag staan: titel, ondertitel, de acht teksten, elke naam uit het gezin en elk merkwoord
    # (§18.7)
''')
v('''def plan_references(entities: Sequence[Entity], storyboard: Mapping, *, figures: Sequence[Mapping], plates: Sequence[Mapping],
                    standard: Standard) -> dict     # inhoud reference_plan (§18.8); elke ref_key in de vorm van ref_scope (§4.6)
def portrait_order(figures: Sequence[Mapping]) -> list[dict]        # van links naar rechts: {"figure_id", "name"}
''', '''def plan_references(entities: Sequence[Entity], storyboard: Mapping, *, figures: Sequence[Mapping], toy: Mapping | None,
                    plates: Sequence[Mapping], standard: Standard) -> dict   # inhoud reference_plan (§18.8); elke ref_key in de
    # vorm van ref_scope (§4.6)
def portrait_order(figures: Sequence[Mapping], *, toy: Mapping | None = None) -> list[dict]
    # van links naar rechts: {"figure_id", "name"}; heeft de knuffel een naam, dan "Lucas met Beer"
''')
v('''def deterministic_checks(inp: ImageCheckInput, *, standard: Standard, cover_standard: Standard, is_mock: bool) -> list[QAFinding]
def vision_checks(target: str, *, standard: Standard, cover_standard: Standard, first_plate: bool = False) -> tuple[VisionCheck, ...]
''', '''def deterministic_checks(inp: ImageCheckInput, *, standard: Standard, cover_standard: Standard, is_mock: bool) -> list[QAFinding]
def paper_problems(data: bytes, *, standard: Standard) -> list[str]
    # vraag 3 en 5 op één bestand: links leeg en de kleur van het papier; NL, leeg = goed. E-REF meet hiermee elke kamerplaat
    # vóór het eerste betaalde beeld (§18.8)
def vision_checks(target: str, *, brief: Mapping[str, Any], standard: Standard, cover_standard: Standard,
                  previous: Mapping[str, Any] | None = None) -> tuple[VisionCheck, ...]
    # alleen de vragen die bij deze brief horen (applies_when, §18.10); previous = de brief van de vorige plaat
def skipped_questions(target: str, *, brief: Mapping[str, Any], standard: Standard, cover_standard: Standard,
                      previous: Mapping[str, Any] | None = None) -> list[dict]   # [{question, reason}], voor het rapport
''')
v('''def judge_image(ctx: StepContext, inp: ImageCheckInput, *, story_text: str = "", references: Sequence[ImageInput] = (),
                attempt: int = 1, first_plate: bool = False) -> list[QAFinding]
''', '''def judge_image(ctx: StepContext, inp: ImageCheckInput, *, story_text: str = "", references: Sequence[ImageInput] = (),
                previous: Mapping[str, Any] | None = None, attempt: int = 1) -> list[QAFinding]
''')
v('''def corrections_from(findings: Sequence[QAResult], *, brief: Mapping[str, Any], checks: Standard) -> list[dict]
''', '''def corrections_from(findings: Sequence[QAResult], *, brief: Mapping[str, Any], checks: Standard,
                     cover_checks: Standard) -> list[dict]
''')

# ---------------------------------------------------------------------------------------------- §6.1, §6.2, §6.3, §6.8
v('''      ze zijn. Komt een oudere invoer terug (A → B → A), dan draait de stap gewoon; de gateway hergebruikt dan de
      antwoorden uit het grootboek (zelfde sleutel en vraag), dus zonder nieuwe betaalde aanroep.
''', '''      ze zijn. Komt een oudere invoer terug (A → B → A), dan draait de stap gewoon; de gateway hergebruikt dan de
      antwoorden uit het grootboek (zelfde sleutel en vraag), dus zonder nieuwe betaalde aanroep. Alleen een beeld
      wordt dan wel opnieuw gemaakt: een nieuwe poging krijgt altijd een nieuw nummer (§6.3 punt 1).
''')
v('''het grootboek (ook bij A → B → A) geeft zo het bestaande beeld terug, met zijn status. Geeft de dienst bij een
andere aanroep''', '''het grootboek (na een onderbreking) geeft zo het bestaande beeld terug, met zijn status. Geeft de dienst bij een
andere aanroep''')
v('''1. `key = idempotency_key(project_id, step_key, scope, purpose, sequence)`, `h = request_hash(request)`. Een stap
   die dezelfde vraag bewust opnieuw stelt (een nieuwe beeldpoging), geeft een ander `sequence` (de poging).
''', '''1. `key = idempotency_key(project_id, step_key, scope, purpose, sequence)`, `h = request_hash(request)`. Een stap
   die dezelfde vraag bewust opnieuw stelt, geeft een ander `sequence`:
   - **bij een beeld** 1 plus het aantal beelden van deze scope in dit project dat al een `image_qa_report` heeft. Een
     nieuwe poging geeft zo altijd een nieuw beeld, ook als een mens twee keer precies hetzelfde vraagt; na een
     onderbreking is het nummer nog hetzelfde en komt het betaalde antwoord terug;
   - **bij elke andere vraag** `ctx.sequence_base()` plus een eigen nummer onder de 100 (de versie, de ronde, de
     lezing). De basis is 100 keer het aantal besluiten `retry` van een mens over deze stap in dit project die vielen
     nadat de inhoud was afgekeurd (`status_reason` = `editorial_not_passed`, `visual_qa_not_passed` of
     `book_check_failed`). Zonder die basis kreeg de stap na zo'n besluit het afgekeurde antwoord weer uit het
     grootboek. Een `retry` na een storing telt niet mee: wat al betaald is, blijft bruikbaar. De twee lezingen van een
     beeld (1 en 2) hebben geen basis nodig: een ander beeld is een andere vraag.
''')
v('''`reset_step` van de geblokkeerde stap + `queued`, met een nieuw venster; geweigerd bij `provider_rejected` ("een geweigerde vraag wordt nooit opnieuw gestuurd; pas de invoer aan of stop") |''',
  '''`reset_step` van de geblokkeerde stap + `queued`, met een nieuw venster en, als de inhoud was afgekeurd, nieuwe vraagnummers (§6.3 punt 1); geweigerd bij `provider_rejected` ("een geweigerde vraag wordt nooit opnieuw gestuurd; pas de invoer aan of stop"). `data.step_key` en `data.scope` mogen ontbreken: het besluit legt dan de stap uit `status_detail` vast. `data.note` (mag leeg) gaat als extra opdracht mee in de volgende vraag van `story_concept`, `manuscript`, `storyboard` of `layout`; bij `scene_art` is dat `data.brief_change` (§18.9) |''')

# ---------------------------------------------------------------------------------------------- §18.3
v('''**De regels van `intake_rules@1.2`.** ‘Leeg’ = geen inhoudelijk antwoord (`not_answered`, `unknown`), tenzij het
contract die toestand bij dat veld als antwoord noemt (`design_freely`, `nothing_noticed`).
''', '''**De regels van `intake_rules@1.2`.** ‘Leeg’ = een toestand die in het contract `counts_as_answer: false` heeft
(`not_answered`, `unknown`, `not_applicable`), behalve `unknown` bij een veld met `unknown_counts`. Een veld waarvan de
voorwaarde (`ask_when`) niet geldt, is nooit leeg: het is niet gevraagd.
''')
v('''| IV-08 | geen persoonskaart; een kaart zonder''', '''| IV-08 | geen persoonskaart, of geen volwassene bij de kaarten; een kaart zonder''')
v('''| IV-12 | ‘merkt er niks van’ naast een ander gevoel bij `child_feelings` | MARKEER `conflict`: geen van beide is een feit |
''', '''| IV-12 | ‘merkt er niks van’ naast een ander gevoel bij `child_feelings` | STOP-VRAAG: de antwoorden botsen (poort 1 van Standaard V2) |
''')
v('''| IV-18 | nieuw: het minimum voor een verhaal (`minimum_for_story` van het contract) | STOP-VRAAG |
''', '''| IV-18 | nieuw: het minimum voor een verhaal (`minimum_for_story` van het contract) | STOP-VRAAG |
| IV-19 | nieuw: een ander veld dat het contract verplicht noemt en waar geen regel hierboven over gaat, is leeg (bijvoorbeeld de maand van de geboorte, of met wie het bijzondere moment is) | STOP-VRAAG: één vraag met alles wat nog ontbreekt |
''')
v('''  code ‘geen’ (`chosen_by: engine`); de ouder ziet het op het gezinsportret.
''', '''  code ‘geen’ (`chosen_by: engine`); de ouder ziet het op het gezinsportret.
- De stap zet bij elke persoonskaart `adult` (waar of niet waar). Volwassen zijn moeder, vader, oma, opa, tante, oom en
  ‘iemand anders’; broer en zus niet. De lijst staat in `intake_rules@1.2` (voorstel).
''')
v('''              "fact_ids": ["…"], "relation_label": "moeder",
''', '''              "fact_ids": ["…"], "relation_label": "moeder", "adult": true,
''')
v('''              "image_words": "a woman with brown hair in a bun, light skin, no glasses"}],
''', '''              "image_words": "a woman with brown hair in a bun, light skin, no glasses, visibly pregnant"}],
''')
v(''' "minimum": {"special_moment": true, "interests": true, "one_of": ["laughs_about", "catchphrase"]}}
```
''', ''' "minimum": {"special_moment": true, "interests": true, "one_of": ["laughs_about", "catchphrase"]},
 "exclusions": [{"fact_id": "F031", "kind": "hard", "text": "Niet over het ziekenhuis praten.", "words": ["ziekenhuis"]}]}
```
''')
v('''  tekst van een ouder komt er nooit in. De woorden voor een relatie (`a man`, `an older woman`) en voor de baby staan
  in `personalization_rules@0.3`.
''', '''  tekst van een ouder komt er nooit in. De woorden voor een relatie (`a man`, `an older woman`) en voor de baby staan
  in `personalization_rules@0.3`. Is ‘zwanger’ aangevinkt, dan eindigen ze met de vaste woorden voor een dikke buik uit
  dezelfde standaard (`visibly pregnant`). Dat is de enige plek waar een beeldopdracht iets over een zwangere buik zegt.
- **Wat niet mag** (`exclusions[]`, spec 02 §7.10): per wens uit `must_avoid` de soort en de woorden. `hard` = ‘noem X
  niet’, `measure` = ‘niet te veel X’, `tone` = ‘niet te spannend’. De vraag van IV-11 geeft per wens ook de soort en de
  woorden; `intake_validate` legt ze vast en de analyse neemt ze over. Code neemt alleen een woord over dat letterlijk in
  de tekst van de ouder staat, en een soort die niet klopt, telt als `hard`. Zonder woord toetst alleen de feitenlezer
  (H4). De brief geeft ze door aan de schrijver, de lezers, het storyboard en de kaft.
''')

# ---------------------------------------------------------------------------------------------- §18.4
v(''' "things": [{"thing_id": "thing:1", "name": "auto's", "words": "a set of four small wooden toy cars", "count": 4, "sources": ["F013"]}],
''', ''' "things": [{"thing_id": "thing:1", "name": "auto's", "words": "a set of four small wooden toy cars", "count": 4, "small": true,
             "sources": ["F013"]}],
''')
v('''            "who": ["child", "person:mama"], "things": ["thing:1"], "action": "…", "feeling": "…", "hook": "…"}]}
```
''', '''            "who": ["child", "person:mama"], "things": ["thing:1"], "baby": "", "action": "…", "feeling": "…", "hook": "…"}]}
```

`small` = past in de mond van een baby; de schrijver zegt het, bij twijfel `true`. `baby` = `""` (geen baby op deze
plaat), `awake` of `asleep`.
''')
v('''   geen baby als figuur voor de geboorte; de kamers kunnen (`choose_views` zonder problemen); geen verboden zin; twee
   platen achter elkaar met dezelfde kijkhoek hebben niet dezelfde handeling.
''', '''   de kamers kunnen (`choose_views` zonder problemen), en daarna per bladzijde `plate_problems` (§18.5) met de kijkhoek
   die code koos: zo valt een kaart af waarin de baby slaapt op een plaat zonder bedje; geen verboden zin; twee platen
   achter elkaar met dezelfde kijkhoek hebben niet dezelfde handeling.
''')

# ---------------------------------------------------------------------------------------------- §18.5
v('''  plate{plate_key, room, view, distance, light, who[], things[], action, hook}}`. De schrijver levert `text`,
  `emphasis`, `who`, `things`, `action` en `hook`. `plate_key`, `room`, `view`, `distance` en `light` zet code erin,
  uit `story_concept.plates`; de schrijver kan ze niet wijzigen. `things[]` van de gekozen kaart gaat ongewijzigd mee
  op het hoogste niveau van het manuscript.
- `manuscript_lock.spreads[]` neemt `emphasis` en `plate` over en `manuscript_lock.things` de dingen. Het storyboard
  en de opmaak lezen alleen de vergrendeling, nooit de kaart.
''', '''  plate{plate_key, room, view, distance, light, who[], things[], baby, action, hook}}`. De schrijver levert `text`,
  `emphasis`, `who`, `things`, `baby`, `action` en `hook`. `plate_key`, `room`, `view`, `distance` en `light` zet code
  erin, uit `story_concept.plates`; de schrijver kan ze niet wijzigen. `things[]` van de gekozen kaart gaat ongewijzigd
  mee op het hoogste niveau van het manuscript.
- **Wie en wat er op een plaat staat**, toetst één functie (`plate_problems`), voor de kaart, de tekst (`code_checks`,
  blokkerend) en een `brief_change`: elke figuur en elk ding bestaat en staat er één keer; hooguit 4 figuren; `baby` is
  gevuld als de baby in `who` staat en anders leeg; geen baby voor de geboorte; `asleep` alleen in een kijkhoek met een
  vlak `cot`.
- `manuscript_lock.spreads[]` neemt `emphasis` en `plate` over en `manuscript_lock.things` de dingen. Het storyboard
  en de opmaak lezen alleen de vergrendeling, nooit de kaart. Verschilt `plate{}` van dezelfde bladzijde in de vorige
  vergrendeling, dan telt die bladzijde in `impact.change_kinds` minstens als `action`, ook als de lezer `wording` zei:
  dat rekent `build_lock` uit. Het storyboard vraagt die brief dan opnieuw (§5.9).
- **Vergrendelen na een besluit van een mens.** Wat een mens aanvaardde of onterecht noemde, en `accept` bij twijfel over
  het thema, geeft `waived_findings` als lijst. De labels en dat besluit zijn invoer van `manuscript_lock`; `passes`
  telt die bevindingen niet meer mee en de vergrendeling bewaart de lijst in `waived[{finding_id, label, actor,
  reason}]`. Elke rij in `qa_results` over de tekst heeft daarom `evidence.finding_id` (bij een codecontrole
  `code:<check>:<bladzijde>`).
''')
v('''`laugh_places[{spread_no, quote}]`, `stumbles[{spread_no, quote, why}]`, `parts[''',
  '''`laugh_places[{spread_no, quote}]`, `stumbles[{spread_no, quote, why, severity}]`, `explaining[{spread_no, quote}]` (elke zin die uitlegt in plaats van laat zien), `parts[''')
v('''  onderdeel met `no` of `unknown`, een criterium `insufficient` of `unknown`, minder dan drie lachplekken op
  verschillende bladzijden, geen antwoord op ‘wat wil het kind’, en `decorative` of `doubt` worden een bevinding van
  minstens `major`. `passes` kijkt alleen naar bevindingen; er is geen totaalscore.
''', '''  onderdeel met `no` of `unknown`, een criterium `insufficient` of `unknown`, een PL-toets met `no` of `unknown`, minder
  dan drie lachplekken op verschillende bladzijden, meer dan één zin uitleg op een bladzijde, geen antwoord op ‘wat wil
  het kind’, en `decorative` of `doubt` worden een bevinding van minstens `major`. Een haperende zin krijgt de ernst die
  de lezer geeft: `major` of `polish`. `passes` kijkt alleen naar bevindingen; er is geen totaalscore.
''')
v('''  (te weinig lachplekken, thema) wijst de lezer aan op de bladzijden waar het moet gebeuren, anders gaan alle
  bladzijden terug. Na de derde versie: is er alleen nog''', '''  (te weinig lachplekken, thema) wijst de lezer aan op de bladzijden waar het moet gebeuren, anders gaan alle
  bladzijden terug. Na de derde versie sinds de laatste vergrendeling of het laatste besluit van een mens over deze stap
  (wat later is): is er alleen nog''')
v('''  `stumble`, `part:1` … `part:6`, `forbidden_phrase`, `brand`, `names`, `text_fits` en `emphasis`.
''', '''  `stumble`, `explaining`, `pl_check`, `part:1` … `part:6`, `forbidden_phrase`, `brand`, `names`, `plate`, `text_fits` en
  `emphasis`.
''')

# ---------------------------------------------------------------------------------------------- §18.6
v('''  de vergrendeling) en `plates[{scene_id, plate_key, zones[]}]`. De kleren worden één keer bedacht en blijven daarna
  gelijk; bij het kind volgen ze vraag 4 (`clothing`). Een later storyboard vraagt ze alleen opnieuw voor een nieuwe
  figuur of na een opmerking over de kleren.
''', '''  de vergrendeling) en `plates[{scene_id, plate_key, zones[], who[], things[], baby}]`: de vergrendelde plaat plus wat een
  mens daarna vroeg. Een brief wordt altijd aan dit item getoetst. De kleren worden één keer bedacht en blijven daarna
  gelijk; bij het kind volgen ze vraag 4 (`clothing`). Een later storyboard vraagt ze alleen opnieuw voor een nieuwe
  figuur of na een opmerking over de kleren (`about = "clothes"`, §18.8 en §18.12).
- **Hoe iemand eruitziet en wat hij op deze plaat draagt, zet code in de brief**, nooit het model: `words` =
  `figures[].image_words`, letterlijk; `outfit` = de Engelse woorden bij `clothing`. `book` geeft `outfits[].words`,
  `pyjama` geeft `outfits[].pyjama_words`, en `sleeping_bag` geeft de vaste woorden uit `storyboard@0.2`; die laatste
  geldt alleen en altijd voor een slapende baby. De kaft (`cover_brief.figures[]`) en het portret (`reference_plan`)
  krijgen dezelfde velden. De beeldopdracht en de controle gebruiken alleen `words` en `outfit`, nooit `name`.
''')
v(''' "characters_and_poses": [{"figure_id": "child", "entity_id": 3, "name": "Noah", "zone": "rug", "clothing": "book",
    "action": "…", "emotion": "…", "body_language": "…", "gaze": "…", "asleep": false}],
''', ''' "characters_and_poses": [{"figure_id": "child", "entity_id": 3, "name": "Noah", "adult": false, "words": "…", "zone": "rug",
    "clothing": "book", "outfit": "…", "action": "…", "emotion": "…", "body_language": "…", "gaze": "…", "asleep": false}],
''')
v('''- **`brief_checks`** (code), naast wat uit §5.3 blijft gelden: elke `zone` bestaat in deze kijkhoek; elke figuur en
  elk ding van de vergrendelde plaat staat erop en niemand anders; hooguit 4 figuren; elk ding uit de lijst van het
  boek; één handeling per figuur; `clothing` is `book` of `pyjama`; geen baby voor de geboorte; geen dikke buik zonder
  vinkje; **veilig slapen:** slaapt de baby, dan op de rug, in een slaapzak, alleen, in het eigen bedje (vlak met
  `cot`), met geen enkel ding in dat vlak; geen klein ding in het vlak van de baby.
''', '''- **`brief_checks`** (code), naast wat uit §5.3 blijft gelden: elke `zone` bestaat in deze kijkhoek; elke figuur en
  elk ding van het plaat-item staat erop en niemand anders; hooguit 4 figuren; elk ding uit de lijst van het
  boek; één handeling per figuur; `clothing` is `book` of `pyjama`, en `sleeping_bag` alleen en altijd bij een slapende
  baby; `asleep` is gelijk aan het plaat-item; geen baby voor de geboorte; geen woord over een zwangere buik in de vrije
  tekst (die woorden zet code). Een ding van deze plaat onder de kleren, zoals de bal van Lucas, mag: dat is spelen.
  **Veilig slapen:** slaapt de baby, dan op de rug, in een slaapzak, alleen, in het eigen bedje (het vlak `cot`), met
  geen enkel ding in dat vlak; geen klein ding (`small`) in het vlak van de baby, wakker of slapend.
''')
v('''  (`view_wish`); code kiest met `choose_views`, met de zeven andere platen als vaste keuze, en weigert wat de grenzen
  breekt. De nieuwe plaat staat dan in de scènebrief en in `storyboard.plates`; de vergrendeling verandert niet.
''', '''  (`view_wish`); code kiest met `choose_views`, met de zeven andere platen als vaste keuze, en weigert wat de grenzen
  breekt. Vraagt de mens om een ander gezinslid of een ander ding, dan mag het model voor die bladzijde ook `who` en
  `things` geven, uit het gezin en de dingen van het boek; `plate_problems` keurt ze. Het nieuwe plaat-item staat in
  `storyboard.plates`; de vergrendeling verandert niet.
''')
v('''- **De kaft:** `cover_brief@cover` heeft de velden van spec 03 §7.3, met `figures[]`, `things[]` en `clothing` zoals
  hierboven. Titel''', '''- **De kaft:** `cover_brief@cover` heeft de velden van spec 03 §7.3, met `figures[{figure_id, adult, words, clothing,
  outfit, …}]` en `things[]` zoals hierboven. Titel''')

# ---------------------------------------------------------------------------------------------- §18.7
v('''| P05 | wie, waar (de Engelse woorden van het vlak), één handeling, houding, blik, dingen met hun aantal, afstand en compositie |
''', '''| P05 | wie (`words`), in welke kleren (`outfit`), waar (de Engelse woorden van het vlak), één handeling, houding, blik, dingen met hun aantal, afstand en compositie |
''')
v('''| P07 | wat gelijk blijft: gezichten, kleren en maten van het portret, de dingen van de vorige plaat op hun plek |
''', '''| P07 | wat gelijk blijft: gezichten, haar, bril en maten van het portret, de kleren die hierboven staan, de dingen van de vorige plaat op hun plek |
''')
v('''  aanhalingstekens, zonder een stuk van het verhaal of de titel (vier woorden of meer achter elkaar), zonder merk en
  zonder naam uit het gezin. De woordenlijst waaraan code een Nederlandse zin herkent, staat in `prompt_template@2.0`.
  Wat er niet door komt, is bij een brief een bevinding van `brief_checks` en bij het samenstellen een
  `PromptCompileError`; er wordt nooit stilletjes iets weggelaten. De poort is één functie (`free_text_problems`), en
  elke `compile_*` houdt aan het eind de hele opdracht nog eens naast `never_in_prompt`.
''', '''  aanhalingstekens, zonder een stuk van het verhaal of de titel, zonder merk en zonder naam uit het gezin. Een tekst van
  minder dan vier woorden (een korte titel, een naam, een merk) wordt als geheel gezocht, een langere per vier woorden
  achter elkaar. Een naam telt als heel woord met zijn hoofdletter: “Bunny” wordt geweigerd, “a cuddly bunny” niet. De
  woordenlijst waaraan code een Nederlandse zin herkent, staat in `prompt_template@2.0`.
  Wat er niet door komt, is bij een brief een bevinding van `brief_checks` en bij het samenstellen een
  `PromptCompileError`; er wordt nooit stilletjes iets weggelaten. De poort is één functie (`free_text_problems`), en
  elke `compile_*` houdt aan het eind de hele opdracht nog eens naast `never_in_prompt`. Titel, teksten en namen leest de
  stap alleen voor deze poort; ze staan niet in haar invoer, want ze veranderen geen opdracht (§18.14).
- **Een correctie die terugkomt.** Vraagt een latere poging om precies dezelfde correctie, dan staat zij één keer in de
  opdracht en telt `prompt_manifest.corrections[]` in `times` hoe vaak zij is gevraagd. Zo verschilt het manifest en komt
  er echt een nieuwe poging; zonder die telling zou de runner `scene_art` overslaan als ‘niets veranderd’.
''')
v('''  eerste voorbeeld als beeld 1. Van de stijlvoorbeelden kiest code het juiste voor ver of dichtbij, zoals
  `style_profile@0.1` zegt.
''', '''  eerste voorbeeld als beeld 1. Er zijn twee stijlvoorbeelden, elk een eigen master: `VIS-S02` (Noah pagina 1) voor een
  hele kamer en `VIS-S03` (Noah pagina 3) voor dichterbij. Code kiest er één met `distance` van de kijkhoek; de kaft
  gebruikt dichterbij.
''')

# ---------------------------------------------------------------------------------------------- §18.8
v('''   als referentie `MOCK-<plate_key>` (rol `location`, `is_mock = 1`) wordt bewaard. Masters in mock: `MOCK-VIS-S02`,
   `MOCK-VIS-L02`. Ontbreekt er live een master of een plaat, dan `blocked` `master_missing` met precies welke, vóór
   het eerste betaalde beeld.
''', '''   als referentie `MOCK-<plate_key>` (rol `location`, `is_mock = 1`) wordt bewaard. Masters in mock: `MOCK-VIS-S02`,
   `MOCK-VIS-S03`, `MOCK-VIS-L02`. Elke plaat wordt hier gemeten met `paper_problems` (vraag 3 en 5: links leeg, de kleur
   van het papier). Die zone schildert niemand: zakt de kamerplaat daar zelf, dan zakt elke poging. Ontbreekt er live een
   master of een plaat, of zakt een plaat, dan `blocked` `master_missing` met precies welke en waarom, vóór het eerste
   betaalde beeld.
''')
v('''   (`NONE-PAPER-DAY`), `figures[{figure_id, words, outfit}]` van links naar rechts en `names[]`. De nummers van de
''', '''   (`NONE-PAPER-DAY`), `figures[{figure_id, adult, words, outfit}]` van links naar rechts en `names[]`. De nummers van de
''')
v('''"scope": "ref:FAMILY-PORTRAIT", "answers": {"choice": "approve" | "change", "reference_id": 41, "note": "…",
"change_refs": ["OBJECT-TOY"]}})`, in één transactie (O1):
''', '''"scope": "ref:FAMILY-PORTRAIT", "answers": {"choice": "approve" | "change", "reference_id": 41, "note": "…",
"about": "image" | "clothes" | "looks", "change_refs": ["OBJECT-TOY"]}})`, in één transactie (O1):
''')
v('''  stap terug naar de start, de productie `queued`. De stap loopt nog één keer, ziet de goedkeuring en is klaar zonder
  aanroep.
- `change`: een reden (`note`) is verplicht. Staan er `change_refs`, dan worden die voorwerpen `rejected` en hun
  stappen verouderd; anders wordt het portret `rejected`. De volgende poging krijgt de reden als extra opdracht, in het
  Engels (`image_note`, §18.7). Er begint een nieuw venster van 3 pogingen.
''', '''  stap terug naar de start, de productie `queued`. De stap loopt nog één keer, ziet de goedkeuring en is klaar zonder
  aanroep. Dat geldt alleen zolang de opdracht dezelfde is: elke versie bewaart in `generation_settings["plan_sha256"]`
  de sha256 van haar plan-item en van de voorwerpen die zij toont. Is een van die twee veranderd (andere kleren, een
  andere knuffel), dan telt de oude goedkeuring niet en komt er een nieuw portret.
- `change`: een reden (`note`) is verplicht. Staan er `change_refs`, dan worden die voorwerpen `rejected` en hun
  stappen verouderd; anders wordt het portret `rejected`. `about` zegt waar het over gaat:
  - `image` (als er niets staat): hoe het beeld getekend is. De volgende poging krijgt de reden als extra opdracht, in
    het Engels (`image_note`, §18.7).
  - `clothes`: andere kleren. Dan veroudert ook `storyboard`: dat neemt het besluit als invoer, bedenkt de kleren
    opnieuw, en daarna volgen het plan en het portret. Zo dragen het portret en elke plaat hetzelfde.
  - `looks`: ander haar, een andere huid of een andere bril dan in de vragenlijst staat. Dat wordt geweigerd met de
    melding dat er een verbeterde vragenlijst nodig is; die antwoorden zijn de vaste woorden voor elke plaat.
  Er begint een nieuw venster van 3 pogingen.
''')
v('''  `engine:` begint, `change` zonder reden, `change_refs` bij `approve`.
''', '''  `engine:` begint, `change` zonder reden, `change_refs` bij `approve`, `about` bij `approve` of samen met `change_refs`.
''')

# ---------------------------------------------------------------------------------------------- §18.9
v('''   `build_mask`). Kloppen de sha256 van de plaat en van het masker niet met het manifest, dan is het manifest oud:
   `stale` voor `prompt_compile X`, geen aanroep. Daarna `base_image(plaat, maat)`.
''', '''   `build_mask`). Is de kamerplaat een andere dan in het manifest of is zij ingetrokken, dan is het plan oud: `stale` voor
   `references ''`, geen aanroep. Klopt alleen het masker niet, dan `stale` voor `prompt_compile X`, ook zonder aanroep.
   Daarna `base_image(plaat, maat)`.
''')
v('''   (`corrections_from`, ernstigste eerst) en komt er een **nieuwe** plaat op dezelfde basis, via `prompt_compile X`
   zoals in §6.2. Nooit verder schilderen op een afgekeurde plaat en die ook nooit als voorbeeld meesturen.
''', '''   (`corrections_from`, ernstigste eerst) en komt er een **nieuwe** plaat op dezelfde basis, via `prompt_compile X`
   zoals in §6.2. Nooit verder schilderen op een afgekeurde plaat en die ook nooit als voorbeeld meesturen. Geeft een
   mislukte poging geen enkele correctie (een onbruikbaar beeld, of alleen vragen zonder vak), dan verandert er niets aan
   de opdracht; dan doet `scene_art` de volgende poging zelf, in dezelfde uitvoering. Het nummer van een poging
   (`sequence`) volgt §6.3 punt 1. Eindigt het zo na drie keer, dan zegt de melding “de dienst gaf geen bruikbaar beeld”.
''')
v('''7. `PREVIOUS_SPREAD` is de gekozen plaat van de vorige bladzijde. Mock gebruikt `proof_plate` en het opschrift MOCK
   blijft staan.
''', '''7. `PREVIOUS_SPREAD` is de gekozen plaat van de vorige bladzijde. Mock gebruikt `proof_plate` en het opschrift MOCK
   blijft staan.
8. **Na een onderbreking** kijkt de stap eerst naar de rapporten (`image_qa_report`) die er voor dit manifest al liggen
   sinds het laatste besluit van een mens. Slaagde er een, dan kiest hij dat beeld; vroeg de laatste om een correctie,
   dan geeft hij die uitkomst opnieuw. Pas anders volgt de volgende poging. Zo kost een onderbreking nooit een tweede
   beeld.
''')

# ---------------------------------------------------------------------------------------------- §18.10
v('''| 1 twee op één, groot genoeg voor druk | VS08 | code | critical onder 150 ppi of buiten 1,99–2,01; tot 300 ppi signaal | — |
''', '''| 1 twee op één, groot genoeg voor druk | VS08 | code | buiten 1,99–2,01 critical; onder 150 ppi critical (in een proefproductie een signaal); tot 300 ppi signaal | — |
''')
v('''| 8 gezicht, haar, bril en kleren als op het portret | VS02 | kijker | critical | P07 |
''', '''| 8 gezicht, haar en bril als op het portret, de kleren zoals de brief ze voor deze plaat noemt (`outfit`) | VS02 | kijker | critical | P07 |
''')
v('''| 10 kind klein genoeg naast de ouder | VS02 | kijker | reject | P07 |
''', '''| 10 kind klein genoeg naast een volwassene | VS02 | kijker; alleen als ze er allebei op staan | reject | P07 |
''')
v('''| 18 alles op zijn plek ten opzichte van de vorige plaat | VS03 | kijker; niet bij de eerste plaat | reject | P07 |
''', '''| 18 alles op zijn plek ten opzichte van de vorige plaat | VS03 | kijker; alleen als de vorige plaat in dezelfde kamer is | reject | P07 |
''')
v('''- **Twee keer, los van elkaar.** De twaalf vragen voor de kijker en de twee zonder nummer gaan in twee aparte
  aanroepen met een eigen `sequence`. De kijker krijgt''', '''- **Twee keer, los van elkaar.** De dertien vragen voor de kijker (4 en 7 tot en met 18) en de twee zonder nummer gaan
  samen in één aanroep. Die aanroep wordt twee keer gedaan, met een eigen `sequence` (1 en 2). De kijker krijgt''')
v('''  komt een beeld niet in een vrijgegeven boek. Een vraag die niet van toepassing is (vraag 18 bij de eerste plaat),
  wordt daarom niet gesteld en krijgt geen uitkomst; het rapport noemt haar in `skipped[{question, reason}]`. Kan een
  vraag die wél hoort niet gesteld worden (een voorbeeld ontbreekt), dan is dat een fout in de keten en stopt de stap.
''', '''  komt een beeld niet in een vrijgegeven boek. Een vraag die niet van toepassing is, wordt daarom niet gesteld en krijgt
  geen uitkomst; het rapport noemt haar in `skipped[{question, reason}]` (`skipped_questions`). Per vraag staat in de
  standaard wanneer zij hoort (`applies_when`), en code beslist dat uit de brief: `always`; `child_and_adult` (vraag 10);
  `same_room_as_previous` (vraag 18: dezelfde kamer als de vorige plaat, en niet op papier). De redenen zijn vaste
  sleutels: `first_plate`, `other_room`, `no_room`, `no_child_and_adult`. De andere vragen zijn zo gesteld dat er altijd
  een antwoord is, ook op papier en ook zonder dingen of baby: 13 vraagt ook of er geen ander verhaalspul op staat, 15 of
  er iets onveiligs te zien is, 16 of iedereen op de vloer of, op papier, op een eigen zachte schaduw staat. Vraag 18 gaat
  over wat op allebei de platen te zien is; wat er maar op één staat, telt niet. Kan een vraag die wél hoort niet gesteld
  worden (een voorbeeld ontbreekt), dan is dat een fout in de keten en stopt de stap.
- **Vraag 6** vergelijkt wat het manifest gebruikte met wat nu geldt: de vergrendelde tekst, de kamerplaat, de masters,
  het portret en de voorwerpen. Bij het portret zelf tellen de geldende voorwerpen met status `provisional`: een mens
  keurt ze pas samen met het portret goed. De vorige plaat (`PREVIOUS_SPREAD`) telt niet mee, want die mag later nog
  wisselen (§6.2).
- **Eén fout per vraag.** `core/qa.py` voegt bevindingen nu samen per code; dan zou vraag 13 in de fout van vraag 7
  verdwijnen. E-VQA maakt de sleutel van een fout daar `<code>.<vraag>` als `evidence.question` gevuld is (een oude
  bevinding zonder vraag houdt haar code). Verder verandert `core/qa.py` niet.
''')
v('''- **Per soort beeld** (`applies_to`): een plaat krijgt alles; het portret 1–7, 9, 10, 13, 15, 17, de stijl, en ‘ziet
  iedereen eruit zoals gekozen’ (code VS02, tegen `image_words` en de kleren, met de volgorde van links naar rechts);
  een voorwerp 4, 5, 13 en de stijl; de kaft 4, 7–10, 13–15, de stijl en `cover_checks@0.2`.
''', '''- **Per soort beeld** (`applies_to`): een plaat krijgt alles; het portret 1–7, 9, 10, 13–17, de stijl, en ‘ziet
  iedereen eruit zoals gekozen’ (code VS02, tegen `words` en `outfit`, met de volgorde van links naar rechts);
  een voorwerp 4, 5, 13 en de stijl; de kaft 4, 7–10, 13–15, de stijl en `cover_checks@0.2` (met een eigen vraag voor 1
  op 1 en groot genoeg voor druk).
''')

# ---------------------------------------------------------------------------------------------- §18.11
v('''| colofon | de tekst uit `page_plan@0.2` (voorstel, tot de eigenaar er een geeft) |
''', '''| colofon | de tekst uit `taxonomy.V2_BOOK_LAYOUT` (voorstel, tot de eigenaar er een geeft) |
''')
v('''   staat, en de vaste dingen van de kamer. Antwoord: 7 zoekdingen (`{text, spread_no, what}`), 4 of 5 vragen en één
   tekenopdracht.
2. `back_page_problems` (code): elk zoekding staat op die plaat; vijf verschillende dingen van minstens drie platen;
   vragen eindigen op een vraagteken; geen verboden zin, geen belofte, geen nieuwe feiten of namen; de lengte past.
   Eén keer opnieuw met de redenen.
''', '''   staat, en de vaste dingen van de kamer. Antwoord: 7 zoekdingen (`{text, spread_no, what}`), 4 of 5 vragen en één
   tekenopdracht. `what` = `{kind, ref}`: `thing` (een `thing_id`), `figure` (een `figure_id`), `clothing` (iets wat die
   figuur draagt) of `room` (een vast ding van de kamer, de regel uit `rooms@0.1`).
2. `back_page_problems` (code): elk zoekding staat op die plaat; vragen eindigen op een vraagteken; geen verboden zin,
   geen belofte, geen nieuwe feiten of namen; de lengte past. Eén keer opnieuw met de redenen.
''')
v('''   kamer. De eerste vijf die kloppen, komen in het boek. Zijn het er
   minder, dan één keer nieuwe zoekdingen; daarna `blocked` `book_check_failed`.
''', '''   kamer. De eerste vijf die kloppen en samen aan de regel voldoen (vijf verschillende `what`, van minstens drie
   platen), komen in het boek. Zijn die er niet, dan één keer nieuwe zoekdingen; daarna `blocked` `book_check_failed`.
''')

# ---------------------------------------------------------------------------------------------- §18.12
v('''  geen status van een voorbeeld: het verzoek staat in `reference_changes`, en `ref:<KEY>` maakt een nieuwe versie die weer
  op een mens wacht.
''', '''  geen status van een voorbeeld: het verzoek staat in `reference_changes`, en `ref:<KEY>` maakt een nieuwe versie die weer
  op een mens wacht. Gaat de opmerking over de kleren van iemand in het hele boek (`about = "clothes"`), dan begint het bij
  `storyboard`. Gaat zij over haar, huid of bril zoals die in de vragenlijst staan (`about = "looks"`), dan eindigt de stap
  `waiting_input` met `clarification_needed`: dat kan alleen met een verbeterde vragenlijst.
''')

# ---------------------------------------------------------------------------------------------- §18.13
v('''| `intake_normalized` | erbij: `route{}` |
| `personalization_analysis` | `route`, `figures[]`, `toy`, `minimum` in plaats van `usage_route` en `family`; `child` met `length{}` |
| `story_brief` | erbij: `card_frame`, `brands[]`; `open_decisions[]` met de vorm van §18.4 |
''', '''| `intake_normalized` | erbij: `route{}`, `exclusions[]`, en `adult` bij elke persoonskaart |
| `personalization_analysis` | `route`, `figures[]`, `toy`, `minimum`, `exclusions[]` in plaats van `usage_route` en `family`; `child` met `length{}` |
| `story_brief` | erbij: `card_frame`, `brands[]`, `exclusions[]` (overgenomen); `open_decisions[]` met de vorm van §18.4 |
''')
v('''| `manuscript_lock` | per spread erbij: `emphasis[]`, `plate{}`; op het hoogste niveau `things[]` |
''', '''| `manuscript_lock` | per spread erbij: `emphasis[]`, `plate{}`; op het hoogste niveau `things[]` en `waived[{finding_id, label, actor, reason}]` |
''')
v('''| `prompt_manifest` | erbij: `plate{}`, `style{}`; `slots` zonder''', '''| `prompt_manifest` | erbij: `plate{}`, `style{}`; `corrections[{slot, text, question, times}]`; `slots` zonder''')
v('''erbij: `reference_changes[{ref_key, comment, corrections[{slot, text}]}]` |
''', '''erbij: `reference_changes[{ref_key, about, comment, corrections[{slot, text}]}]` |
| `human_decision` | erbij: `status_reason` (§2.3); bij `retry` mag `data.note` of `data.brief_change`, bij het portret `answers.about` (§18.8) |
''')

# ---------------------------------------------------------------------------------------------- §18.14
v('''| `story_concept` | ook `rooms`, `editorial` (verboden zinnen, merkwoorden), `roles.editor`. De beschikbare''',
  '''| `story_concept` | ook `rooms`, `editorial` (verboden zinnen, merkwoorden), `roles.editor`; besluiten `retry` over deze stap. De beschikbare''')
v('''dus de engineversie (soort `engine`) in plaats daarvan; ook `rooms` |
| `storyboard` | ook `personalization_analysis.figures` (deel), `rooms`, `style_profile`; besluiten `retry` met `brief_change`; geen `prompt_template` |
''', '''dus de engineversie (soort `engine`) in plaats daarvan; ook `rooms` |
| `manuscript_lock` | ook de labels `false_positive`/`accepted` bij uitkomsten van `manuscript` en het besluit bij twijfel over het thema |
| `storyboard` | ook uit `personalization_analysis` (deel): `figures`, `route`, `toy`, `exclusions` en het antwoord op vraag 4; `rooms`, `style_profile`, `editorial` (merkwoorden) en `prompt_template` (de poort voor vrije tekst); besluiten `retry` over deze stap, `retry` met `brief_change`, en `change` over kleren; `reference_changes` over kleren |
''')
v('''| `prompt_compile X` | ook `rooms`, `style_profile`, de plaat en het portret; geen titel en geen spreadtekst als inhoud, alleen `spread_sha256` voor het manifest |
''', '''| `prompt_compile X` | ook `rooms`, `style_profile`, de plaat en het portret; geen titel en geen spreadtekst als inhoud, alleen `spread_sha256` voor het manifest. De stap leest titel, teksten, namen en merkwoorden wel voor de poort (`never_in_prompt`): die kan een opdracht weigeren, maar verandert haar nooit |
''')
v('''| `comparative_qa` | ook het portret |
''', '''| `comparative_qa` | ook het portret; besluiten `retry` over deze stap |
''')
v('''| `layout` | ook `roles.writer`, `roles.vision`, `back_pages`, `page_plan@0.2`, het goedgekeurde portret, de scènebriefs, vraag 18 |
''', '''| `layout` | ook `roles.writer`, `roles.vision`, `back_pages`, `rooms`, `page_plan@0.2`, het goedgekeurde portret, de scènebriefs, vraag 18; besluiten `retry` over deze stap |
''')

# ---------------------------------------------------------------------------------------------- §18.15
v('''- `mock_judge` antwoordt beide lezingen gelijk. Nieuwe''', '''- **Scherpte.** Een proefproductie werkt meestal met kleine beelden; vraag 1 geeft onder 150 ppi dan een signaal. De
  controle voor het drukken houdt te kleine beelden bij `released` wel tegen: een proefproductie tot en met `released`
  gebruikt daarom 4K.
- `mock_judge` antwoordt beide lezingen gelijk. Nieuwe''')

# ---------------------------------------------------------------------------------------------- §18.17
v('''9. De volgorde van de voorbeelden, de woorden voor een relatie en hoe de baby eruitziet, zijn een voorstel van de
   lead.
''', '''9. De volgorde van de voorbeelden, de woorden voor een relatie en hoe de baby eruitziet, zijn een voorstel van de
   lead.
10. ‘Wij vertellen het eerst zelf’ samen met ‘rond de geboorte’ blijft een boek over de geboorte. De standaard zegt bij
    de eerste keuze ‘route Wachten’ en bij de tweede ‘ouders kiezen dit’; de uitdrukkelijke keuze voor het boek gaat hier
    voor. Met alleen ‘wij vertellen het eerst zelf’ en ‘het wachten’ is het altijd de route Wachten.
11. De twee stijlvoorbeelden van de standaard (een hele kamer en dichterbij) zijn twee aparte masters, `VIS-S02` en
    `VIS-S03`. De eigenaar geeft ze allebei vrij.
12. Vraag 18 (alles op dezelfde plek als op de vorige plaat) wordt alleen gesteld als de vorige plaat in dezelfde kamer
    is. In een andere kamer valt er niets te vergelijken; de kamer zelf bewaakt vraag 2.
13. Hoe iemand eruitziet (haar, huid, vacht), is verplicht voor iedereen die in beeld komt, niet alleen voor het kind.
    Anders verzint het systeem hoe oma eruitziet. Een bril of gezichtshaar mag leeg blijven.
14. In een proefproductie houdt een te klein beeld de controle niet tegen; bij echte beelden wel.
15. ‘Iemand anders’ op vraag 7 telt als volwassene: een pleegouder of oppas hoort niet te worden geweigerd.
''')

# ---------------------------------------------------------------------------------------------- §18.18
v('''| 2 | de stijl van de Noah-platen, zonder takje, glans of zware arcering | E-VQA, PROEF | de vraag ‘stijl’ (VS01, §18.10); of de kijker het ziet: budget, mens |
''', '''| 2 | de stijl van de Noah-platen, zonder takje, glans of zware arcering | E-VQA, PROEF | de vraag ‘stijl’ (VS01, §18.10); of de kijker het ziet: budget, mens |
| 2 | Noah pagina 1 is het voorbeeld voor een hele kamer, pagina 3 voor dichterbij | V2-KERN, E-VIS1 | `test_promptcompiler.py::test_style_example_by_distance` |
''')
v('''| 4 | dezelfde kleren in het hele boek, alleen een pyjama erbij | E-VIS1 | `test_storyboard.py::test_outfits_once_for_whole_book` |
''', '''| 4 | dezelfde kleren in het hele boek, alleen een pyjama erbij | E-VIS1 | `test_storyboard.py::test_outfits_once_for_whole_book`, `::test_code_sets_words_and_outfit` |
''')
v('''| 4 | veilig slapen; geen klein speelgoed bij de baby | E-VIS1, E-VQA | `test_storyboard.py::test_safe_sleep`; vraag 15 |
''', '''| 4 | veilig slapen; geen klein speelgoed bij de baby | E-STORY1, E-VIS1, E-VQA | `test_editorial.py::test_plate_problem`, `test_storyboard.py::test_safe_sleep`; vraag 15 |
''')
v('''| 5 | het minimum voor een verhaal, met één vriendelijke vraag | E-IN | `test_intake_rules.py::test_minimum_for_story_one_question` |
''', '''| 5 | het minimum voor een verhaal, met één vriendelijke vraag | E-IN | `test_intake_rules.py::test_minimum_for_story_one_question` |
| 5, 7 | ontbreekt een verplicht antwoord of botsen antwoorden, dan komt er een vraag en geen boek | E-IN | `test_intake_rules.py::test_every_required_field_gives_a_question`, `::test_conflicting_answers_ask` |
| 5 | wat er van de ouder niet in mag, staat er niet in | E-IN, E-STORY1, E-STORY2 | `test_intake_rules.py::test_exclusions_only_literal_words`, `test_editorial.py::test_excluded_word_blocks`; de strekking: de feitenlezer (H4) |
''')
v('''| 6 | woorden en zinnen per leeftijd als richtwaarde | E-STORY1 | `test_editorial.py::test_length_signal_never_blocks` |
''', '''| 6 | woorden en zinnen per leeftijd als richtwaarde | E-STORY1 | `test_editorial.py::test_length_signal_never_blocks` |
| 6 | laten zien in plaats van uitleggen: hooguit één zin uitleg per bladzijde | E-STORY1, E-STORY2 | `test_editorial.py::test_two_explaining_sentences_block`; of de lezer ze vindt: budget |
''')
v('''| 7 | alle platen naast elkaar | E-ART | `test_illustration.py::test_comparative_groups_of_four_overlap_one` |
''', '''| 7 | alle platen naast elkaar | E-ART | `test_illustration.py::test_comparative_groups_of_four_overlap_one` |
| 7 | vraagt een mens iets opnieuw, dan komt er echt iets nieuws en niet het oude antwoord | lead, E-REF, E-ART, E-STORY2 | `test_context.py::test_sequence_base_counts_only_content_retries`, `test_reference_engine.py::test_same_note_twice_gives_new_portrait`, `test_illustration.py::test_same_correction_twice_gives_new_attempt`, `test_story.py::test_retry_asks_again` |
''')


def main(schrijf: bool) -> int:
    teksten = {}
    fout = 0
    for nr, (bestand, oud, nieuw) in enumerate(V, 1):
        tekst = teksten.setdefault(bestand, bestand.read_text(encoding="utf-8"))
        aantal = tekst.count(oud)
        if aantal != 1:
            fout += 1
            print(f"FOUT {nr}: {aantal} keer gevonden in {bestand.name}: {oud[:110]!r}")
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
