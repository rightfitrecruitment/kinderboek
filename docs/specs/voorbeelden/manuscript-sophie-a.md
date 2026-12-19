# Manuscript Sophie A: 'Sophie en de pannenkoekentijger' (letterlijk)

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
| Titel | Sophie en de pannenkoekentijger (kop in Notion: 'Verhaal A — Sophie en de pannenkoekentijger') |
| Fictief kind | Sophie, 5 jaar. Haar zusje is al geboren. In de tekst komen voor: mama, papa, het zusje (de baby) en hond Bo. |
| Status in Notion | Voorlopig geaccepteerd als tekstprototype op 13-12-2026: "Vier voorlopig geaccepteerd (Sophie A/B, Noah C, Mila), twee afgekeurd (Noah A/B)." (Editorial Framework V1.0, 'Status en bewijsgrenzen'). Op 16-12-2026 door de Master aangewezen als bronmanuscript: sectie G heet "Approved source manuscripts (unchanged) and next prompt briefs". |
| Label | VASTGESTELD als bronmanuscript voor het voorbeeldboek van Sophie (Master, sectie G). De kwaliteit van de tekst is VOORLOPIG: één volwassen beoordelaar, geen test met kinderen. |
| Datum | Geschreven en beoordeeld op 13-12-2026. Als bronmanuscript bevestigd op 16-12-2026. |
| Opbouw | 8 verhaalspreads met 35, 38, 39, 35, 44, 39, 48 en 41 woorden; samen 319 woorden; gemiddeld 39,9 per spread. De Master noemt dezelfde getallen (sectie C). |
| Plaats in de schrijfproeven | Variant A van het eerste schrijfexperiment: "A is geschreven met vrijere plot". |

## Bron

| Notion-pagina | Pagina-id | Plek op de pagina | Laatst bewerkt (UTC) |
| --- | --- | --- | --- |
| 07 — Editorial Framework \| V0.1 & eerste schrijfexperiment | `43511982eef48161a4ecde30d017f78c` | '3.2 — Eerste schrijfexperiment: Sophie', kopje 'Verhaal A — Sophie en de pannenkoekentijger' | 2026-12-16T11:01:29.795Z |
| 00 — LEES EERST \| Dear Chapter — Master Production Standard & Handover V1.1 | `43811982eef48172a7dafa7e7cc4ab12` | sectie 'G — Approved source manuscripts (unchanged) and next prompt briefs'. De tekst staat daar nog een keer, met dezelfde alinea's. Op 18-12-2026 is nagekeken dat beide plekken alinea voor alinea gelijk zijn. | 2026-12-16T11:00:59.447Z |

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
- **Tekens in deze tekst.** Buiten gewone letters, cijfers en leestekens komen deze tekens voor: `‘` enkel aanhalingsteken openen (U+2018); `’` enkel aanhalingsteken sluiten (U+2019); letters met een accent: `è` (U+00E8). Er komt geen rechte apostrof (U+0027) voor. Er staan geen tabs, geen dubbele spaties en geen spaties aan het begin of eind van een alinea. Alle tekens staan in de samengestelde vorm (NFC).

## De tekst

### Spread 1

```txt
Sophie ligt in bed.

‘Mama?’

Vanuit de andere kamer klinkt gehuil. Haar kleine zusje is wakker.

Papa komt binnen.

‘Zal ik je vanavond instoppen?’

Sophie trekt haar deken tot over haar neus.

‘Ik wilde mama.’
```

35 woorden, 7 alinea's, 211 tekens. sha256: `0e205afc62097be4fc0fc33dcc37f57712377a93f1d8ce38fa1feb4b2996680f`

### Spread 2

```txt
De volgende ochtend maakt Sophie een tekening.

Een tijger met geweldige, grote tanden. En een staart die bijna niet op het papier past.

‘Grrrr!’ doet Sophie.

Bo komt nieuwsgierig kijken.

‘Niet schrikken, Bo. Hij is maar van papier.’
```

