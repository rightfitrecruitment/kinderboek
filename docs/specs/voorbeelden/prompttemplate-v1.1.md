# Prompttemplate V1.1: de vaste promptblokken, letterlijk

Dit bestand bewaart de vaste Engelse promptteksten uit Notion teken voor teken. De promptcompiler moet ze
exact zo weergeven. Uitleg, status en regels staan in `docs/specs/03-beeld-qa-en-opmaak.md` (deel 5 en deel 7).

Wat in een codeblok staat, is letterlijk overgenomen. Wat buiten de codeblokken staat (bloknamen, nummers,
hashes, toelichting) is door deze specificatie toegevoegd en staat niet in Notion.

## Bronnen

| Deel | Notion-pagina | Pagina-id | Plek op de pagina | Laatst bewerkt (UTC) |
| --- | --- | --- | --- | --- |
| A t/m E | 00 — LEES EERST \| Dear Chapter — Master Production Standard & Handover V1.1 | `43811982eef48172a7dafa7e7cc4ab12` | sectie F 'Eén promptbron voor handmatige webshopbeelden én productie-engine', kopje 'Canonical English prompt template V1.1 (for assembly, not paste as unfinished spread prompt)' | 2026-12-16T11:00:59.447Z |
| F | 08 — Visual Framework \| Working Draft V0.1 | `43511982eef48123907fdc0ed50eb7e6` | blok 'LEIDEND — Visual & Spread Layout Standard V1.0', paragraaf '5 — Promptarchitectuur en gescheiden referenties' | 2026-12-16T11:01:27.807Z |
| G | 08 — Visual Framework \| Working Draft V0.1 | `43511982eef48123907fdc0ed50eb7e6` | '4.5 — Cover Design Framework V0.1', onderdeel 'E — Integratie in bestaande productie-engine (geen extra losse app)' | 2026-12-16T11:01:27.807Z |

Gelezen op 18-12-2026, rechtstreeks uit Notion (alleen lezen). De gelezen tekst is byte voor byte gelijk aan de
kopie van 17-12-2026.

## Zo lees je dit bestand

- **Invulveld**: tekst tussen rechte haken, bijvoorbeeld `[TITLE]`. De compiler vervangt elk invulveld door
  gegevens. Een concrete prompt mag geen enkel invulveld meer bevatten.
- **Vaste tekst**: alles buiten de invulvelden. De compiler neemt die ongewijzigd over, in dezelfde volgorde.
- **Hash**: sha256 over de UTF-8-bytes van precies de tekst in het codeblok. Regels zijn gescheiden door één
  LF (U+000A). Na de laatste regel staat geen regeleinde.
- **Tekens in de template**: alles is ASCII, behalve twee tekens: het halve kastlijntje `–` (U+2013) in
  `35–38%` (blok B07) en het lange kastlijntje `—` (U+2014) in invulveld P11. De drie apostroffen zijn rechte
  apostroffen (U+0027): in `Sophie's`, `Noah's` en `members'`. Er staan geen tabs, geen dubbele spaties en geen
  spaties aan het begin of eind van een regel.

## A. Canonical English prompt template V1.1 (volledig)

Status: VASTGESTELD als de ene promptbron voor handmatige prompts en voor de productie-engine (Master, sectie F:
'Nieuwe harde functionele eis'). Niet bewezen is dat deze tekst bij een echt beeldmodel het gewenste beeld
oplevert (Master, sectie F: 'No promise of perfect automated output.').

