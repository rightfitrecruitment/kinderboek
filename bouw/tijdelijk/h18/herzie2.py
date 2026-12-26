"""Vult hoofdstuk 18 aan (Story Bible, documenten) en breekt de regels netjes af op 118 tekens."""
import re
import textwrap
from pathlib import Path

MAP = Path("/tmp/claude-0/s/145802736819/scratchpad/h18")
tekst = (MAP / "h18.md").read_text(encoding="utf-8")


def vervang(oud: str, nieuw: str) -> None:
    global tekst
    aantal = tekst.count(oud)
    assert aantal == 1, (aantal, oud[:90])
    tekst = tekst.replace(oud, nieuw)


# --- de Story Bible uit 1.2, achter het raam van de kaart ---------------------------------------------------
vervang(
    "**De kaart**, één vorm voor de schrijver, de controles, de lezer en het Lab:",
    """**De Story Bible uit 1.2** (`personalization_fields`; vervangt de tabel van §5.8):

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

Wat geen veld heeft (kleding, bijzonder moment, humor, zinnetje, wat helpt, wat het kind lastig vindt), gaat als feit met herkomst naar de
brief. Elke figuur van `figures[]` wordt een `character` (de baby alleen als hij geboren is). `field_destinations` in `story_brief@0.2` noemt elke sleutel van
`intake_contract@1.2`.

**De kaart**, één vorm voor de schrijver, de controles, de lezer en het Lab:""",
)

# --- documenten waarvan de vorm verandert -------------------------------------------------------------------
vervang(
    "### 18.13 Invoer per stap, waar die van §6.2 afwijkt",
    """### 18.13 Documenten waarvan de vorm verandert (ten opzichte van §2.3, §5.3 en §5.4)

| Document | Verandering |
|---|---|
| `personalization_analysis` | `route`, `figures[]`, `toy`, `minimum` in plaats van `usage_route` en `family` |
| `story_brief` | erbij: `card_frame` |
| `story_concept` | nieuwe vorm (§18.4) |
| `manuscript` | per spread erbij: `emphasis[]`, `plate{}`; op het hoogste niveau `things[]` |
| `manuscript_lock` | per spread erbij: `emphasis[]`, `plate{}`; op het hoogste niveau `things[]` |
| `editorial_review` | erbij: `facts_reading{}`, `fresh_reading{}`; `previous_findings` en `change_kinds` komen uit `followup_reading` |
| `storyboard` | erbij: `outfits[]`, `things[]`, `plates[]` |
| `scene_brief`, `cover_brief` | §18.6; `differs_from` en `views` vervallen |
| `reference_plan` | `references[{ref_key, role, kind ('object' of 'portrait'), thing_id, entity_id, words, count, aspect_ratio, image_size, reason}]`; erbij: `plates[]`, `portrait{}`; `views` vervalt |
| `prompt_manifest` | erbij: `plate{}`, `style{}`; `slots` zonder P01, P02, P09, P10 en P11; `crop` is leeg bij 2:1 |
| `image_qa_report` | `corrections[{slot, text, question}]` in plaats van `correction`; ook voor het portret en de voorwerpen |
| `comparative_qa_report` | `send_back[].corrections[]` in plaats van `send_back[].correction` |
| `page_plan` | altijd 24 pagina's; erbij: `back_pages{search[], rejected[], talk{}, attempts}` |
| `review_package` | erbij: `human_checks[]`, `portrait{image_id, approved_by, approved_at}`, `route` |
| `revision_plan` | `layout_changes[{part, comment}]`; `font_size` vervalt (de maten liggen vast); erbij: `reference_changes[{ref_key, comment}]` |

De regel van §5.4 blijft: een correctie hoort bij de brief waarop zij is gemaakt (`brief_sha256`); verandert de brief, dan vervalt zij.

### 18.14 Invoer per stap, waar die van §6.2 afwijkt""",
)
vervang("### 18.14 Mock", "### 18.15 Mock")
vervang("### 18.15 Ronde 7", "### 18.16 Ronde 7")
vervang("### 18.16 Keuzes van de lead die de eigenaar kan omdraaien", "### 18.17 Keuzes van de lead die de eigenaar kan omdraaien")
vervang(
    "7. De vergelijking met eerdere boeken kijkt alleen naar goedgekeurde boeken en alleen naar woorden.",
    "7. De vergelijking met eerdere boeken kijkt alleen naar goedgekeurde boeken en alleen naar woorden.\n"
    "8. Vraag 4 (geen letters) beantwoordt de kijker, twee keer. De standaard zet hem bij de code, maar de software heeft geen tekstherkenning.\n"
    "9. De volgorde van de voorbeelden, de woorden voor een relatie en hoe de baby eruitziet, zijn een voorstel van de lead.",
)


