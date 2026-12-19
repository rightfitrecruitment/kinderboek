# Manuscript Noah C: 'Noah en de kleinste coureur' (letterlijk)

Dit bestand bewaart een goedgekeurd bronmanuscript uit Notion, teken voor teken.
Het is bedoeld als naslag en voor toetsen die op de exacte tekst controleren. Uitleg, status en regels staan
in `docs/specs/02-verhaal-en-redactie.md` (hoofdstuk 9).

Wat in een codeblok staat, is letterlijk overgenomen uit Notion. Wat buiten de codeblokken staat (koppen,
tellingen, hashes, toelichting) is door deze specificatie toegevoegd. Tekst tussen rechte dubbele
aanhalingstekens is een letterlijk citaat uit Notion; waar Notion de voornaam van de eigenaar noemt, staat
hier `[de eigenaar]`.

Het kind is verzonnen. De tekst is eigen materiaal van de eigenaar. Familieleden hebben in de tekst alleen
een rol (zoals mama en papa), geen naam.

## Status

| Gegeven | Waarde |
| --- | --- |
| Titel | Noah en de kleinste coureur (kop in Notion: 'Tekstprototype C', onder 'Hertest 02C — Noah en de kleinste coureur (13 december 2026)') |
| Fictief kind | Noah, 2 jaar. De baby is op komst; of het een broertje of een zusje wordt, is onbekend. In de tekst komen voor: mama en papa. |
| Status in Notion | Voorlopig geaccepteerd op 13-12-2026: "Besluit: voorlopig geaccepteerd als tekstprototype door [de eigenaar], niet als verkoopklaar geïllustreerd boek." (Editorial Review — Hertest 02C). Op 16-12-2026 door de Master aangewezen als bronmanuscript: sectie G heet "Approved source manuscripts (unchanged) and next prompt briefs". Daar staat ook: "Noah is currently intended example book in Shopify viewer". |
| Label | VASTGESTELD als bronmanuscript voor het voorbeeldboek van Noah (Master, sectie G). De kwaliteit van de tekst is VOORLOPIG: één volwassen beoordelaar, geen test met kinderen. |
| Datum | Geschreven en beoordeeld op 13-12-2026. Als bronmanuscript bevestigd op 16-12-2026. |
| Opbouw | 6 verhaalspreads met 29, 34, 33, 34, 31 en 27 woorden; samen 188 woorden; gemiddeld 31,3 per spread. De Master noemt dezelfde getallen (sectie C). |
| Plaats in de schrijfproeven | Derde versie voor Noah, met dezelfde invoer als A en B. De gerichte wijziging: "gezinsuitbreiding moet betekenisvol in de plot doorwerken, niet uitsluitend decor zijn". |

## Bron

| Notion-pagina | Pagina-id | Plek op de pagina | Laatst bewerkt (UTC) |
| --- | --- | --- | --- |
| 07 — Editorial Framework \| V0.1 & eerste schrijfexperiment | `43511982eef48161a4ecde30d017f78c` | 'Hertest 02C — Noah en de kleinste coureur (13 december 2026)', kopje 'Tekstprototype C' | 2026-12-16T11:01:29.795Z |
| 00 — LEES EERST \| Dear Chapter — Master Production Standard & Handover V1.1 | `43811982eef48172a7dafa7e7cc4ab12` | sectie 'G — Approved source manuscripts (unchanged) and next prompt briefs'. De Master geeft daar elke spread als één doorlopende regel, zonder alinea's, en zegt: "Exact original paragraph breaks remain in Editorial Framework; use that source for layout." Dit bestand volgt daarom het Editorial Framework. Op 18-12-2026 is nagekeken dat de woorden en leestekens op beide plekken gelijk zijn. | 2026-12-16T11:00:59.447Z |

Gelezen op 18-12-2026, rechtstreeks uit Notion (alleen lezen). De gelezen tekst is teken voor teken gelijk aan
de kopie van 17-12-2026. De tekst in dit bestand is met een hulpprogramma uit de gelezen pagina gehaald, niet
overgetikt.

## Zo lees je dit bestand