```txt
Create one flat full-bleed 2:1 double-page spread of the Dutch picture book [TITLE], spread [INDEX].
REFERENCE ROLES: [ORDERED ASSETS WITH ROLE AND VERSION]. STYLE_MASTER defines the original Sophie's refined hand-painted gouache-like technique: expressive organic layered brushwork, matte pigment, delicate paper texture, nuanced light, natural semi-realistic anatomy, recognizable age-appropriate faces and rich but controlled materials. LAYOUT_MASTER defines Noah's calm warm ivory text zone, organic transition into the illustration and refined editorial typography. Do not copy their family, objects, settings or story into another project. Project-specific approved character, location and object references govern identity and continuity. Previous spreads are continuity evidence, not poses to copy.
STORY CONTEXT: [APPROVED STORY BRIEF, AGE, BABY STATUS, TIMELINE].
SCENE: [ONE CONCRETE NARRATIVE BEAT, LOCATION, ACTION, EMOTION, BODY LANGUAGE, GAZE, FRAMING].
INTENDED CHANGES FROM PRIOR SPREAD: [SPECIFIC CHANGES]. Create a new meaningful visual moment, not a near-duplicate. When appropriate change the visible family members' poses and interaction, not only the child. Maintain identity and spatial logic.
LOCKED: [CHARACTER, CLOTHING CONTEXT, ROOM GEOMETRY, PROPS, LIGHT/TIME, OTHER RELEVANT CANON]. No accidental changes or unsupported personal details.
LAYOUT: [TEXT_PLUS_ART OR FULL_ART]. For text-plus-art, reserve approx. 35–38% of the spread at left for a light warm ivory paper zone, with natural painterly transition to the right-side narrative scene; adapt to exact text length and gutter safety. Keep critical details clear of binding and trim.
PERSONALIZED PAGE ACCENT: [APPROVED SUBTLE MOTIF OR NONE]. Reflect the child/story, preserve calm hierarchy. Never force a universal botanical branch, duplicate the unique plot object before its introduction, or add unconfirmed family members. Do not make the ornament a second narrative scene.
TEXT MODE: [MANUAL_PREVIEW_WITH_TEXT OR ARTWORK_ONLY]. In manual preview render the exact approved Dutch text below, letter for letter, with consistent dark chocolate-brown classical serif, natural line breaks and stable margins, no omitted/added words. In artwork-only mode render no lettering; reserve the same typesetting zone. The production renderer will typeset the exact approved text separately.
EXACT APPROVED DUTCH STORY TEXT:
[EXACT MANUSCRIPT SPREAD — no paraphrase; never let image model author copy]
OUTPUT: flat landscape 2:1, highest available resolution; no physical mockup, visible spine, binding, curvature, extra page numbers, branding or extraneous text. Avoid cartoon drift, glossy CGI, malformed anatomy, wrong people, inconsistent room or recurring objects. Same illustrator, same book, new narrative beat. [SCENE-SPECIFIC NEGATIVES].
```

- sha256: `54af9d5ed2a07a46c3edb8d3fb115e1994a8a896c61bba5310b2994464d1304b`
- 12 regels, 2821 tekens, 2825 bytes (UTF-8)
- 12 invulvelden, 13 vaste stukken

## B. De template per blok

De template bestaat uit 12 regels. Elke regel is een blok; alleen blok B10 beslaat twee regels (het label en
het invulveld voor de verhaaltekst). De namen B02 t/m B11 zijn de labels in hoofdletters waarmee de regels in
de template zelf beginnen. Regel 1 heeft in Notion geen label; de naam OPENING is door deze specificatie
gegeven. De volgorde van de blokken ligt vast.

| Blok | Regel | Naam | Invulvelden |
| --- | --- | --- | --- |
| B01 | 1 | OPENING | P01, P02 |
| B02 | 2 | REFERENCE ROLES | P03 |
| B03 | 3 | STORY CONTEXT | P04 |
| B04 | 4 | SCENE | P05 |
| B05 | 5 | INTENDED CHANGES FROM PRIOR SPREAD | P06 |
| B06 | 6 | LOCKED | P07 |
| B07 | 7 | LAYOUT | P08 |
| B08 | 8 | PERSONALIZED PAGE ACCENT | P09 |
| B09 | 9 | TEXT MODE | P10 |
| B10 | 10–11 | EXACT APPROVED DUTCH STORY TEXT | P11 |
| B11 | 12 | OUTPUT | P12 |