# --- laatste verbeteringen na nalezen -------------------------------------------------------------------------
vervang(
    "- `baby_in_book`: `none` (route `news`: geen baby in beeld), `belly` (op komst en ‘zwanger’ aangevinkt), `none` ook als niemand is\n  aangevinkt, `baby` (geboren).",
    "- `baby_in_book`: `belly` (op komst en ‘zwanger’ aangevinkt), `none` (op komst en niemand aangevinkt) of `baby` (geboren). Bij `news` mag de buik te zien\n"
    "  zijn als stille aanwijzing, maar geen tekst en geen figuur benoemt hem voordat het kind het raadsel oplost (H3; voorstel).",
)
vervang("ook met een ander\n  verbuiging of met hoofdletters", "ook in een\n  andere verbuiging of met hoofdletters")
vervang(
    "| `story_concept` | ook `rooms`, `editorial` (verboden zinnen), `roles.editor`, de sleutels van de beschikbare platen (soort `room_plate`). De kaarten van eerdere boeken staan er **niet** in: een nieuw boek maakt een oud verhaal niet verouderd |",
    "| `story_concept` | ook `rooms`, `editorial` (verboden zinnen, merkwoorden), `roles.editor`. De beschikbare kamerplaten en de kaarten van eerdere boeken staan er **niet** in, wel in het document: een nieuwe kamerplaat of een nieuw boek maakt een lopend verhaal niet verouderd |",
)
vervang(
    "de besluiten voor deze scope; bij het portret de geldende voorwerpen en de status van het portret |",
    "de besluiten die K raken (§18.8); bij het portret de geldende voorwerpen en hun status en de status van het portret zelf |",
)
vervang("zijn; QA-NEW03\n(ornament) vervalt, want er is geen ornament.", "zijn; QA-NEW03\n(het paginaornament) wordt niet meer gevraagd, want er is geen ornament.")


# --- één plek per taak: labels in de analyse, corrections_from en judge_image in E-VQA, paint_image in E-REF ----
vervang('''"fact_ids": ["…"], "appearance": [{"field": "hair_color", "key": "brown", "chosen_by": "parent", "reason": ""}],
              "image_words": "a woman with brown hair in a bun, light skin, no glasses"}],
 "toy": {"thing_id": "toy", "called": "Beer", "fact_ids": ["…"], "image_words": "a brown cuddly bear"},''',
        '''"fact_ids": ["…"], "relation_label": "moeder",
              "appearance": [{"field": "hair_color", "key": "brown", "label": "bruin", "chosen_by": "parent", "reason": ""}],
              "image_words": "a woman with brown hair in a bun, light skin, no glasses"}],
 "toy": {"thing_id": "toy", "called": "Beer", "label": "bruine beer", "fact_ids": ["…"], "image_words": "a brown cuddly bear"},''')
vervang("- `image_words` bouwt code uit de vaste Engelse woorden",
        "- De route staat al in `intake_normalized` (`route{}`), want daar zijn de besluiten van een mens bekend; de analyse neemt haar over. Elk onderdeel\n"
        "  heeft een Nederlands `label` voor mensen en Engelse `image_words` voor beeldopdrachten, zodat een later pakket het contract niet nodig heeft.\n"
        "- `image_words` bouwt code uit de vaste Engelse woorden")
vervang("`corrections_from` (E-ART) maakt per vraag een correctie uit de vaste Engelse zin in de standaard plus `reason`.",
        "`corrections_from` maakt per vraag een correctie uit de vaste Engelse zin in de standaard plus `reason`.")
vervang("- **Per soort beeld** (`applies_to`):",
        "- **Eén functie voor iedereen.** `judge_image` doet de hele controle van één beeld: eerst code, en als daar niets `critical` is de twee losse lezingen. E-REF\n"
        "  (portret, voorwerpen) en E-ART (platen, kaft) roepen haar aan; ze bouwt zelf de context uit de brief en de verhaaltekst en slaat niets op.\n"
        "- **Per soort beeld** (`applies_to`):")
