"""Verwerkt de laatste besluiten in het concept van hoofdstuk 18 (h18a.md + h18b.md -> h18.md)."""
from pathlib import Path

MAP = Path("/tmp/claude-0/s/145802736819/scratchpad/h18")
tekst = (MAP / "h18a.md").read_text(encoding="utf-8").rstrip("\n") + "\n" + (MAP / "h18b.md").read_text(encoding="utf-8")


def vervang(oud: str, nieuw: str) -> None:
    global tekst
    aantal = tekst.count(oud)
    assert aantal == 1, (aantal, oud[:90])
    tekst = tekst.replace(oud, nieuw)


# --- 18.3 ---------------------------------------------------------------------------------------------------
vervang(
    "| IV-13 | een veld met het uiterlijk van het kind, van een persoon of van het huisdier is leeg | STOP-VRAAG: één vraag per figuur, met alle lege velden: kiezen, of ‘kies maar voor ons’ |",
    "| IV-13 | een veld met het uiterlijk van het kind, van een persoon of van het huisdier dat het contract verplicht noemt, is leeg | STOP-VRAAG: één vraag per figuur, met alle lege velden: kies uit de plaatjes (bij het kind mag ook ‘kies maar voor ons’) |",
)
vervang(
    "- ‘Zonder toch doorgaan’: voor een tweeling",
    "- Welke velden verplicht zijn, leest E-IN uit het contract (`required`, `ask_when`), nooit uit een eigen lijst met namen. Vult een ouder bij\n"
    "  een kaart de bril of het gezichtshaar niet in en is dat veld niet verplicht, dan kiest code ‘geen’ (`chosen_by: engine`); de ouder ziet het op\n"
    "  het gezinsportret.\n"
    "- ‘Zonder toch doorgaan’: voor een tweeling",
)

# --- 18.4 ---------------------------------------------------------------------------------------------------
vervang(
    "- `resolve_open_decision` blijft bestaan voor een open beslissing in de brief.",
    "- **Merken.** De tekst en de kaart gebruiken de soortnaam: ‘bouwblokjes’, ‘een programma op tv’. De lijst met merkwoorden en hun soortnaam staat in\n"
    "  `editorial@1.1` (`brand_words`, door mensen bijgehouden). De brief bewaart wat de ouder schreef en zet de soortnaam ernaast. Staat een merkwoord letterlijk in\n"
    "  `must_include`, dan wil de ouder het misschien echt terugzien: dat is een open beslissing voor een mens (`brief_open_decision`).\n"
    "- `resolve_open_decision` blijft bestaan voor een open beslissing in de brief.",
)
vervang(
    "`story_concept.content` = `{cards[], code_checks[{card_no, check, severity, detail}], reader{verdicts[{card_no, joke, baby_role, fits_rooms,\nreason}], choice, reason}, chosen, plates[{spread_no, plate_key, reason}], similarity[{card_no, project_id, overlap}], compared_with,\nrounds}`.",
    "`story_concept.content` = `{cards[], code_checks[{card_no, check, severity, detail}], reader{verdicts[{card_no, joke, baby_role, fits_rooms,\nreason}], choice, reason}, chosen, plates[{spread_no, plate_key, reason}], available[], similarity[{card_no, project_id, overlap}],\ncompared_with, rounds}`.",
)
vervang(
    "   altijd. Die lijst is invoer van de stap (soort `room_plate`, ref `released`). Kan er live geen boek mee (`choose_views` met acht\n   vrije wensen geeft problemen), dan `blocked` `master_missing` met de namen van de ontbrekende platen, vóór de eerste betaalde vraag.",
    "   altijd. De lijst staat in het document (`available`), niet in de invoer van de stap: een nieuwe kamerplaat maakt een lopend verhaal niet\n   verouderd, en een ingetrokken plaat merkt `references ''`. Kan er live geen boek mee (`choose_views` met acht vrije wensen geeft\n   problemen), dan `blocked` `master_missing` met de namen van de ontbrekende platen, vóór de eerste betaalde vraag.",
)

