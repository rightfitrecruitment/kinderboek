## 18. Standaard V2 in ronde 5, 6 en 7

> Geschreven op 26-12-2026 door de lead, tijdens de bouw van ronde 5a. Bindend voor E-IN, E-STORY1, E-VQA, E-VIS1, EF
> en O1 (ronde 5), voor E-BRIEF, E-STORY2, E-REF, E-ART, E-BOOK en E-FB (ronde 6) en voor SV2, LAB en T14 (ronde 7).
> Bron: `docs/STANDAARD-V2.md`, deel 3 tot en met 7 en deel 12. Zegt §2.3, §4.8, §5, §6, §7.2, §8 of §9.3 iets anders,
> dan geldt dit hoofdstuk. De signaturen staan in §4.9; die zijn al bijgewerkt. Wat de standaard openlaat en hier is
> ingevuld, is een voorstel: het staat in een standaard met status `provisional` en de eigenaar kan het later
> wijzigen.

### 18.1 Wat gelijk blijft en wat verandert

**Gelijk:** de 17 stappen, hun volgorde en hun afhankelijkheden (op één na: het portret wacht op de voorwerpen,
§18.8), de documentsoorten van §2.3 (geen nieuwe soort, geen migratie), de gateway, het grootboek, de begrenzingen (3
versies van een tekst, 3 pogingen per beeld, 2 vergelijkende rondes), hervatten en hergebruik, en de regels voor geld
en sleutels.

**Anders, per stap:**

| Stap | Pakket | Wat verandert |
|---|---|---|
| (inzenden) | O1 | alleen de contractversie van de gepinde standaard (1.2) mag een nieuw boek starten |
| `intake_validate` | E-IN | regels voor 1.2: het minimum voor een verhaal, één vriendelijke vraag, de route |
| `personalization` | E-IN | `route` in plaats van `usage_route`; de figuren met vaste Engelse woorden |
| `story_brief` | E-BRIEF | het raam van de verhaalkaart: negen regels met de bronnen die mogen |
| `story_bible` | E-BRIEF | de velden van 1.2; opdracht en gever zijn nu gevraagd |
| `story_concept` | E-STORY2 | drie verhaalkaarten, controle door code, een aparte lezer kiest |
| `manuscript` | E-STORY2 + E-STORY1 | altijd 8 platen; elke bladzijde heeft haar plaat en haar harde of fluisterwoorden; vijf controles |
| `manuscript_lock` | E-STORY1 | neemt plaat en nadruk mee; daarna leest alles alleen nog de vergrendeling |
| `storyboard` | E-VIS1 | kamer en kijkhoek liggen vast; het model kiest een vlak, een houding en een blik; kleren van het hele boek |
| `references` | E-REF | voorwerpen, dan het gezinsportret, dan wachten op een mens |
| `prompt_compile` | E-VIS1 | `prompt_template@2.0`: het vaste stijlblok, de kamerplaat als basis, geen verhaaltekst in de opdracht |
| `scene_art` | E-ART | basisplaat, vlak, schilderen, terugplakken, tellen; elke poging een nieuwe plaat |
| `comparative_qa` | E-ART | alle platen en het portret naast elkaar; gelijkenis alleen binnen het vlak |
| `layout` | E-BOOK | de boekvorm `v2`; ‘Zoek mee’ en ‘Samen praten’ uit het vergrendelde verhaal |
| `book_assemble`, `await_review`, `release` | E-BOOK | 24 pagina's; de mens krijgt ook de vraag om hardop te lezen |
| `feedback` | E-FB | één route erbij: het gezinsportret |

**Nieuwe standaarden** (allemaal `provisional`; een oude versie die alleen in het halve werk van ronde 5 staat, wordt
niet toegevoegd: maak meteen het hogere nummer):

| Bestand | Pakket |
|---|---|
| `intake_rules@1.2`, `personalization_rules@0.3` | E-IN |
| `length_profiles@0.2`, `editorial@1.1`, `counting_rule@1.0`, `manuscript_form@1.0` | E-STORY1 |
| `visual_checks@1.2`, `cover_checks@0.2` | E-VQA |
| `storyboard@0.2`, `prompt_template@2.0`, `cover_prompt@0.2`, `reference_prompt@0.2` | E-VIS1 |
| `story_brief@0.2` | E-BRIEF |
| `story_concept@1.1`, `writer_instructions@1.1`, `reviewer_instructions@1.1` | E-STORY2 |
| `back_pages@0.1` (‘Zoek mee’ en ‘Samen praten’) | E-BOOK |

**Taal.** Wat naar het beeldmodel gaat, is Engels. Wat een mens leest (kaart, manuscript, bevindingen,
samenvattingen), is Nederlands. Een document heeft voor elk van de twee een eigen veld; er wordt nooit een Nederlandse
zin in een beeldopdracht gezet.