vervang("   dienst blijft in het grootboek. `changed_outside` moet 0 zijn, anders stopt de stap (`blocked` `internal_error`: dat hoort nooit te gebeuren).\n   Een antwoord dat niet 2 op 1 is of te klein, is een mislukte poging.",
        "   dienst blijft in het grootboek. `changed_outside` moet 0 zijn, anders stopt de stap (`blocked` `internal_error`: dat hoort nooit te gebeuren).\n"
        "   Is het antwoord niet 2 op 1 of te klein, dan valt er niets terug te plakken: het ruwe bestand wordt wel bewaard, krijgt een `critical` op vraag 1 en telt\n"
        "   als poging. Punt 2 en 3 doet `paint_image` (E-REF), ook voor het portret.")
vervang("3. `reference_plan.plates[{plate_key, sha256, is_mock, scene_ids[]}]` en `portrait{figures[], names[]}`. De nummers",
        "3. `reference_plan.plates[{plate_key, sha256, is_mock, scene_ids[]}]`. Het item van het portret heeft ook `plate_key` (`NONE-PAPER-DAY`), `figures[{figure_id,\n"
        "   words, outfit}]` van links naar rechts en `names[]`. De nummers")
vervang("| portret en namen | het goedgekeurde `FAMILY-PORTRAIT` en `reference_plan.portrait.names` |",
        "| portret en namen | het goedgekeurde `FAMILY-PORTRAIT` en `names[]` van dat item in `reference_plan` |")
vervang("words, count, aspect_ratio, image_size, reason}]`; erbij: `plates[]`, `portrait{}`; `views` vervalt |",
        "words, count, aspect_ratio, image_size, reason}]`, het portret ook met `plate_key`, `figures[]` en `names[]`; erbij: `plates[]`; `views` vervalt |")
vervang("| `personalization_analysis` | `route`, `figures[]`, `toy`, `minimum` in plaats van `usage_route` en `family` |",
        "| `intake_normalized` | erbij: `route{}` |\n| `personalization_analysis` | `route`, `figures[]`, `toy`, `minimum` in plaats van `usage_route` en `family` |")
vervang("| `review_package` | erbij: `human_checks[]`, `portrait{image_id, approved_by, approved_at}`, `route` |",
        "| `review_package` | erbij: `human_checks[]`, `portrait{image_id, approved_by, approved_at}`, `objects[{ref_key, image_id}]`, `route` |")

# --- regels afbreken (tabellen, codeblokken en koppen blijven zoals ze zijn) --------------------------------
regels, uit, blok, in_code = tekst.split("\n"), [], [], False
START = re.compile(r"^(\s*)(- |\d+\. )")


def spoel() -> None:
    if not blok:
        return
    eerste = blok[0]
    m = START.match(eerste)
    if eerste.startswith("> "):
        zin = " ".join(r[2:].strip() if r.startswith("> ") else r.lstrip("> ").strip() for r in blok)
        uit.extend(textwrap.wrap(zin, 118, initial_indent="> ", subsequent_indent="> ", break_long_words=False, break_on_hyphens=False))
    else:
        eerste_in = (m.group(1) + m.group(2)) if m else re.match(r"^\s*", eerste).group(0)
        vervolg = " " * len(eerste_in)
        zin = " ".join([eerste[len(eerste_in):].strip()] + [r.strip() for r in blok[1:]])
        uit.extend(textwrap.wrap(zin, 118, initial_indent=eerste_in, subsequent_indent=vervolg, break_long_words=False, break_on_hyphens=False))
    blok.clear()


for regel in regels:
    if regel.startswith("```"):
        spoel()
        in_code = not in_code
        uit.append(regel)
        continue
    if in_code or regel.startswith("|") or regel.startswith("#") or not regel.strip():
        spoel()
        uit.append(regel)
        continue
    if START.match(regel) and blok:
        spoel()
    blok.append(regel)
spoel()
(MAP / "h18.final.md").write_text("\n".join(uit).strip("\n") + "\n", encoding="utf-8")
print(len(uit), "regels")