### B01 — OPENING (regel 1)

```txt
Create one flat full-bleed 2:1 double-page spread of the Dutch picture book [TITLE], spread [INDEX].
```

- sha256: `f511731d7d9509283055dc64bcd3c99574468d5abcb5152feb92c555ed0ebd2c`
- tekens: 100
- invulvelden: P01 `[TITLE]`; P02 `[INDEX]`

### B02 — REFERENCE ROLES (regel 2)

```txt
REFERENCE ROLES: [ORDERED ASSETS WITH ROLE AND VERSION]. STYLE_MASTER defines the original Sophie's refined hand-painted gouache-like technique: expressive organic layered brushwork, matte pigment, delicate paper texture, nuanced light, natural semi-realistic anatomy, recognizable age-appropriate faces and rich but controlled materials. LAYOUT_MASTER defines Noah's calm warm ivory text zone, organic transition into the illustration and refined editorial typography. Do not copy their family, objects, settings or story into another project. Project-specific approved character, location and object references govern identity and continuity. Previous spreads are continuity evidence, not poses to copy.
```

- sha256: `886492081ee69d5f016eca2a763e78dfc2c7a606f2dfd12aa004b65b7b14534c`
- tekens: 705
- invulvelden: P03 `[ORDERED ASSETS WITH ROLE AND VERSION]`

### B03 — STORY CONTEXT (regel 3)

```txt
STORY CONTEXT: [APPROVED STORY BRIEF, AGE, BABY STATUS, TIMELINE].
```

- sha256: `02683a2518fcc626178ee4e67a0954f138b69f045e808899a462c8bfc68eb84a`
- tekens: 66
- invulvelden: P04 `[APPROVED STORY BRIEF, AGE, BABY STATUS, TIMELINE]`

### B04 — SCENE (regel 4)

```txt
SCENE: [ONE CONCRETE NARRATIVE BEAT, LOCATION, ACTION, EMOTION, BODY LANGUAGE, GAZE, FRAMING].
```

- sha256: `bf1d212f4a4144ba76f2a49c26fba999599e1103f72ee9ccf6424a4023fd23e1`
- tekens: 94
- invulvelden: P05 `[ONE CONCRETE NARRATIVE BEAT, LOCATION, ACTION, EMOTION, BODY LANGUAGE, GAZE, FRAMING]`

### B05 — INTENDED CHANGES FROM PRIOR SPREAD (regel 5)

```txt
INTENDED CHANGES FROM PRIOR SPREAD: [SPECIFIC CHANGES]. Create a new meaningful visual moment, not a near-duplicate. When appropriate change the visible family members' poses and interaction, not only the child. Maintain identity and spatial logic.
```

- sha256: `15557a9a6e47a342112b6adcd2aa50ab0314598893ee914009e6c60af461ba00`
- tekens: 248
- invulvelden: P06 `[SPECIFIC CHANGES]`

### B06 — LOCKED (regel 6)

```txt
LOCKED: [CHARACTER, CLOTHING CONTEXT, ROOM GEOMETRY, PROPS, LIGHT/TIME, OTHER RELEVANT CANON]. No accidental changes or unsupported personal details.
```

- sha256: `c85dfbcbd87deb32bcb8e96ba45a4853f157371fcb7d0c90d70fba46ae253fee`
- tekens: 149
- invulvelden: P07 `[CHARACTER, CLOTHING CONTEXT, ROOM GEOMETRY, PROPS, LIGHT/TIME, OTHER RELEVANT CANON]`

### B07 — LAYOUT (regel 7)

```txt
LAYOUT: [TEXT_PLUS_ART OR FULL_ART]. For text-plus-art, reserve approx. 35–38% of the spread at left for a light warm ivory paper zone, with natural painterly transition to the right-side narrative scene; adapt to exact text length and gutter safety. Keep critical details clear of binding and trim.
```