# --- 18.5 ---------------------------------------------------------------------------------------------------
vervang(
    "- **De zes onderdelen**, de drie lachplekken en de themavervangingstest zijn poorten (`editorial@1.1`).",
    "- **Merken:** een woord uit `brand_words` in de tekst is een signaal van de code en een bevinding (`major`) van de feitenlezer.\n"
    "- **De zes onderdelen**, de drie lachplekken en de themavervangingstest zijn poorten (`editorial@1.1`).\n"
    "- **Altijd een blokkade:** beschamen, liefde als beloning en een beloofde oplossing. Een mens kan die niet aanvaarden, alleen als onterecht aanmerken\n"
    "  (deel 12, antwoord 8 bij specificatie 02).",
)

# --- 18.7 ---------------------------------------------------------------------------------------------------
vervang(
    "- **Gevolg:** een andere titel of een andere formulering verandert geen enkele beeldopdracht.",
    "- De regel ‘de prompt bevat de vergrendelde tekst letterlijk’ uit §5.2 vervalt. Ervoor in de plaats: geen enkele zin van het verhaal, de titel of een\n"
    "  naam tussen aanhalingstekens staat in een beeldopdracht (`test_prompt_contains_no_story_text`). De exacte tekst controleert de opmaak (§5.2, de andere rijen).\n"
    "- **Gevolg:** een andere titel of een andere formulering verandert geen enkele beeldopdracht.",
)
vervang(
    "- `prompt_manifest` krijgt `plate{plate_key, sha256, light, zones[], base_sha256, mask_sha256}` en `style{version, sha256, sentences[]}`; `slots` noemt alleen de vakken die\n  er zijn.",
    "- `prompt_manifest` krijgt `plate{plate_key, sha256, is_mock, light, zones[], mask_sha256}` en `style{version, sha256, sentences[]}`; `slots` noemt alleen de vakken die\n  er zijn. De plaat leest de compiler uit `reference_plan.plates`; het masker rekent hij uit de vlakken, daar zijn de bytes van de plaat niet voor nodig.",
)
vervang(
    "- **Volgorde van de voorbeelden:** de basis eerst en altijd als `base_image` (niet nog eens als los voorbeeld), dan portret, stijl, opmaak,\n  dingen op deze plaat, vorige goede plaat.",
    "- **Volgorde van de voorbeelden:** de basis is altijd beeld 1 en gaat als `base_image` mee, niet nog eens als los voorbeeld (ze staat in\n  `manifest.plate`, niet in `manifest.references`). De losse voorbeelden tellen door vanaf beeld 2: portret, stijl, opmaak, dingen op deze plaat, vorige goede\n  plaat. Zonder basis (kaft, voorwerp) telt het eerste voorbeeld als beeld 1.",
)

# --- 18.8 ---------------------------------------------------------------------------------------------------
vervang(
    "3. `reference_plan.plates[{plate_key, sha256, is_mock, room_plate_id, scene_ids[]}]` en `portrait{figures[], names[]}`.",
    "3. `reference_plan.plates[{plate_key, sha256, is_mock, scene_ids[]}]` en `portrait{figures[], names[]}`. De nummers van de gebruikte platen en masters staan in\n   `sources` van het document, niet in de inhoud.",
)
vervang(
    "De invoer van `ref:K` bevat daarom ook de besluiten voor deze scope en, bij het portret, de status van het geldende portret en van\nde voorwerpen.",
    "De invoer van `ref:K` bevat daarom ook de besluiten die K raken: bij het portret alle besluiten voor deze scope, de status van het geldende portret\nen de voorwerpen; bij een voorwerp alleen de besluiten waarin het bij `change_refs` staat.",
)