38 woorden, 5 alinea's, 236 tekens. sha256: `15268da5275dd59f84e809cdd63d518f0fc24a7e46fa593f4c79b1356e13504b`

### Spread 3

```txt
In de keuken bakt papa pannenkoeken.

Sophie kijkt naar haar tekening. Dan naar de pannenkoeken.

Ze krijgt een idee.

‘Papa, kunnen tijgers eigenlijk pannenkoeken eten?’

‘Dat weet ik niet,’ zegt papa. ‘Maar deze tijger heeft er vast trek in.’
```

39 woorden, 5 alinea's, 244 tekens. sha256: `454d428129d6db56c61e4ce550b813570dea09d76f8477345d8898a60aabf29b`

### Spread 4

```txt
Samen maken ze een tijgergezicht op een pannenkoek.

Twee stukjes banaan als ogen. Een aardbei als neus.

Sophie draait zich om.

‘Mama! Kijk eens!’

Maar mama geeft de baby te drinken.

Sophies schouders zakken.

‘Alweer?’
```

35 woorden, 7 alinea's, 223 tekens. sha256: `070de394121e89ce37e45cdb85ac87fc51fa949fec030b309aa081ee02c927c6`

### Spread 5

```txt
‘Je wilde me iets laten zien, hè?’ zegt mama.

Sophie knikt.

‘Mijn tijger.’

‘Kom maar naast me zitten.’

Sophie schuift haar stoel dichterbij.

Ze vertelt mama over de tanden en de lange staart.

Dan kijkt ze naar de baby.

‘Die heeft helemaal geen tijgertanden!’
```

44 woorden, 8 alinea's, 265 tekens. sha256: `7a4ab09aa34021a6114aaf019d5fec415491f26e84fc1e3dab060d8b9d74e1e1`

### Spread 6

```txt
Als de baby klaar is met drinken, komt mama aan tafel.

Ze maakt zelf een pannenkoekendier.

‘Een olifant,’ zegt ze trots.

Sophie kijkt.

‘Mama! Dat lijkt op een aardappel!’

Ze lachen allebei zo hard dat Bo zijn kop scheefhoudt.
```

39 woorden, 6 alinea's, 230 tekens. sha256: `9e8b869c8d8e2cb9171d5cb8c94aca90cb47e4e24406467aa63fcf628045f058`

### Spread 7

```txt
Die avond trekt Sophie haar pyjama aan.

Ze hoort haar zusje een geluidje maken.

‘Is mama weer bezig?’ vraagt ze aan papa.

‘Even,’ zegt papa.

Sophie vindt het nog steeds niet leuk om te wachten.

Dan verschijnt mama in de deuropening.

‘Heb jij nog ruimte voor een aardappelolifant?’
```

48 woorden, 7 alinea's, 286 tekens. sha256: `57d104a90392e55df220cb9a251d726637a2c5d82ba5663ab1d57aae135ea6fa`

### Spread 8

```txt
Sophie schuift een stukje op.

Mama kruipt naast haar op bed.

‘Ik vond het fijn met jou vandaag,’ fluistert mama.

Sophie legt haar hoofd tegen mama aan.

Op het nachtkastje ligt de papieren tijger.

‘Welterusten, tijger.’

‘Grrrr,’ fluistert mama.

Sophie giechelt.
```

41 woorden, 8 alinea's, 267 tekens. sha256: `c2d0edc7f73d5c24e2c0a4c8cd8d51fc7bc30b941a8a36a85e9c9322fcb33e23`

## Controlegetallen