- sha256: `201a81165d8fc556ff450131b047da29500d83af81304e37bb2c3f8757126021`
- tekens: 299
- invulvelden: P08 `[TEXT_PLUS_ART OR FULL_ART]`

### B08 — PERSONALIZED PAGE ACCENT (regel 8)

```txt
PERSONALIZED PAGE ACCENT: [APPROVED SUBTLE MOTIF OR NONE]. Reflect the child/story, preserve calm hierarchy. Never force a universal botanical branch, duplicate the unique plot object before its introduction, or add unconfirmed family members. Do not make the ornament a second narrative scene.
```

- sha256: `37116b10b5a864c656f1470e0c8bd5bc6ee44429c939389e952bf1f4cd13ceba`
- tekens: 294
- invulvelden: P09 `[APPROVED SUBTLE MOTIF OR NONE]`

### B09 — TEXT MODE (regel 9)

```txt
TEXT MODE: [MANUAL_PREVIEW_WITH_TEXT OR ARTWORK_ONLY]. In manual preview render the exact approved Dutch text below, letter for letter, with consistent dark chocolate-brown classical serif, natural line breaks and stable margins, no omitted/added words. In artwork-only mode render no lettering; reserve the same typesetting zone. The production renderer will typeset the exact approved text separately.
```

- sha256: `753a66c5cca936d8bf1a5099f6534d073c4217f8ef9211803f9811c3b21c3620`
- tekens: 403
- invulvelden: P10 `[MANUAL_PREVIEW_WITH_TEXT OR ARTWORK_ONLY]`

### B10 — EXACT APPROVED DUTCH STORY TEXT (regels 10 en 11)

```txt
EXACT APPROVED DUTCH STORY TEXT:
[EXACT MANUSCRIPT SPREAD — no paraphrase; never let image model author copy]
```

- sha256: `e5b325383e9544c03d35411f8922cc53c3a08f942d0f5a85c9fa5b139f0b7565`
- tekens: 109
- invulvelden: P11 `[EXACT MANUSCRIPT SPREAD — no paraphrase; never let image model author copy]`

### B11 — OUTPUT (regel 12)

```txt
OUTPUT: flat landscape 2:1, highest available resolution; no physical mockup, visible spine, binding, curvature, extra page numbers, branding or extraneous text. Avoid cartoon drift, glossy CGI, malformed anatomy, wrong people, inconsistent room or recurring objects. Same illustrator, same book, new narrative beat. [SCENE-SPECIFIC NEGATIVES].
```

- sha256: `8ec858963f6e4230e2c2a0ea90dc66b40f029732baa3ae65ec6d845a39d93d74`
- tekens: 344
- invulvelden: P12 `[SCENE-SPECIFIC NEGATIVES]`

## C. De invulvelden (12), in volgorde

| Nr | Invulveld, letterlijk | Blok |
| --- | --- | --- |
| P01 | `[TITLE]` | B01 |
| P02 | `[INDEX]` | B01 |
| P03 | `[ORDERED ASSETS WITH ROLE AND VERSION]` | B02 |
| P04 | `[APPROVED STORY BRIEF, AGE, BABY STATUS, TIMELINE]` | B03 |
| P05 | `[ONE CONCRETE NARRATIVE BEAT, LOCATION, ACTION, EMOTION, BODY LANGUAGE, GAZE, FRAMING]` | B04 |
| P06 | `[SPECIFIC CHANGES]` | B05 |
| P07 | `[CHARACTER, CLOTHING CONTEXT, ROOM GEOMETRY, PROPS, LIGHT/TIME, OTHER RELEVANT CANON]` | B06 |
| P08 | `[TEXT_PLUS_ART OR FULL_ART]` | B07 |
| P09 | `[APPROVED SUBTLE MOTIF OR NONE]` | B08 |
| P10 | `[MANUAL_PREVIEW_WITH_TEXT OR ARTWORK_ONLY]` | B09 |
| P11 | `[EXACT MANUSCRIPT SPREAD — no paraphrase; never let image model author copy]` | B10 |
| P12 | `[SCENE-SPECIFIC NEGATIVES]` | B11 |