# --- 18.9 ---------------------------------------------------------------------------------------------------
vervang(
    "1. `prompt_manifest` van X lezen; de plaat en het vlak nog eens opbouwen (`resolve_plate`, `base_image`, `used_zones`, `build_mask`) en vergelijken met de\n   hashes in het manifest. Verschilt er een, dan is het manifest oud: `stale` voor `prompt_compile X`, geen aanroep.",
    "1. `prompt_manifest` van X lezen; de plaat ophalen (`resolve_plate`) en het vlak nog eens opbouwen (`used_zones`, `build_mask`). Kloppen de sha256 van de plaat en\n   van het masker niet met het manifest, dan is het manifest oud: `stale` voor `prompt_compile X`, geen aanroep. Daarna `base_image(plaat, maat)`.",
)
vervang(
    "5. Controleren (§18.10): eerst code, dan twee losse lezingen. Bij een blokkerende bevinding: de fout wordt een extra opdracht en er komt\n   een **nieuwe** plaat op dezelfde basis. Nooit verder schilderen op een afgekeurde plaat en die ook nooit als voorbeeld meesturen.",
    "5. Controleren (§18.10): eerst code, dan twee losse lezingen; de lezing (`1` of `2`) gaat alleen mee in `sequence` en in `metadata[\"reading\"]`, nooit in de vraag.\n   Zakt de plaat al op een `critical` van de code (maat, vlak, versies), dan volgt er geen betaalde lezing. Bij een blokkerende bevinding wordt **elke**\n   gevonden fout een extra opdracht (`corrections_from`, ernstigste eerst) en komt er een **nieuwe** plaat op dezelfde basis, via `prompt_compile X` zoals in §6.2.\n   Nooit verder schilderen op een afgekeurde plaat en die ook nooit als voorbeeld meesturen.",
)

# --- 18.10 --------------------------------------------------------------------------------------------------
vervang(
    "anders moet doen. `correction_for` maakt de correctie uit de vaste Engelse zin van die vraag plus `reason`. Zonder `reason` bij `fail` is het\n  antwoord onbruikbaar.",
    "anders moet doen. `corrections_from` (E-ART) maakt per vraag een correctie uit de vaste Engelse zin in de standaard plus `reason`. Zonder `reason` bij `fail` is\n  het antwoord onbruikbaar.",
)

# --- 18.11 --------------------------------------------------------------------------------------------------
vervang(
    "4. Een opmerking van een mens over deze bladzijden (`layout_changes` met `part`) gaat als extra opdracht mee. De rest van het boek verandert niet.",
    "4. Een opmerking van een mens over deze bladzijden (`layout_changes` met `part`) gaat als extra opdracht mee. De rest van het boek verandert niet.\n"
    "5. Alles wat gevraagd, afgekeurd en gekozen is, staat in het document `page_plan` (`back_pages`), met de zwakste basis van zijn delen.",
)
vervang(
    "‘zoekpagina en praatpagina kloppen’, ‘het hele boek is precies deze versie’. Een vraag met",
    "‘zoekpagina en praatpagina kloppen’, ‘het hele boek is precies deze versie’, en bij een kind met de aanspreekvorm ‘die’, ‘alleen de naam’ of anders: ‘let op hoe er\nover [naam] wordt gesproken’ (deel 12, antwoord 10 bij specificatie 02). Een vraag met",
)

# --- 18.12 --------------------------------------------------------------------------------------------------
vervang(
    "- Een opmerking over de kamer zelf (“de bank hoort groen”) is van klasse `system`: de kamerplaat geldt voor alle boeken en alleen een mens geeft\n  een andere vrij.",
    "- Een opmerking over de kamer zelf (“de bank hoort groen”) is van klasse `system`: de kamerplaat geldt voor alle boeken en alleen een mens geeft\n  een andere vrij.\n"
    "- **Elke gemiste fout wordt een voorstel voor een nieuwe vraag.** Zegt een mens dat de controle iets miste (label `missed`, of een opmerking bij een plaat die door de\n"
    "  controle was gekomen), dan maakt de stap een verbeterkandidaat ‘nieuwe vraag voor `visual_checks`’ met de woorden van die mens. De lijst zelf verandert nooit\n"
    "  vanzelf: een nieuwe versie van de standaard keurt de eigenaar goed.",
)
(MAP / "h18.md").write_text(tekst.strip("\n") + "\n", encoding="utf-8")
print(len(tekst.splitlines()), "regels", max(len(r) for r in tekst.splitlines()))