| Spread | Woorden | Alinea's | Tekens | sha256 |
| --- | --- | --- | --- | --- |
| 1 | 35 | 7 | 211 | `0e205afc62097be4fc0fc33dcc37f57712377a93f1d8ce38fa1feb4b2996680f` |
| 2 | 38 | 5 | 236 | `15268da5275dd59f84e809cdd63d518f0fc24a7e46fa593f4c79b1356e13504b` |
| 3 | 39 | 5 | 244 | `454d428129d6db56c61e4ce550b813570dea09d76f8477345d8898a60aabf29b` |
| 4 | 35 | 7 | 223 | `070de394121e89ce37e45cdb85ac87fc51fa949fec030b309aa081ee02c927c6` |
| 5 | 44 | 8 | 265 | `7a4ab09aa34021a6114aaf019d5fec415491f26e84fc1e3dab060d8b9d74e1e1` |
| 6 | 39 | 6 | 230 | `9e8b869c8d8e2cb9171d5cb8c94aca90cb47e4e24406467aa63fcf628045f058` |
| 7 | 48 | 7 | 286 | `57d104a90392e55df220cb9a251d726637a2c5d82ba5663ab1d57aae135ea6fa` |
| 8 | 41 | 8 | 267 | `c2d0edc7f73d5c24e2c0a4c8cd8d51fc7bc30b941a8a36a85e9c9322fcb33e23` |
| Hele manuscript | 319 | 53 | 1983 | `3c5decbc6e161453712ed4ac07dec3ddae14e1040a0e60a8216e7f40a6c5b032` |

## Wat Notion over deze tekst zegt

- Oordeel van de eigenaar (Editorial Review 01): "Voorkeur: both (beide ongeveer even goed)." Dat gaat over de varianten A en B samen.
- Sterk volgens de AI-kritiek: "'Dat lijkt op een aardappel' keert terug als 'aardappelolifant' en afsluitend 'Grrrr'; grappen verbinden scènes."
- Zwakker volgens de AI-kritiek: "Middendeel is meer huiselijk dan doelgericht; Sophie heeft minder lang een herkenbaar eigen doel."
- Over het slot: "Keert terug naar bedtijd, herhaalt tijger en grap; concrete wederzijdse verbinding zonder gegarandeerde routine."
- De Master geeft bij spread 8 de aanwijzing voor het beeld: "no forced promise all worries disappear".
- Voor de kaft noemt het Cover Design Framework (regel CV-04) een titel en een ondertitel: "Voor Sophie: Sophie en de pannenkoekentijger / Een verhaal over grote zus worden."
- De 116 woorden in de proefafbeelding `IMG_8990.webp` horen niet bij dit manuscript: "Nieuwe slaapkamerillustratie IMG_8990.webp bevat niet het geaccepteerde manuscript; de tekst is nieuw." (Master, sectie C).

## Voorgestelde wijzigingen die niet zijn uitgevoerd

De tekst hierboven is de oorspronkelijke tekst. Notion noemt wel voorstellen voor een wijziging. Die horen
niet bij dit manuscript. Een wijziging vraagt een nieuwe versie van het manuscript.

- Spread 2, tweede alinea. Notion noemt een mogelijke andere zin: "Mogelijke revisie A spread 2: 'Een tijger met héél grote tanden.'" De reden: "'Een tijger met geweldige, grote tanden' is stilistisch minder vloeiend". Dit is niet doorgevoerd: "Originele versies behouden als testdata. Geen feitelijke herziening of nieuwe harde regel doorgevoerd." (Editorial Review 01, 'Regelonderzoek en revisievoorstellen').

## Wat niet bewezen is

- De tekst is door één volwassene beoordeeld, de eigenaar zelf. Er is geen test met kinderen of ouders gedaan
  en er was geen onafhankelijke beoordelaar. Notion: "Geen representatief slagingspercentage; geen echte
  kinderen, onafhankelijke modelruns, geïllustreerde boeken, proefdrukken of verkoopvalidatie."
- De tekst is in één gesprek door één AI geschreven, zonder onafhankelijke tweede poging.
- Alle gebeurtenissen en gesprekken in de tekst zijn verzonnen.