Vaste waarden die in de invulvelden en de vaste tekst zelf worden genoemd:

- layouttype (P08): `TEXT_PLUS_ART` of `FULL_ART`
- tekstmodus (P10): `MANUAL_PREVIEW_WITH_TEXT` of `ARTWORK_ONLY`
- paginaornament (P09): een goedgekeurd motief of `NONE`
- rolnamen in de vaste tekst van B02: `STYLE_MASTER` en `LAYOUT_MASTER`

Waarmee elk invulveld wordt gevuld, staat in `docs/specs/03-beeld-qa-en-opmaak.md`, deel 5. Die koppeling
is een voorstel van de specificatie; Notion legt haar niet vast.

## D. Machineleesbare opdeling

De template als een rij vaste stukken (`fixed`) en invulvelden (`slot`), in volgorde. Regeleinden staan als
`\n` in de vaste stukken. Alle `text`-waarden achter elkaar geplakt geven exact de template van deel A
(sha256 `54af9d5ed2a07a46c3edb8d3fb115e1994a8a896c61bba5310b2994464d1304b`).

```json
[
 {
  "kind": "fixed",
  "id": "F01",
  "text": "Create one flat full-bleed 2:1 double-page spread of the Dutch picture book "
 },
 {
  "kind": "slot",
  "id": "P01",
  "text": "[TITLE]"
 },
 {
  "kind": "fixed",
  "id": "F02",
  "text": ", spread "
 },
 {
  "kind": "slot",
  "id": "P02",
  "text": "[INDEX]"
 },
 {
  "kind": "fixed",
  "id": "F03",
  "text": ".\nREFERENCE ROLES: "
 },
 {
  "kind": "slot",
  "id": "P03",
  "text": "[ORDERED ASSETS WITH ROLE AND VERSION]"
 },
 {
  "kind": "fixed",
  "id": "F04",
  "text": ". STYLE_MASTER defines the original Sophie's refined hand-painted gouache-like technique: expressive organic layered brushwork, matte pigment, delicate paper texture, nuanced light, natural semi-realistic anatomy, recognizable age-appropriate faces and rich but controlled materials. LAYOUT_MASTER defines Noah's calm warm ivory text zone, organic transition into the illustration and refined editorial typography. Do not copy their family, objects, settings or story into another project. Project-specific approved character, location and object references govern identity and continuity. Previous spreads are continuity evidence, not poses to copy.\nSTORY CONTEXT: "
 },
 {
  "kind": "slot",
  "id": "P04",
  "text": "[APPROVED STORY BRIEF, AGE, BABY STATUS, TIMELINE]"
 },
 {
  "kind": "fixed",
  "id": "F05",
  "text": ".\nSCENE: "
 },
 {
  "kind": "slot",
  "id": "P05",
  "text": "[ONE CONCRETE NARRATIVE BEAT, LOCATION, ACTION, EMOTION, BODY LANGUAGE, GAZE, FRAMING]"
 },
 {
  "kind": "fixed",
  "id": "F06",
  "text": ".\nINTENDED CHANGES FROM PRIOR SPREAD: "
 },
 {
  "kind": "slot",
  "id": "P06",
  "text": "[SPECIFIC CHANGES]"
 },
 {
  "kind": "fixed",
  "id": "F07",
  "text": ". Create a new meaningful visual moment, not a near-duplicate. When appropriate change the visible family members' poses and interaction, not only the child. Maintain identity and spatial logic.\nLOCKED: "
 },
 {
  "kind": "slot",
  "id": "P07",
  "text": "[CHARACTER, CLOTHING CONTEXT, ROOM GEOMETRY, PROPS, LIGHT/TIME, OTHER RELEVANT CANON]"
 },
 {
  "kind": "fixed",
  "id": "F08",
  "text": ". No accidental changes or unsupported personal details.\nLAYOUT: "
 },
 {
  "kind": "slot",
  "id": "P08",
  "text": "[TEXT_PLUS_ART OR FULL_ART]"
 },
 {
  "kind": "fixed",
  "id": "F09",
  "text": ". For text-plus-art, reserve approx. 35–38% of the spread at left for a light warm ivory paper zone, with natural painterly transition to the right-side narrative scene; adapt to exact text length and gutter safety. Keep critical details clear of binding and trim.\nPERSONALIZED PAGE ACCENT: "
 },
 {
  "kind": "slot",
  "id": "P09",
  "text": "[APPROVED SUBTLE MOTIF OR NONE]"
 },
 {
  "kind": "fixed",
  "id": "F10",
  "text": ". Reflect the child/story, preserve calm hierarchy. Never force a universal botanical branch, duplicate the unique plot object before its introduction, or add unconfirmed family members. Do not make the ornament a second narrative scene.\nTEXT MODE: "
 },
 {
  "kind": "slot",
  "id": "P10",
  "text": "[MANUAL_PREVIEW_WITH_TEXT OR ARTWORK_ONLY]"
 },
 {
  "kind": "fixed",
  "id": "F11",
  "text": ". In manual preview render the exact approved Dutch text below, letter for letter, with consistent dark chocolate-brown classical serif, natural line breaks and stable margins, no omitted/added words. In artwork-only mode render no lettering; reserve the same typesetting zone. The production renderer will typeset the exact approved text separately.\nEXACT APPROVED DUTCH STORY TEXT:\n"
 },
 {
  "kind": "slot",
  "id": "P11",
  "text": "[EXACT MANUSCRIPT SPREAD — no paraphrase; never let image model author copy]"
 },
 {
  "kind": "fixed",
  "id": "F12",
  "text": "\nOUTPUT: flat landscape 2:1, highest available resolution; no physical mockup, visible spine, binding, curvature, extra page numbers, branding or extraneous text. Avoid cartoon drift, glossy CGI, malformed anatomy, wrong people, inconsistent room or recurring objects. Same illustrator, same book, new narrative beat. "
 },
 {
  "kind": "slot",
  "id": "P12",
  "text": "[SCENE-SPECIFIC NEGATIVES]"
 },
 {
  "kind": "fixed",
  "id": "F13",
  "text": "."
 }
]
```