- **Eén codeblok per spread**, in de volgorde van het verhaal. De kopjes (Spread 1, Spread 2, …) staan zo in
  Notion, maar horen niet bij de verhaaltekst. Een toets kan dit bestand zo lezen: elk codeblok dat met
  ` ```txt ` begint, is één spread; andere codeblokken zijn er niet.
- **Een lege regel is een alinea-einde.** Elke alinea staat op één regel. De alinea-indeling hoort bij het
  manuscript; waar een regel in het boek afbreekt, bepaalt de opmaak.
- **De titel** hoort niet bij de verhaaltekst en telt niet mee in het aantal woorden.
- **Woorden tellen** gaat volgens de Master (sectie C): "Nederlandse woordtokens inclusief interne
  apostrof/koppelteken, interpunctie niet apart, titel uitgesloten." Een woord is dus een rij letters of
  cijfers, waarin een apostrof of koppelteken midden in het woord meetelt (`auto's` is één woord).
- **Hash**: sha256 over de UTF-8-bytes van precies de tekst in het codeblok. Regels zijn gescheiden door één
  LF (U+000A); tussen twee alinea's staat dus LF LF. Na de laatste alinea staat geen regeleinde. De hash van
  het hele manuscript gaat over alle spreads achter elkaar, met tussen twee spreads LF LF LF.
- **Tekens tellen**: het aantal Unicode-tekens van de tekst in het codeblok, de regeleinden meegeteld.
- **Tekens in deze tekst.** Buiten gewone letters, cijfers en leestekens komen deze tekens voor: `‘` enkel aanhalingsteken openen (U+2018); `’` enkel aanhalingsteken sluiten (U+2019); `…` beletselteken (U+2026); letters met een accent: `È` (U+00C8), `é` (U+00E9). De apostrof binnen een woord is een rechte apostrof (U+0027): `auto's`. Er staan geen tabs, geen dubbele spaties en geen spaties aan het begin of eind van een alinea. Alle tekens staan in de samengestelde vorm (NFC).

## Bijzonderheden

- **Onbekend geslacht.** Het is niet bekend of de baby een broertje of een zusje wordt. De tekst zegt steeds `de baby` en verwijst met `die`. De woorden broertje, zusje, hij en zij komen voor de baby niet voor. Dit is een waarneming van deze specificatie aan de tekst.
- **Wie zwanger is.** De tekst zegt niet wie de baby draagt. Er staat alleen: `als de baby straks komt`. Ook dit is een waarneming aan de tekst.

## De tekst

### Spread 1

```txt
‘Klaar voor de race?’

Noah zet drie auto's naast elkaar.

Eén voor mama. Eén voor papa. Eén voor Noah.

‘Drie, twee, één… BROEM!’

Papa rijdt achteruit.

‘Verkeerde kant, papa!’
```

29 woorden, 6 alinea's, 178 tekens. sha256: `376ecce17471026f2483d3fc4708ebea8d5be79d2d728dff35318d5fa477b77a`

### Spread 2

```txt
Noah pakt nog een auto.

Een piepkleine.

‘Voor de baby!’

‘Wat lief,’ zegt mama. ‘Maar als de baby straks komt, kan die nog niet met auto's rijden.’

Noah kijkt naar het autootje.

Nog niet?
```

34 woorden, 6 alinea's, 191 tekens. sha256: `9fdb85b3c88a0fd998e755a051a3582302616a48dbf1ff8d2e9f50bc1d7b8548`

### Spread 3

```txt
Mama houdt haar handen dicht bij elkaar.

‘De baby is straks nog zo klein. Die moet veel slapen en drinken.’

‘En huilen,’ zegt papa.

‘WÈÈÈÈH!’

Noah kijkt naar papa.

Wat een gekke baby!
```

33 woorden, 6 alinea's, 188 tekens. sha256: `d1653b31de9a21fec751eca95c5d41f6fcb40c25db5b9d9f0050105e26ccaf4c`

### Spread 4

```txt
‘Maar de baby kan wel naar jou luisteren,’ zegt mama.

Noah rijdt met zijn auto over het kleed.

‘Brrrrroem.’

‘En straks kan de baby ook jouw auto zien.’

Noah houdt het autootje omhoog.

‘Toet!’
```

34 woorden, 6 alinea's, 196 tekens. sha256: `5ba9589ae3e5bc508887d69c1d5f555695165b97bb6a0ae8a621d94fac439816`

### Spread 5