**Woorden.** *Figuur*: een mens of dier in beeld; de baby en het huisdier tellen mee. *Ding*: een verhaalspul; de
knuffel is een ding, een set (de auto's van Noah) is één ding. *Plaat*: één dubbele bladzijde. Vaste sleutels in elk
document:

| Sleutel | Vorm |
|---|---|
| `figure_id` | `child`, `person:<id van de kaart>`, `pet`, `baby` |
| `thing_id` | `toy` (de knuffel van vraag 13) of `thing:1` … `thing:4` |
| `plate_key` | uit `rooms@0.1`, bijvoorbeeld `LIVING-ROOM-WHOLE-DAY`; `NONE-PAPER-DAY` = zonder kamer |
| bron | een `fact_id` van de analyse, of `fictitious` (‘verzonnen’). Het nummer van de vraag volgt uit het contract |

### 18.2 Alleen vragenlijst 1.2 (O1, E-IN)

`submit_questionnaire` leest de versie van `intake_contract` uit de gepinde standaarden (`default_pins()`, nu 1.2) en
vergelijkt haar met `payload["contract_version"]`. Een andere versie: `ValidationError` “Deze vragenlijst is versie
1.1. Nieuwe boeken gebruiken versie 1.2.” en de gebeurtenis `intake.refused`; er ontstaat geen project. Daarna pas
`check_intake_shape(payload, contract)` met precies die versie. Oude inzendingen, producties en profielen van 1.1
blijven leesbaar; er komt geen omzetting van 1.1 naar 1.2, want dan zou het systeem antwoorden verzinnen.

### 18.3 Intake en personalisatie (E-IN)

**De regels van `intake_rules@1.2`.** ‘Leeg’ = geen inhoudelijk antwoord (`not_answered`, `unknown`), tenzij het
contract die toestand bij dat veld als antwoord noemt (`design_freely`, `nothing_noticed`).

| Regel | In 1.2 | Gevolg |
|---|---|---|
| IV-01 | `child_name` leeg | STOP-VRAAG |
| IV-02 | `child_age` leeg; of `other` | STOP-VRAAG; of STOP-MENS zonder ‘toch doorgaan’ |
| IV-03 | `child_address_form` leeg, of `other` zonder `child_address_form_other` | STOP-VRAAG |
| IV-04 | `baby_phase` leeg | STOP-VRAAG |
| IV-05 | baby op komst en `child_informed` leeg | STOP-VRAAG |
| IV-06 | `sibling_kind` leeg; of `multiple_or_other` | STOP-VRAAG; of STOP-MENS zonder ‘toch doorgaan’ |
| IV-07 | vervalt: `usage_moment` bestaat niet meer; de regel staat er met `status: "retired"` en de reden | — |
| IV-08 | geen persoonskaart; een kaart zonder `relation` of `called_by_child`; `relation = other` zonder `role`; een huisdier zonder `species`, of `other` zonder `role` | STOP-VRAAG |
| IV-09 | `parent_goal` leeg, of `other` zonder eigen woorden | geen vraag: het boek krijgt geen ouderdoel en het systeem vult er geen in (niet-verplicht, Standaard V2 deel 12) |
| IV-10 | de route (hieronder) | de route, of STOP-VRAAG, of STOP-MENS |
| IV-11 | een dubbelzinnige wens in `must_include` of `must_avoid` zonder bevestigde uitleg | STOP-VRAAG: leg de uitleg voor |
| IV-12 | ‘merkt er niks van’ naast een ander gevoel bij `child_feelings` | MARKEER `conflict`: geen van beide is een feit |
| IV-13 | een veld met het uiterlijk van het kind, van een persoon of van het huisdier dat het contract verplicht noemt, is leeg | STOP-VRAAG: één vraag per figuur, met alle lege velden: kies uit de plaatjes (bij het kind mag ook ‘kies maar voor ons’) |
| IV-14 | gevoelige of onveilige vrije tekst | STOP-MENS (`sensitive_content`) |
| IV-15 | geen geldige bevestiging van het overzicht | geen productie |
| IV-16 | ander profiel of niet de nieuwste versie | weigeren |
| IV-17 | `no_book_may_tell` samen met `around_birth`; of de baby is geboren en iemand staat op zwanger | STOP-VRAAG |
| IV-18 | nieuw: het minimum voor een verhaal (`minimum_for_story` van het contract) | STOP-VRAAG |

- IV-18: vraag 9 (`special_moment`), vraag 10 (`interests`) en minstens één van 11, 12 of 14. Weet het kind het nog
  niet, dan telt `parent_expected_reaction` als antwoord 14; alleen een knop bij gevoelens telt niet, want daar komt
  geen scène uit. Wat er ook ontbreekt, het blijft **één** vriendelijke vraag die alles noemt wat nog helpt, in gewone
  taal, met een voorbeeld.
- Antwoorden van de andere tak (een leeftijd van de baby bij een baby op komst, `birth_care_persons` buiten een boek
  over de geboorte) worden niet gebruikt en krijgen de markering `not_used`; er komt geen vraag over.
- Welke velden verplicht zijn, leest E-IN uit het contract (`required`, `ask_when`), nooit uit een eigen lijst met
  namen. Vult een ouder bij een kaart de bril of het gezichtshaar niet in en is dat veld niet verplicht, dan kiest
  code ‘geen’ (`chosen_by: engine`); de ouder ziet het op het gezinsportret.
- ‘Zonder toch doorgaan’: voor een tweeling of een andere leeftijd maakt het systeem geen automatisch boek. Een
  besluit `resolve_open_decision` verandert daar niets aan; de melding zegt dat, en noemt de twee uitwegen (annuleren
  of een verbeterde vragenlijst).

**De route** (`choose_route`), een vaste sleutel met reden en de vragen waar zij op rust:

| Voorwaarde, van boven naar beneden | Route |
|---|---|
| geboren, `baby_age_months` 0 tot en met 3 | `newborn` |
| geboren, 4 tot en met 12 | `baby_joins_in` |
| geboren, `older_than_year` | STOP-MENS. Zegt een mens in `resolve_open_decision` `choice = "continue"`, dan `baby_joins_in`, met de naam van die mens in de reden |
| op komst, `no_book_may_tell` | `news` (ook als `book_moment` leeg is) |
| op komst, `yes` of `no_parents_tell_first`, `book_moment = around_birth` | `around_birth` |
| op komst, `yes` of `no_parents_tell_first`, `book_moment = waiting` | `waiting` |
| anders (een leeg antwoord) | STOP-VRAAG |

Bij `no_parents_tell_first` staat in de route `parents_tell_first: true`: het boek gaat ervan uit dat het kind het
weet bij het voorlezen, en de brief zegt dat de ouders het eerst zelf vertellen.

**`personalization_analysis`** krijgt in plaats van `usage_route` en `family`:

```json
{"route": {"key": "waiting", "label": "Wachten", "reason": "…", "questions": [5], "parents_tell_first": false},
 "figures": [{"figure_id": "person:mama", "kind": "person", "called": "mama", "relation": "mother", "pregnant": true,
              "fact_ids": ["…"], "relation_label": "moeder",
              "appearance": [{"field": "hair_color", "key": "brown", "label": "bruin", "chosen_by": "parent", "reason": ""}],
              "image_words": "a woman with brown hair in a bun, light skin, no glasses"}],
 "toy": {"thing_id": "toy", "called": "Beer", "label": "bruine beer", "fact_ids": ["…"], "image_words": "a brown cuddly bear"},
 "minimum": {"special_moment": true, "interests": true, "one_of": ["laughs_about", "catchphrase"]}}
```

- `kind` = `child`, `person`, `pet` of `baby`. De baby staat er alleen in als hij geboren is. Wie niet op vraag 7
  staat, komt niet in beeld en krijgt geen figuur.
- De route staat al in `intake_normalized` (`route{}`), want daar zijn de besluiten van een mens bekend; de analyse
  neemt haar over. Elk onderdeel heeft een Nederlands `label` voor mensen en Engelse `image_words` voor
  beeldopdrachten, zodat een later pakket het contract niet nodig heeft.
- `image_words` bouwt code uit de vaste Engelse woorden van het contract (`image_words`), in een vaste volgorde. Vrije
  tekst van een ouder komt er nooit in. De woorden voor een relatie (`a man`, `an older woman`) en voor de baby staan
  in `personalization_rules@0.3`.
- **‘Kies maar voor ons’** kiest code, altijd op dezelfde manier: (1) hetzelfde veld van de eerste persoonskaart, als
  die keuze ook in de lijst van deze figuur staat; anders (2) `sha256(source + ":" + external_id + ":" + veld)` modulo
  de lengte van de lijst. `chosen_by` is dan `engine` en `reason` zegt waarom. Zo krijgen het portret en elke plaat
  dezelfde woorden. Het is een ontwerpkeuze en nooit een feit over het gezin.
- **De baby** ontwerpen wij: de huid van het kind, een klein beetje fijn haar, een effen crème pakje (voorstel). De
  ouder ziet de baby op het gezinsportret.
- PL-11 (neutrale route, geen verzonnen zorg) geldt als `child_feelings`, `feelings_observation`,
  `parent_expected_reaction` en `finds_difficult` geen van alle een inhoudelijk antwoord hebben. `special_moment` telt
  niet mee: dat is nu altijd gevuld en zegt niets over gevoel. PL-12 (voorleesvraag) staat uit in het verhaal; de
  vragen staan op ‘Samen praten’. PL-13 (losse verhaalfuncties) is vervangen door de zes vaste onderdelen van
  `editorial@1.1`. De andere regels houden hun betekenis.
- Het leeftijdsprofiel komt uit `length_profiles@0.2`: `age_2`, `age_3`, `age_4_5`.

### 18.4 De verhaalkaart (E-BRIEF en E-STORY2)

**E-BRIEF** maakt het raam. `story_brief` houdt zijn tien velden (de Story Bible en de afkeurcriteria gebruiken ze) en
krijgt `card_frame`:

```json
{"route": {"key": "waiting", "focus": "wat kan de baby nu al, en wat maak ik klaar?",
           "baby_in_book": "belly", "allowed": ["…"], "not_allowed": ["…"]},
 "lines": {"moment": {"required_from": ["F012"], "allowed": ["…"]}, "wants": {"allowed": ["…"]}},
 "personal_details": {"max": 3, "candidates": [{"fact_id": "F013", "label": "auto's", "question": 10}]},
 "figures": ["child", "person:mama", "person:papa"], "things_max": 4, "helps": ["F021"], "avoid": ["F030"]}
```

- `baby_in_book`: `belly` (op komst en ‘zwanger’ aangevinkt), `none` (op komst en niemand aangevinkt) of `baby`
  (geboren). Bij `news` mag de buik te zien zijn als stille aanwijzing, maar geen tekst en geen figuur benoemt hem
  voordat het kind het raadsel oplost (H3; voorstel).
- Per route staat in `story_brief@0.2` wat de baby kan en wat het boek niet mag. Voor een baby op komst: geen dag,
  geen naam die het kind nog niet kent, niet hoe de baby wordt, geen baby in beeld. `newborn`: slaapt, drinkt, huilt,
  kijkt; speelt niet mee. `baby_joins_in`: lacht en pakt iets vast (voorstel; een jeugdverpleegkundige kijkt het één
  keer na).
- **Merken.** De tekst en de kaart gebruiken de soortnaam: ‘bouwblokjes’, ‘een programma op tv’. De lijst met
  merkwoorden en hun soortnaam staat in `editorial@1.1` (`brand_words`, door mensen bijgehouden). De brief bewaart wat
  de ouder schreef en zet de soortnaam ernaast. Staat een merkwoord letterlijk in `must_include`, dan wil de ouder het
  misschien echt terugzien: dat is een open beslissing voor een mens (`brief_open_decision`).
- `resolve_open_decision` blijft bestaan voor een open beslissing in de brief.

**De Story Bible uit 1.2** (`personalization_fields`; vervangt de tabel van §5.8):

| Story Bible (`personalization`) | Vraag | Regel |
|---|---|---|
| `child_first_name`, `child_age`, `child_pronouns` | 1, 2 | als §5.8 |
| `hair`, `eyes`, `skin_tone` | 3 | het Nederlandse label van het plaatje (“roodbruin, korte krullen”); ‘kies maar voor ons’ → leeg, en de keuze van de engine staat bij het personage als “ontwerpkeuze, geen feit” |
| `distinguishing_features` | 3 | alleen een bril (“ronde bril”); geen bril → leeg |
| `favourite_toy` | 13 | “Beer – bruine beer” |
| `interests` | 10 | één per regel |
| `companions` | 7 | per kaart “aanspreeknaam – relatie – uiterlijk”, met “zwanger” als dat is aangevinkt |
| `giver`, `dedication` | 18 | de woorden van de ouder: “van …” en “Voor …” |
| `occasion` | 5, 6 | een vaste Nederlandse zin per route |
| `wishes` | 17 | als §5.8, met alleen de bevestigde uitleg |
| `child_nickname`, `child_birthday`, `hometown`, `favourite_colour`, `favourite_animal` | — | leeg: niet gevraagd |

Wat geen veld heeft (kleding, bijzonder moment, humor, zinnetje, wat helpt, wat het kind lastig vindt), gaat als feit
met herkomst naar de brief. Elke figuur van `figures[]` wordt een `character` (de baby alleen als hij geboren is).
`field_destinations` in `story_brief@0.2` noemt elke sleutel van `intake_contract@1.2`.

**De kaart**, één vorm voor de schrijver, de controles, de lezer en het Lab:

```json
{"card_no": 1, "title": "…", "subtitle": "…", "route": "waiting",
 "moment": {"text": "…", "sources": ["F012"]},
 "wants": {"text": "…", "sources": ["F012"]},
 "obstacle": {"text": "…", "baby_role": "…", "sources": ["F003"]},
 "invents": {"text": "…", "sources": ["fictitious"]},
 "adult_comes": {"who": "person:mama", "text": "…", "sources": ["F021"]},
 "joke": {"text": "…", "spreads": [1, 4, 8], "sources": ["F015"]},
 "ending": {"image": "…", "last_sentence": "…", "sources": ["fictitious"]},
 "things": [{"thing_id": "thing:1", "name": "auto's", "words": "a set of four small wooden toy cars", "count": 4, "sources": ["F013"]}],
 "personal_details": ["F013", "F015"],
 "pages": [{"spread_no": 1, "room": "living_room", "view": "whole", "distance": "far", "light": "day",
            "who": ["child", "person:mama"], "things": ["thing:1"], "action": "…", "feeling": "…", "hook": "…"}]}
```

`story_concept.content` = `{cards[], code_checks[{card_no, check, severity, detail}], reader{verdicts[{card_no, joke,
baby_role, fits_rooms, reason}], choice, reason}, chosen, plates[{spread_no, plate_key, reason}], available[],
similarity[{card_no, project_id, overlap}], compared_with, rounds}`. Elk oordeel van de lezer is `yes`, `no` of
`unknown`. Er is geen cijfer.

**De stap `story_concept`:**

1. Welke platen mogen: mock alle van `rooms@0.1`; live alleen de vrijgegeven kamerplaten
   (`backend.rooms.released_plates()`), en papier altijd. De lijst staat in het document (`available`), niet in de
   invoer van de stap: een nieuwe kamerplaat maakt een lopend verhaal niet verouderd, en een ingetrokken plaat merkt
   `references ''`. Kan er live geen boek mee (`choose_views` met acht vrije wensen geeft problemen), dan `blocked`
   `master_missing` met de namen van de ontbrekende platen, vóór de eerste betaalde vraag.
2. Eén vraag aan de rol `writer` (`story_concept`): drie kaarten die echt van elkaar verschillen.
3. `card_problems` per kaart (code): de vorm en acht bladzijden; de route van de brief; elke bron bestaat; `moment`
   rust op een antwoord van vraag 9, 10, 14 of 15; `adult_comes.who` is een volwassene van vraag 7; de grap op drie
   verschillende bladzijden; hooguit 3 persoonlijke details, 4 dingen (met de knuffel) en 4 figuren per bladzijde;
   geen baby als figuur voor de geboorte; de kamers kunnen (`choose_views` zonder problemen); geen verboden zin; twee
   platen achter elkaar met dezelfde kijkhoek hebben niet dezelfde handeling.
4. **Lijkt het te veel op een eerder boek?** Alleen code: de woorden van de kaart (zonder namen en stopwoorden) naast
   de gekozen kaart van elk ander project van dezelfde soort (mock of live) waarvan een productie is goedgekeurd.
   Boven de drempel valt de kaart af. De drempel is een HYPOTHESE in `story_concept@1.1`. In mock is het alleen een
   signaal, want de proefkaarten komen uit een vaste bank. De eerdere kaarten gaan nooit naar een model.
5. Kaarten met een probleem: één keer opnieuw vragen, met de redenen, alleen voor die kaarten. Blijft er geen goede
   over: `blocked` `editorial_not_passed`.
6. Een aparte lezer (rol `editor`, taak `story_choice`) krijgt de goede kaarten zonder te weten wat code vond, en
   kiest op drie punten: de grap, de rol van de baby, passen de platen in de vaste kamers. `no` of `unknown` op één
   punt = die kaart valt af. Kiest hij er geen, dan één keer drie nieuwe kaarten met zijn redenen; daarna `blocked`
   `editorial_not_passed`.
7. `plates` = de keuze van `choose_views` voor de gekozen kaart, met de reden bij elke afwijking van de wens. Vanaf
   hier ligt per bladzijde de `plate_key` vast.

### 18.5 Het manuscript (E-STORY1 en E-STORY2)

- `manuscript.spreads[]` = `{spread_no, text, no_text_reason, image_requirement, emphasis[{text, kind}],
  plate{plate_key, room, view, distance, light, who[], things[], action, hook}}`. De schrijver levert `text`,
  `emphasis`, `who`, `things`, `action` en `hook`. `plate_key`, `room`, `view`, `distance` en `light` zet code erin,
  uit `story_concept.plates`; de schrijver kan ze niet wijzigen. `things[]` van de gekozen kaart gaat ongewijzigd mee
  op het hoogste niveau van het manuscript.
- `manuscript_lock.spreads[]` neemt `emphasis` en `plate` over en `manuscript_lock.things` de dingen. Het storyboard
  en de opmaak lezen alleen de vergrendeling, nooit de kaart.
- **Vorm:** altijd precies 8 verhaalplaten met tekst (`manuscript_form@1.0`: platen zonder tekst staan uit); gekrulde
  aanhalingstekens en een gekrulde apostrof in nieuwe tekst (auto’s). Een rechte apostrof in een nieuwe tekst is een
  code-bevinding; code verandert hem niet zelf.
- **Lengte** (`length_profiles@0.2`), richtwaarden; erbuiten is een signaal en nooit een reden om af te keuren:

| Profiel | Woorden in totaal | Langste zin | Woorden per plaat (afgeleid) |
|---|---|---|---|
| `age_2` | 150–250 | 10 | 19–31 |
| `age_3` | 200–320 | 12 | 25–40 |
| `age_4_5` | 280–380 | 15 | 35–48 |

  Ter controle, geteld met `counting_rule@1.0` op Standaard V2 deel 9 en 10: Lucas 28, 32, 33, 27, 26, 40, 24, 21 =
  231 woorden, langste zin 8; Noah 29, 34, 23, 37, 29, 32, 29, 35 = 248 woorden, langste zin 10. Een test pint deze
  getallen.
- **Past het?** `fit_problems(spreads)` gebruikt `measure_story` (plaat 1 met `opening=True`). Past een tekst niet,
  dan is dat blokkerend, en de melding zegt hoeveel regels korter hij moet. Nadruk die niet letterlijk in de tekst
  staat, is ook blokkerend.
- **Verboden zinnen** (`editorial@1.1`): ‘krijgt een idee’, ‘voor altijd’, ‘vol liefde’, ‘het mooiste avontuur’, ook
  in een andere verbuiging of met hoofdletters. Blokkerend. **Namen:** de naam van het kind, de aanspreeknamen, de
  knuffel en het huisdier precies zoals opgegeven; een naam die er bijna op lijkt is blokkerend; een onbekend woord
  met een hoofdletter midden in een zin is een signaal voor de feitenlezer. Een vraag aan het luisterende kind in het
  verhaal is een signaal.
- **Merken:** een woord uit `brand_words` in de tekst is een signaal van de code en een bevinding (`major`) van de
  feitenlezer.
- **De zes onderdelen**, de drie lachplekken en de themavervangingstest zijn poorten (`editorial@1.1`).
- **Altijd een blokkade:** beschamen, liefde als beloning en een beloofde oplossing. Een mens kan die niet aanvaarden,
  alleen als onterecht aanmerken (deel 12, antwoord 8 bij specificatie 02).

**Vijf controles, in elke ronde allemaal.** Er zijn maar twee herschrijvingen; daarom gaan alle controles door, ook
als de code al iets vond. Alleen een tekst met een kapotte vorm gaat niet naar de lezers (dat is een mislukt antwoord,
geen versie).

| Controle | Wie | Krijgt | Taak | Geeft |
|---|---|---|---|---|
| 1 code | `code_checks`, `fit_problems` | alles | — | lengte, past het, verboden zinnen, namen, vorm |
| 2 feitenlezer | rol `editor` | de tekst **en** de antwoorden, route, brief, wat niet mag | `facts_reading` | H1–H5, de PL-toetsen, criterium 5, de uitsluitingen, de babyfase, geen belofte en geen medische claim, `image_requirement` per plaat |
| 3 verse lezer | rol `editor` | alleen titel, tekst en leeftijd | `fresh_reading` | waar gaat het over, wat wil het kind, drie lachplekken met een letterlijk stukje, haperende zinnen, de zes onderdelen, criteria 1, 2, 3, 4 en 6 |
| 4 themavervangingstest | rol `editor` | alleen de tekst en het thema | `theme_test` | vervang de baby door een nieuwe hond: `functional`, `doubt` of `decorative`, met wat er dan niet meer klopt |
| 5 hardop lezen | een mens, bij de eindcontrole | het hele boek | — | §18.11 |

- Een lezer weet nooit dat er een eerdere versie was en krijgt nooit het oordeel van een andere lezer. Vanaf de tweede
  versie volgt **na** die onafhankelijke lezingen één aparte vraag (`followup_reading`): per eerdere bevinding
  `resolved`, `partly` of `not`, en per herschreven bladzijde wat er veranderde (`change_kinds`).
- `editorial_review` houdt de vorm van §2.3 en krijgt erbij: `facts_reading{…}`, `fresh_reading{about, child_wants,
  laugh_places[{spread_no, quote}], stumbles[{spread_no, quote, why}], parts{"1" … "6": {verdict, spread_no,
  quote}}}`. Een `quote` die niet letterlijk in de tekst staat, maakt het antwoord onbruikbaar.
- **‘Weet niet’ is nee.** Een onderdeel met `no` of `unknown`, minder dan drie lachplekken op verschillende
  bladzijden, geen antwoord op ‘wat wil het kind’, en `decorative` of `doubt` worden een bevinding van minstens
  `major`. `passes` kijkt alleen naar bevindingen; er is geen totaalscore.
- **Terug naar de schrijver:** alleen de bladzijden met een blokkerende bevinding; een bevinding over het hele verhaal
  (te weinig lachplekken, thema) wijst de lezer aan op de bladzijden waar het moet gebeuren, anders gaan alle
  bladzijden terug. Na de derde versie: is er alleen nog `doubt` over het thema, dan `blocked` `needs_human_decision`
  met `cause = 'theme_doubt'`; anders `editorial_not_passed`.
- `qa_results`: onderwerpen van §5.6, met erbij `laugh_places`, `part:1` … `part:6`, `forbidden_phrase`, `names`,
  `text_fits` en `emphasis`.

### 18.6 Het storyboard (E-VIS1)

- De stap leest de vergrendeling, `personalization_analysis.figures` en `rooms@0.1`. Kamer, kijkhoek en licht komen
  uit de vergrendeling. Het model krijgt per bladzijde de tekst, de plaat, de vlakken (`paint_zones`) en plekken
  (`spots`) van die kijkhoek met hun sleutels, en de vorige brief.
- `storyboard.content` krijgt erbij: `outfits[{figure_id, words, pyjama_words, sources[]}]` (Engels), `things[]` (uit
  de vergrendeling) en `plates[{scene_id, plate_key, zones[]}]`. De kleren worden één keer bedacht en blijven daarna
  gelijk; bij het kind volgen ze vraag 4 (`clothing`). Een later storyboard vraagt ze alleen opnieuw voor een nieuwe
  figuur of na een opmerking over de kleren.
- **De scènebrief** (`scene_brief@scene:N`), waar hij afwijkt van §5.3:

```json
{"plate": {"plate_key": "LIVING-ROOM-WHOLE-DAY", "room": "living_room", "view": "whole", "distance": "far", "light": "day"},
 "time_and_location": {"entity_id": 7, "name": "Woonkamer", "time_of_day": "day"},
 "characters_and_poses": [{"figure_id": "child", "entity_id": 3, "name": "Noah", "zone": "rug", "clothing": "book",
    "action": "…", "emotion": "…", "body_language": "…", "gaze": "…", "asleep": false}],
 "out_of_frame": [{"figure_id": "person:papa", "reason": "…"}],
 "framing": {"distance": "far", "angle": "…", "composition": "…"},
 "props": [{"thing_id": "thing:1", "entity_id": 9, "name": "auto's", "words": "…", "count": 3, "zone": "rug", "role": "…", "origin_spread": 1}],
 "locked_elements": ["…"], "intended_changes": ["…"], "negatives": ["…"], "summary_nl": "…"}
```

  `text_safe_zone` = `taxonomy.V2_TEXT_ZONE`, met `quiet_zone_right` 30, `fold_zone` 46–54 en `edge_margin_mm` 10.
  `layout_type` is altijd `TEXT_PLUS_ART`, `render_mode` `ARTWORK_ONLY`, `accent_brief` `null`. `differs_from`
  vervalt. De vrije tekst (handeling, houding, blik, compositie) is Engels; `summary_nl` is Nederlands en gaat naar
  `scene_versions.illustration_brief`.
- **`brief_checks`** (code), naast wat uit §5.3 blijft gelden: elke `zone` bestaat in deze kijkhoek; elke figuur en
  elk ding van de vergrendelde plaat staat erop en niemand anders; hooguit 4 figuren; elk ding uit de lijst van het
  boek; één handeling per figuur; `clothing` is `book` of `pyjama`; geen baby voor de geboorte; geen dikke buik zonder
  vinkje; **veilig slapen:** slaapt de baby, dan op de rug, in een slaapzak, alleen, in het eigen bedje (vlak met
  `cot`), met geen enkel ding in dat vlak; geen klein ding in het vlak van de baby.
- **`book_checks`** (code, over alle acht): `view_problems` (hooguit 2 kamers, 3 zonder kamer, 3 keer dezelfde
  kijkhoek achter elkaar), en bij dezelfde kijkhoek achter elkaar een andere handeling; hooguit 4 dingen in het boek;
  de kleren gelijk. Dit vervangt de oude eis dat de camera altijd verschilt.
- **Een andere kamer na een opmerking van een mens** (`brief_change`): het model mag voor die bladzijde een wens geven
  (`view_wish`); code kiest met `choose_views`, met de zeven andere platen als vaste keuze, en weigert wat de grenzen
  breekt. De nieuwe plaat staat dan in de scènebrief en in `storyboard.plates`; de vergrendeling verandert niet.
- **Entiteiten:** per gebruikte kamer één `location` (Nederlands label, `room` in de notities) en per ding één
  `object`. Er komen geen locatiebeelden per project meer.
- **De kaft:** `cover_brief@cover` heeft de velden van spec 03 §7.3, met `figures[]`, `things[]` en `clothing` zoals
  hierboven. Titel en ondertitel staan erin voor de opmaak en voor de controle, niet voor de beeldopdracht.
- `used_zones(brief, view)` geeft de vlakken en plekken die op deze plaat gebruikt worden. Daaruit maakt `build_mask`
  het masker; de compiler en `scene_art` gebruiken allebei deze ene functie.

### 18.7 De beeldopdracht (E-VIS1)

- **`prompt_template@2.0`** is Engels en kort. Vaste volgorde: (1) het stijlblok uit `style_profile@0.1`, letterlijk,
  alleen de zinnen die voor dit soort beeld en dit licht gelden; (2) de taak: beeld 1 is de goedgekeurde schildering
  van de kamer, schilder alleen de genoemde mensen en dingen, alleen in het witte deel van het masker, met zachte
  schaduw binnen dat deel, en laat de rest zoals het is; (3) de voorbeelden en waar elk voor dient; (4) de vakken
  hieronder; (5) het aantal: precies deze figuren, niemand anders.
- De vaknummers van V1.1 blijven, zodat correcties en controles ernaar kunnen verwijzen. Wat vervalt, vervalt
  helemaal:

| Vak | In 2.0 |
|---|---|
| P01 titel, P02 bladzijdenummer, P11 verhaaltekst | **vervallen.** Titels, nummers en Nederlandse zinnen in een beeldopdracht lokken letters in beeld uit. De tekst gaat wel naar de controleur (vraag 11) |
| P03 | de geordende voorbeelden (`reference_roles@0.2`), elk met één zin waar het voor dient |
| P04 | leeftijd, wat de baby kan of dat hij er nog niet is |
| P05 | wie, waar (de Engelse woorden van het vlak), één handeling, houding, blik, dingen met hun aantal, afstand en compositie |
| P06 | wat er anders is dan op de vorige plaat; eerste plaat: `NONE (FIRST PLATE)` |
| P07 | wat gelijk blijft: gezichten, kleren en maten van het portret, de dingen van de vorige plaat op hun plek |
| P08 | de Engelse beschrijving van de kijkhoek uit `rooms@0.1` |
| P09 ornament, P10 tekstmodus | **vervallen:** altijd geen ornament en nooit letters; dat staat al in het stijlblok |
| P12 | wat niet mag, uit `negatives` en de vaste zinnen voor veilig slapen als de baby op de plaat staat |

- De regel ‘de prompt bevat de vergrendelde tekst letterlijk’ uit §5.2 vervalt. Ervoor in de plaats: geen enkele zin
  van het verhaal, de titel of een naam tussen aanhalingstekens staat in een beeldopdracht
  (`test_prompt_contains_no_story_text`). De exacte tekst controleert de opmaak (§5.2, de andere rijen).
- **Gevolg:** een andere titel of een andere formulering verandert geen enkele beeldopdracht. Het beeld blijft dan
  staan (dit beantwoordt O-22 en D26). `prompt_manifest.spread.spread_sha256` verandert wel; `scene_art` stelt daarom
  de vragen van §18.10 opnieuw met de nieuwe tekst, zonder nieuw beeld. Alleen een ‘nee’ geeft een nieuwe poging.
  `keep_image_on_slot_change` blijft bestaan en doet voor V2 niets.
- `prompt_manifest` krijgt `plate{plate_key, sha256, is_mock, light, zones[], mask_sha256}` en `style{version, sha256,
  sentences[]}`; `slots` noemt alleen de vakken die er zijn. De plaat leest de compiler uit `reference_plan.plates`;
  het masker rekent hij uit de vlakken, daar zijn de bytes van de plaat niet voor nodig. Een open plaatshouder, een
  onbekend vlak, een voorbeeld zonder bestand of een portret dat geen mens heeft goedgekeurd = `PromptCompileError`.
- **Volgorde van de voorbeelden:** de basis is altijd beeld 1 en gaat als `base_image` mee, niet nog eens als los
  voorbeeld (ze staat in `manifest.plate`, niet in `manifest.references`). De losse voorbeelden tellen door vanaf
  beeld 2: portret, stijl, opmaak, dingen op deze plaat, vorige goede plaat. Zonder basis (kaft, voorwerp) telt het
  eerste voorbeeld als beeld 1. Van de stijlvoorbeelden kiest code het juiste voor ver of dichtbij, zoals
  `style_profile@0.1` zegt.
- **De kaft** (`cover_prompt@0.2`): 1:1, zonder basisplaat, met het portret en de dingen als voorbeeld, zonder
  letters, zonder de zin over de lege linkerkant, met rust bovenin voor de titel.
- **Portret en voorwerpen** (`reference_prompt@0.2`): zie §18.8.

### 18.8 Voorbeelden en het gezinsportret (E-REF, O1)

**`references ''`** (het plan):

1. Kiest per gebruikte `plate_key` de plaat: live de vrijgegeven versie (`resolve_plate`), in mock een proefkamer die
   als referentie `MOCK-<plate_key>` (rol `location`, `is_mock = 1`) wordt bewaard. Masters in mock: `MOCK-VIS-S02`,
   `MOCK-VIS-L02`. Ontbreekt er live een master of een plaat, dan `blocked` `master_missing` met precies welke, vóór
   het eerste betaalde beeld.
2. `reference_plan.references`: eerst per ding `OBJECT-TOY` en `OBJECT-1` … `OBJECT-4` (rol `object`, 1:1, 1K), dan
   `FAMILY-PORTRAIT` (rol `character`, 2:1, de maat van de platen). Losse bladen per personage vervallen: het portret
   toont iedereen van top tot teen.
3. `reference_plan.plates[{plate_key, sha256, is_mock, scene_ids[]}]`. Het item van het portret heeft ook `plate_key`
   (`NONE-PAPER-DAY`), `figures[{figure_id, words, outfit}]` van links naar rechts en `names[]`. De nummers van de
   gebruikte platen en masters staan in `sources` van het document, niet in de inhoud.

**Volgorde.** De runner doet de voorwerpen eerst en het portret als laatste; `ref:FAMILY-PORTRAIT` hangt af van alle
andere `ref:`-stappen (`pipeline.dependencies`, O1). Zo staat de goede knuffel op het portret en ziet een mens alles
in één keer.

**Een voorwerp** (`ref:OBJECT-…`): één klein beeld op crème papier, gecontroleerd zoals §18.10 zegt, daarna
`provisional`. Deze voorbeelden komen niet in het boek. Ze zijn nodig omdat elk verhaalspul een goedgekeurd voorbeeld
moet hebben; het zijn er hooguit 4 per boek, naast de 10 beelden van Standaard V2.

**Het portret** (`ref:FAMILY-PORTRAIT`): op papier (`paper_plate`), met het vlak van `NONE-PAPER-DAY`, dezelfde weg
als een plaat (§18.9). Iedereen van top tot teen, in de kleren van `storyboard.outfits`, met de knuffel in de hand van
het kind en het huisdier erbij. De baby alleen als hij geboren is, in de armen van de eerste persoon. Volgorde van
links naar rechts, door code: eerste persoonskaart, de baby, het kind, tweede en derde persoonskaart, het huisdier.
`names[]` volgt die volgorde met de aanspreeknamen; heeft de knuffel een naam, dan staat er “Lucas met Beer”.

**Wachten op een mens.** Is het portret door de controle, dan eindigt de stap `waiting_input` en wordt de productie
`needs_input` met reden `brief_open_decision` (de sleutel blijft, want de database kent alleen deze; het label wordt
“Er is een beslissing nodig voordat we verder kunnen”). `status_detail`:

```json
{"step_key": "references", "scope": "ref:FAMILY-PORTRAIT", "waiting_for": "family_portrait", "reference_id": 41, "image_id": 118,
 "objects": [{"ref_key": "OBJECT-TOY", "reference_id": 39, "image_id": 116, "name": "Beer"}],
 "questions": [{"question_key": "family_portrait", "text": "…", "options": ["approve", "change"]}]}
```

Het antwoord is `decide(kind="resolve_open_decision", actor=<een mens>, reason=…, data={"step_key": "references",
"scope": "ref:FAMILY-PORTRAIT", "answers": {"choice": "approve" | "change", "reference_id": 41, "note": "…",
"change_refs": ["OBJECT-TOY"]}})`, in één transactie (O1):

- `approve`: het portret **en** de genoemde voorwerpen worden `approved` door die mens (`set_reference_status_in`), de
  stap terug naar de start, de productie `queued`. De stap loopt nog één keer, ziet de goedkeuring en is klaar zonder
  aanroep.
- `change`: een reden (`note`) is verplicht. Staan er `change_refs`, dan worden die voorwerpen `rejected` en hun
  stappen verouderd; anders wordt het portret `rejected`. De volgende poging krijgt de reden als extra opdracht. Er
  begint een nieuw venster van 3 pogingen.
- Geweigerd: een ander `reference_id` dan het portret dat nu ligt (iemand anders was eerder), een naam die met
  `engine:` begint, `change` zonder reden, `change_refs` bij `approve`.

De invoer van `ref:K` bevat daarom ook de besluiten die K raken: bij het portret alle besluiten voor deze scope, de
status van het geldende portret en de voorwerpen; bij een voorwerp alleen de besluiten waarin het bij `change_refs`
staat. In mock geldt hetzelfde wachtmoment: een proefproductie keurt zichzelf niet goed. De tests en de demo gebruiken
een herkenbare voorbeeldnaam.

### 18.9 Eén plaat maken (E-ART)

1. `prompt_manifest` van X lezen; de plaat ophalen (`resolve_plate`) en het vlak nog eens opbouwen (`used_zones`,
   `build_mask`). Kloppen de sha256 van de plaat en van het masker niet met het manifest, dan is het manifest oud:
   `stale` voor `prompt_compile X`, geen aanroep. Daarna `base_image(plaat, maat)`.
2. `ImageRequest(task="scene_art", prompt, references, aspect_ratio="2:1", image_size, base_image, mask)` naar de rol
   `illustrator`.
3. `paste_back(basis, antwoord, masker)`. Alleen het **teruggeplakte** PNG-bestand wordt een beeld van het project;
   het ruwe antwoord van de dienst blijft in het grootboek. `changed_outside` moet 0 zijn, anders stopt de stap
   (`blocked` `internal_error`: dat hoort nooit te gebeuren). Is het antwoord niet 2 op 1 of te klein, dan valt er
   niets terug te plakken: het ruwe bestand wordt wel bewaard, krijgt een `critical` op vraag 1 en telt als poging.
   Punt 2 en 3 doet `paint_image` (E-REF), ook voor het portret.
4. `generation_settings` krijgt erbij: `plate_key`, `base_sha256`, `mask_sha256`, `changed_outside`,
   `model_changed_outside`.
5. Controleren (§18.10): eerst code, dan twee losse lezingen; de lezing (`1` of `2`) gaat alleen mee in `sequence` en
   in `metadata["reading"]`, nooit in de vraag. Zakt de plaat al op een `critical` van de code (maat, vlak, versies),
   dan volgt er geen betaalde lezing. Bij een blokkerende bevinding wordt **elke** gevonden fout een extra opdracht
   (`corrections_from`, ernstigste eerst) en komt er een **nieuwe** plaat op dezelfde basis, via `prompt_compile X`
   zoals in §6.2. Nooit verder schilderen op een afgekeurde plaat en die ook nooit als voorbeeld meesturen.
6. Na 3 pogingen: `blocked` `visual_qa_not_passed`. Een mens kan dan opnieuw laten proberen, de bevinding aanvaarden,
   of een eenvoudiger houding vragen: `decide(kind="retry", data={"step_key", "scope", "brief_change": "…"})` maakt
   ook `storyboard` verouderd, en de tekst van `brief_change` gaat als opmerking voor die ene plaat mee (O1 legt het
   vast, E-VIS1 leest het).
7. `PREVIOUS_SPREAD` is de gekozen plaat van de vorige bladzijde. Mock gebruikt `proof_plate` en het opschrift MOCK
   blijft staan.

**`comparative_qa`** legt de acht platen, de kaft en het portret naast elkaar (VS09): ziet iemand of iets er ergens
anders uit zonder reden? Eén lezing; ‘weet niet’ is nee. Bijna-dubbel (QA-NEW04) vergelijkt twee platen met dezelfde
`plate_key` alleen binnen het vlak, anders lijkt elke plaat in dezelfde kamer dubbel; het blijft een signaal.

### 18.10 De 18 vragen (E-VQA)

`visual_checks@1.2` koppelt elke vraag aan een bestaande code. Er komt geen tweede lijst. In een vraag aan de kijker
is `check_id` = `<code>.<vraag>` (`VS04.7`); in `qa_results` is `rule_id` de code (`VS04`) en staat het nummer in
`evidence.question`.

| Vraag | Code | Wie | Ernst | Vak van de correctie |
|---|---|---|---|---|
| 1 twee op één, groot genoeg voor druk | VS08 | code | critical onder 150 ppi of buiten 1,99–2,01; tot 300 ppi signaal | — |
| 2 niets veranderd buiten het vlak | VS03 | code | critical | — |
| 3 links echt leeg | VS05 | code | reject | P12 |
| 4 geen letters | LETTERS-01 | kijker (het project heeft geen tekstherkenning; dat staat erbij) | reject | P12 |
| 5 kleur van het papier | VS05 | code | reject | P12 |
| 6 tekst, kamer en voorbeelden zijn de goedgekeurde versies | QA-NEW06 | code | critical | — |
| 7 precies de juiste mensen | VS04 | kijker | critical | P05 |
| 8 gezicht, haar, bril en kleren als op het portret | VS02 | kijker | critical | P07 |
| 9 armen, benen, vingers | VS02 | kijker, op volle grootte | critical | P12 |
| 10 kind klein genoeg naast de ouder | VS02 | kijker | reject | P07 |
| 11 het kind doet wat de tekst zegt | VS04 | kijker | reject | P05 |
| 12 iedereen kijkt naar het juiste | VS04 | kijker | reject | P05 |
| 13 juiste dingen, aantal en kleur | VS04 | kijker | reject | P05 |
| 14 buik of baby klopt met de route | VS04 | kijker | critical | P05 |
| 15 veilig (bedje, klein speelgoed) | VS04 | kijker | critical | P12 |
| 16 alles raakt de vloer, geen rand of naad | VS01 | kijker, op volle grootte | reject | P12 |
| 17 geen gezicht of hand in de vouw of bij de rand | VS06 | kijker | reject | P05 |
| 18 alles op zijn plek ten opzichte van de vorige plaat | VS03 | kijker; niet bij de eerste plaat | reject | P07 |
| zonder nummer: de stijl van de Noah-platen | VS01 | kijker | reject | P12 |
| zonder nummer: het licht past bij dag of avond | VS07 | kijker | reject | P12 |

VS09 (hele boek), VS10 (na een correctie is niets anders stukgegaan, code) en QA-NEW01, 02, 04 en 05 blijven zoals ze
zijn; QA-NEW03 (het paginaornament) wordt niet meer gevraagd, want er is geen ornament.

- **Twee keer, los van elkaar.** De twaalf vragen voor de kijker en de twee zonder nummer gaan in twee aparte
  aanroepen met een eigen `sequence`. De kijker krijgt het beeld, de basis, het portret, de voorbeelden, de vorige
  plaat, de Nederlandse tekst en de scènebrief. Hij hoort nooit dat dit een nieuwe poging is, wat er gerepareerd is of
  wat de andere lezing vond (een test zoekt daarnaar in de vraag).
- **‘Weet niet’ is nee.** Een vraag is goed als **beide** lezingen `pass` geven met zekerheid `medium` of `high`. Is
  er één `fail`, dan is het een bevinding met de ernst van de tabel. Is er één `not_executable` of één `pass` met
  zekerheid `low`, dan ook, met `evidence.unknown = true` en de tekst “De controle weet het niet zeker”. Een uitkomst
  `not_executable` in `qa_results` komt alleen voor als een vraag niet gesteld kon worden (vraag 18 bij de eerste
  plaat), met de reden.
- **Wat de kijker teruggeeft:** `observed` is één Nederlandse zin (voor de mens) en bij `fail` is `reason` één Engelse
  zin: wat de volgende poging anders moet doen. `corrections_from` maakt per vraag een correctie uit de vaste Engelse
  zin in de standaard plus `reason`. Zonder `reason` bij `fail` is het antwoord onbruikbaar.
- **Eén functie voor iedereen.** `judge_image` doet de hele controle van één beeld: eerst code, en als daar niets
  `critical` is de twee losse lezingen. E-REF (portret, voorwerpen) en E-ART (platen, kaft) roepen haar aan; ze bouwt
  zelf de context uit de brief en de verhaaltekst en slaat niets op.
- **Per soort beeld** (`applies_to`): een plaat krijgt alles; het portret 1–7, 9, 10, 13, 15, 17, de stijl, en ‘ziet
  iedereen eruit zoals gekozen’ (code VS02, tegen `image_words` en de kleren, met de volgorde van links naar rechts);
  een voorwerp 4, 5, 13 en de stijl; de kaft 4, 7–10, 13–15, de stijl en `cover_checks@0.2`.
- **Drempels** (allemaal `HYPOTHESE`, gelijk aan de keurmethode van de eigenaar): papier = middelste kleur van de
  linker 6%; tekstvak niet leeg = verschil met het papier groter dan 40; veranderd = verschil groter dan 24.
- De controleur is pas te vertrouwen als hij de bekende fouten vindt. Dat toetst T14 met de afgekeurde Noah-platen, en
  met een echt model pas na een goedgekeurd budget.

### 18.11 Het boek (E-BOOK)

**`layout`** maakt het V2-boek met `v2_layout`:

| Deel | Waar het vandaan komt |
|---|---|
| titel, ondertitel, 8 teksten, nadruk | de vergrendeling |
| opdracht | vraag 18, door code: “Voor …” en daaronder “van …”; is er één leeg, dan alleen de andere; allebei leeg = geen opdracht |
| portret en namen | het goedgekeurde `FAMILY-PORTRAIT` en `names[]` van dat item in `reference_plan` |
| 8 platen | de gekozen beelden |
| ‘Zoek mee’ en ‘Samen praten’ | uit het vergrendelde verhaal (hieronder) |
| colofon | de tekst uit `page_plan@0.2` (voorstel, tot de eigenaar er een geeft) |
| kaft | het besluit van een mens, anders het voorstel van `scene_art cover` |

**‘Zoek mee’ en ‘Samen praten’** (`back_pages@0.1`):

1. Eén vraag aan de rol `writer` (`back_pages`) met de vergrendelde tekst, per plaat wat er volgens de scènebrief op
   staat, en de vaste dingen van de kamer. Antwoord: 7 zoekdingen (`{text, spread_no, what}`), 4 of 5 vragen en één
   tekenopdracht.
2. `back_page_problems` (code): elk zoekding staat op die plaat; vijf verschillende dingen van minstens drie platen;
   vragen eindigen op een vraagteken; geen verboden zin, geen belofte, geen nieuwe feiten of namen; de lengte past.
   Eén keer opnieuw met de redenen.
3. Eén vraag aan de rol `vision` (`search_places`): waar staat dit op de plaat? Het antwoord heeft `region = {"x",
   "y"}` (deel van de plaat). Alleen `pass` met zekerheid `medium` of `high`, en alleen een plek binnen de
   geschilderde vlakken of een vaste plek van de kamer. De eerste vijf die kloppen, komen in het boek. Zijn het er
   minder, dan één keer nieuwe zoekdingen; daarna `blocked` `book_check_failed`.
4. Een opmerking van een mens over deze bladzijden (`layout_changes` met `part`) gaat als extra opdracht mee. De rest
   van het boek verandert niet.
5. Alles wat gevraagd, afgekeurd en gekozen is, staat in het document `page_plan` (`back_pages`), met de zwakste basis
   van zijn delen.

**`book_assemble`** controleert ook dat het portret en alle voorbeelden nog de goedgekeurde versies zijn, dat elke
plaat `changed_outside = 0` heeft, en de exacte tekst van alle pagina's met tekst. **`await_review`**:
`review_package` krijgt `human_checks[{key, text}]`: ‘hardop voorlezen’ (de eerste 50 boeken), ‘zoekpagina en
praatpagina kloppen’, ‘het hele boek is precies deze versie’, en bij een kind met de aanspreekvorm ‘die’, ‘alleen de
naam’ of anders: ‘let op hoe er over [naam] wordt gesproken’ (deel 12, antwoord 10 bij specificatie 02). Een vraag met
‘weet niet’ die een mens heeft aanvaard, staat er met naam en reden bij. **`release`** verandert niet.

### 18.12 Feedback (E-FB)

- Eén route erbij, `portrait` (“Gezinsportret of voorbeeld opnieuw maken”): een opmerking bij het beeld van het
  portret of van een voorwerp, of een algemene opmerking die uitdrukkelijk zegt dat iemand in het **hele** boek
  verkeerd is. Eerste stap die opnieuw loopt: `references ref:<KEY>`; daarna het wachtmoment, en daarna alle platen,
  want die gebruiken het portret. Bij twijfel kiest het systeem deze route nooit: `image_only` of `brief_change` gaat
  voor, want dit is de duurste weg. De melding noemt hoeveel beelden er opnieuw gemaakt worden.
- `brief_change` mag een andere kamer of kijkhoek vragen (§18.6). `layout_changes[]` krijgt `part`: `search`, `talk`,
  `colophon`, `dedication` of `""`.
- Een opmerking over de kamer zelf (“de bank hoort groen”) is van klasse `system`: de kamerplaat geldt voor alle
  boeken en alleen een mens geeft een andere vrij.
- **Elke gemiste fout wordt een voorstel voor een nieuwe vraag.** Zegt een mens dat de controle iets miste (label
  `missed`, of een opmerking bij een plaat die door de controle was gekomen), dan maakt de stap een verbeterkandidaat
  ‘nieuwe vraag voor `visual_checks`’ met de woorden van die mens. De lijst zelf verandert nooit vanzelf: een nieuwe
  versie van de standaard keurt de eigenaar goed.

### 18.13 Documenten waarvan de vorm verandert (ten opzichte van §2.3, §5.3 en §5.4)

| Document | Verandering |
|---|---|
| `intake_normalized` | erbij: `route{}` |
| `personalization_analysis` | `route`, `figures[]`, `toy`, `minimum` in plaats van `usage_route` en `family` |
| `story_brief` | erbij: `card_frame` |
| `story_concept` | nieuwe vorm (§18.4) |
| `manuscript` | per spread erbij: `emphasis[]`, `plate{}`; op het hoogste niveau `things[]` |
| `manuscript_lock` | per spread erbij: `emphasis[]`, `plate{}`; op het hoogste niveau `things[]` |
| `editorial_review` | erbij: `facts_reading{}`, `fresh_reading{}`; `previous_findings` en `change_kinds` komen uit `followup_reading` |
| `storyboard` | erbij: `outfits[]`, `things[]`, `plates[]` |
| `scene_brief`, `cover_brief` | §18.6; `differs_from` en `views` vervallen |
| `reference_plan` | `references[{ref_key, role, kind ('object' of 'portrait'), thing_id, entity_id, words, count, aspect_ratio, image_size, reason}]`, het portret ook met `plate_key`, `figures[]` en `names[]`; erbij: `plates[]`; `views` vervalt |
| `prompt_manifest` | erbij: `plate{}`, `style{}`; `slots` zonder P01, P02, P09, P10 en P11; `crop` is leeg bij 2:1 |
| `image_qa_report` | `corrections[{slot, text, question}]` in plaats van `correction`; ook voor het portret en de voorwerpen |
| `comparative_qa_report` | `send_back[].corrections[]` in plaats van `send_back[].correction` |
| `page_plan` | altijd 24 pagina's; erbij: `back_pages{search[], rejected[], talk{}, attempts}` |
| `review_package` | erbij: `human_checks[]`, `portrait{image_id, approved_by, approved_at}`, `objects[{ref_key, image_id}]`, `route` |
| `revision_plan` | `layout_changes[{part, comment}]`; `font_size` vervalt (de maten liggen vast); erbij: `reference_changes[{ref_key, comment}]` |

De regel van §5.4 blijft: een correctie hoort bij de brief waarop zij is gemaakt (`brief_sha256`); verandert de brief,
dan vervalt zij.

### 18.14 Invoer per stap, waar die van §6.2 afwijkt

| Stap | Invoer in V2 |
|---|---|
| `intake_validate` | `intake_contract@1.2`, `intake_rules@1.2`; verder als §6.2 |
| `personalization` | ook `intake_contract` en de identiteit van de inzending (voor ‘kies maar voor ons’) |
| `story_concept` | ook `rooms`, `editorial` (verboden zinnen, merkwoorden), `roles.editor`. De beschikbare kamerplaten en de kaarten van eerdere boeken staan er **niet** in, wel in het document: een nieuwe kamerplaat of een nieuw boek maakt een lopend verhaal niet verouderd |
| `manuscript` | geen drukspecificatie en geen opmaak meer: de maten van V2 liggen vast, dus de engineversie (soort `engine`) in plaats daarvan; ook `rooms` |
| `storyboard` | ook `personalization_analysis.figures` (deel), `rooms`, `style_profile`; besluiten `retry` met `brief_change`; geen `prompt_template` |
| `references ''` | ook `rooms`, `style_profile`; live de vrijgegeven kamerplaten van de gebruikte sleutels |
| `references ref:K` | ook `roles.vision`, `visual_checks`, `style_profile`, `rooms` (portret); de besluiten die K raken (§18.8); bij het portret de geldende voorwerpen en hun status en de status van het portret zelf |
| `prompt_compile X` | ook `rooms`, `style_profile`, de plaat en het portret; geen titel en geen spreadtekst als inhoud, alleen `spread_sha256` voor het manifest |
| `scene_art X` | ook `rooms`; de spreadtekst (deel) voor vraag 11 tot en met 13 |
| `comparative_qa` | ook het portret |
| `layout` | ook `roles.writer`, `roles.vision`, `back_pages`, `page_plan@0.2`, het goedgekeurde portret, de scènebriefs, vraag 18 |

### 18.15 Mock

- `mock_concept` geeft drie kaarten uit een vaste bank per route, gevuld met feiten van dit kind; `mock_choice` kiest
  de eerste die door code komt. `mock_write` schrijft 8 bladzijden binnen de richtwaarden en binnen het tekstvak, met
  drie lachplekken, nadruk die in de tekst staat en gekrulde tekens. `mock_review` beantwoordt `facts_reading`,
  `fresh_reading`, `theme_test` en `followup_reading`, elk in zijn eigen vorm. `mock_storyboard` kiest alleen vlakken
  uit de lijst die hij krijgt. `mock_back_pages` en `mock_places` geven dingen die in de scènebrief staan en een plek
  midden in hun vlak.
- `mock_judge` antwoordt beide lezingen gelijk. Nieuwe scriptbare fouten (`services/faults.py`): `vision_unsure`
  (zekerheid `low` op de controle in `detail`, E-VQA, ronde 5), `second_reading_differs` (alleen de tweede lezing
  faalt, E-VQA), `no_laughs`, `invented_fact`, `part_missing` (het onderdeel in `detail`), `weak_cards` (E-STORY2,
  ronde 6). `paint_outside_mask` komt uit ronde 5a.
- De taken van tekstvragen: `intake_judgement`, `story_concept`, `story_choice`, `manuscript_write`,
  `manuscript_revise`, `facts_reading`, `fresh_reading`, `theme_test`, `followup_reading`, `storyboard`, `back_pages`,
  `feedback_classify`. Van beeldvragen: `image_qa`, `reference_qa`, `comparative_qa`, `integral_qa` en nieuw
  `search_places`.
- **Bewezen met mock:** volgorde, wachten, grenzen, terugplakken, tellen, ‘weet niet is nee’, herschrijven,
  hergebruik, exacte tekst, 24 pagina's. **Niet bewezen:** of drie kaarten echt verschillen, of de lezers een zwak
  verhaal vinden, of een model binnen het vlak schildert, of de kijker de fouten ziet, en wat een boek kost.

### 18.16 Ronde 7

| Pakket | Wat Standaard V2 toevoegt |
|---|---|
| SV2 | drie adapters; het masker omzetten naar wat de dienst wil; 16:9 bijsnijden naar 2:1 als de dienst geen 2:1 kent; dezelfde proefplaat met Google en OpenAI, pas na een goedgekeurd budget; prijzen opnieuw nakijken (`pricing@0.3`) |
| LAB | het wachtmoment met portret en voorwerpen (goedkeuren of met reden terug), kamerplaten importeren en vrijgeven, de drie kaarten met het oordeel, de bevindingen per vraag met beide lezingen, de vragen voor de mens bij de eindcontrole, nieuwe productie met vragenlijst 1.2 |
| T14 | een volledige proefproductie voor alle zes gezinnen (met een gemaakt geval voor `baby_joins_in`); de afgekeurde Noah-platen en Noah A en B moeten afvallen en de goedgekeurde slagen, zover code dat zonder echt model kan zien |

### 18.17 Keuzes van de lead die de eigenaar kan omdraaien

1. Hooguit 4 kleine voorbeelden van spullen per boek, naast de 10 beelden. Zonder voorbeeld per ding kan de regel ‘elk
   met een goedgekeurd voorbeeld’ niet.
2. De verhaaltekst staat niet meer in de beeldopdracht, en een nieuwe formulering houdt het beeld.
3. ‘Nee, dit boek mag het vertellen’ samen met ‘rond de geboorte’ geeft een vraag aan de ouder.
4. Een leeg ouderdoel (vraag 16) houdt niets tegen.
5. Het wachtmoment geldt ook voor proefproducties.
6. De volgorde van de namen onder het portret bepaalt code.
7. De vergelijking met eerdere boeken kijkt alleen naar goedgekeurde boeken en alleen naar woorden.
8. Vraag 4 (geen letters) beantwoordt de kijker, twee keer. De standaard zet hem bij de code, maar de software heeft
   geen tekstherkenning.
9. De volgorde van de voorbeelden, de woorden voor een relatie en hoe de baby eruitziet, zijn een voorstel van de
   lead.