## E. Gebruiksregels direct onder de template (letterlijk; geen promptblok)

Deze alinea staat in Notion direct onder de template. Ze gaat niet mee in de prompt, maar bepaalt wat de
compiler en de opmaak per tekstmodus doen.

```txt
Manual mode includes exact story text for webshop experiments, visual text-check required. Production default artwork-only + deterministic renderer (approved licensed font, exact text, spacing, layout); same visual benchmark and scene inputs, not separate art direction. When artwork-only, exact text may remain in manifest for context, but no text rendered by image model. Compare rendered production spread with manually approved visual target, validate font/size/margins/line breaks. If manual and production look different, investigate layout/render settings, do not silently approve. No promise of perfect automated output.
```

- sha256: `777752b1a4bca29b803334c426b928317065f25f8b8ac4e3d0757c6a01bc8393`

## F. Ouder promptblok VISUAL_STYLE_V1 + SPREAD_LAYOUT_V1

Status: VOORLOPIG en als promptbron achterhaald. Het blok staat in de leidende standaard van het Visual
Framework (16-12-2026), maar de Master schrijft één promptbron voor: de template van deel A. Gebruik dit
blok dus niet om prompts mee samen te stellen. Het is hier bewaard omdat het de bedoelde stijl en opmaak
beschrijft. Eén zin is inhoudelijk vervangen: de vaste bladertak linksboven ('with a delicate hand-painted
leafy branch in the upper-left as a page ornament') geldt niet meer als verplichting voor elk boek (Master,
sectie D; Visual Framework, 'LEIDENDE AANVULLING').