```txt
‘Zullen we een garage bouwen?’ vraagt papa.

Samen stapelen ze blokken op elkaar.

Eén plekje voor iedere auto.

Papa probeert zijn grote auto naar binnen te rijden.

BONK!

Die past niet!
```

31 woorden, 6 alinea's, 188 tekens. sha256: `9d14a55a02c1009397950853cd54b70fe16d0a79f4e8d51971b8e288705a53d1`

### Spread 6

```txt
Noah zet het kleine autootje in de garage.

‘Voor later,’ zegt mama.

Ze trekt Noah op schoot.

‘Nog een rondje racen?’

Noah knikt.

Drie, twee, één…

BROEM!
```

27 woorden, 7 alinea's, 158 tekens. sha256: `e0f54b22c291e67637eaea0b36e28f5d932291b732c1ba0fca48539d977547f1`

## Controlegetallen

| Spread | Woorden | Alinea's | Tekens | sha256 |
| --- | --- | --- | --- | --- |
| 1 | 29 | 6 | 178 | `376ecce17471026f2483d3fc4708ebea8d5be79d2d728dff35318d5fa477b77a` |
| 2 | 34 | 6 | 191 | `9fdb85b3c88a0fd998e755a051a3582302616a48dbf1ff8d2e9f50bc1d7b8548` |
| 3 | 33 | 6 | 188 | `d1653b31de9a21fec751eca95c5d41f6fcb40c25db5b9d9f0050105e26ccaf4c` |
| 4 | 34 | 6 | 196 | `5ba9589ae3e5bc508887d69c1d5f555695165b97bb6a0ae8a621d94fac439816` |
| 5 | 31 | 6 | 188 | `9d14a55a02c1009397950853cd54b70fe16d0a79f4e8d51971b8e288705a53d1` |
| 6 | 27 | 7 | 158 | `e0f54b22c291e67637eaea0b36e28f5d932291b732c1ba0fca48539d977547f1` |
| Hele manuscript | 188 | 37 | 1114 | `957d358f2b424d878de09484a94ca1d11e7d0a5c5eeb0bc72fd130cef454a99d` |

## Wat Notion over deze tekst zegt

- Oordeel van de eigenaar (letterlijk uit het formulier): "Leesplezier: Goed.", "Babythema: Goed." en "Personalisatie: Voldoende."
- Waarom het thema hier wel werkt: "C: de vierde auto is bestemd voor de toekomstige baby; Noah ontdekt dat een pasgeboren baby nog niet zelf met auto's kan spelen. Het bewaren van een autootje voor later verbindt het begin, de ontdekking en het slot."
- De themavervangingstest: "Bij themavervanging moet de betekenis van deze ontwikkeling veranderen: de baby is niet slechts decor."
- Verbeterpunten, zonder revisie: "Verbeterpunten: spreads 3–4 bevatten relatief veel directe uitleg; garage wordt door papa voorgesteld, had ook uit Noahs spel kunnen voortkomen. Dit zijn redactionele voorkeuren, geen vastgestelde ernstige fouten." En: "Bewaar origineel; geen revisie nodig voor deze voorlopige acceptatie."
- Voor het beeld en latere scènes: "Bij illustratie of latere scène geen klein speelgoed aan een pasgeborene geven."
- De plot ligt vast: "Never switch to dino plot without deliberate new version." (Master, sectie G).
- Het gebruiksmoment was voor de proef aangenomen: "Zelfde fictieve Noah-input en hypothetisch bevestigd gebruiksmoment als A/B: ouders hebben nieuws al verteld; boek ter voorbereiding."

## Voorgestelde wijzigingen die niet zijn uitgevoerd

Notion noemt voor deze tekst geen voorstel voor een andere formulering.

## Wat niet bewezen is

- De tekst is door één volwassene beoordeeld, de eigenaar zelf. Er is geen test met kinderen of ouders gedaan
  en er was geen onafhankelijke beoordelaar. Notion: "Geen representatief slagingspercentage; geen echte
  kinderen, onafhankelijke modelruns, geïllustreerde boeken, proefdrukken of verkoopvalidatie."
- De tekst is in één gesprek door één AI geschreven, zonder onafhankelijke tweede poging.
- Alle gebeurtenissen en gesprekken in de tekst zijn verzonnen.