In de Notion-uitvoer staat voor elk onderstrepingsteken een backslash (`STYLE\_REFERENCE`). Dat is opmaak van
de uitvoer, geen onderdeel van de prompt. Hieronder staan de drie namen zonder backslash: `STYLE_REFERENCE`,
`LAYOUT_REFERENCE` en `SCENE_BRIEF`. Verder is niets gewijzigd. Het blok is één regel en volledig ASCII.

```txt
Create a flat, full-bleed 2:1 landscape double-page illustration for a premium Dutch children's picture book. Match the painting technique of STYLE_REFERENCE (original Sophie kitchen illustration): expressive, organic layered gouache-like brushwork, matte pigment and delicate paper texture, refined semi-realism, natural age-appropriate anatomy, emotionally believable faces, softly modeled skin, nuanced warm light and believable material rendering. Preserve the artistic technique, not the reference's people, dog, furniture, clothes, setting or story. Follow LAYOUT_REFERENCE (approved Noah race spread): a calm warm ivory text zone on the left, gently blending into the narrative painting on the right, with a delicate hand-painted leafy branch in the upper-left as a page ornament. Keep the text zone light, spacious and uncluttered; no important objects in the text zone or binding gutter. Use the approved project-specific character, location and object references as strict identity and continuity canon. Follow the SCENE_BRIEF and its intended changes; keep all other relevant canonical features. Use natural body language and story-relevant action, believable room geometry and consistent light direction. Rich but controlled detail; no generic AI cartoon styling, oversized eyes, hard outlines, plastic CGI surfaces, copied reference characters, irrelevant props or new personal facts. No physical book mockup, binding, curvature, page borders or external shadows. OUTPUT: artwork only, no letters, words, page numbers or branding. Reserve the specified safe text zone for later typesetting.
```

- sha256: `8edd555b614a0f4e052a9b75bd7c073f52e3218f42f5f8adaa7f15f9b53c96f0`
- tekens: 1603

## G. Kandidaatprompt voor het kaftbeeld (zonder letters)

Status: HYPOTHESE. Het is een kandidaatprompt binnen het implementatievoorstel van het Cover Design Framework
V0.1 (15-12-2026). Notion kent geen vastgestelde prompttemplate voor de kaft. Het blok is één regel en
volledig ASCII.

```txt
Create a purpose-designed square front cover illustration based on the approved Cover Brief and canonical character/style references. Place the main child centrally below a generous quiet upper title zone; secondary family members and meaningful motifs support the theme. Keep exact approved identities, painterly technique, facial proportions and age. Use calm natural framing and story-appropriate color; no invented personal facts, extra characters or lettering. Do not copy external reference covers. Output flat art, no mockup. Apply typography separately.
```

- sha256: `107af7df432e54d9fc3cfbc17f86b5840b5762464fb3c811309ee6c74308660f`
- tekens: 561

## H. Hoe dit bestand is gecontroleerd

- De blokken zijn met een script uit de op 18-12-2026 gelezen Notion-tekst gehaald, niet overgetypt.
- Daarna is dit bestand opnieuw ingelezen: elk codeblok is vergeleken met de brontekst en elke hash is
  nagerekend. De stukken uit deel D geven aaneengeplakt de template van deel A.
- Op 19-12-2026 heeft een andere controleur dan de schrijver dit opnieuw gedaan, met eigen scripts. De
  Notion-tekst is opnieuw gelezen en was byte voor byte gelijk aan die van 18-12-2026. De 15 tekstblokken (A,
  B01–B11, E, F en G) zijn opnieuw vergeleken, de 15 hashes en de aantallen tekens opnieuw berekend en de
  stukken uit deel D opnieuw aaneengeplakt. Alles klopte; alleen dit punt is toegevoegd.
- Wijzigt de template in Notion, dan is dit een nieuwe templateversie. Pas dit bestand dan niet aan, maar
  voeg een nieuw bestand toe (bijvoorbeeld `prompttemplate-v1.2.md`), zodat oude manifesten te herleiden blijven.
