# Manuscript Mila: 'Mila en de dino die wilde logeren' (letterlijk)

Dit bestand bewaart een voorlopig geaccepteerd tekstprototype uit Notion, teken voor teken.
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
| Titel | Mila en de dino die wilde logeren (kop in Notion: 'Tekstprototype — Mila en de dino die wilde logeren') |
| Fictief kind | Mila, 4 jaar. Er is een broertje op komst. In de tekst komen voor: mama, papa, oma en knuffel Dikkie. In het project bestaan meer profielen met de naam Mila; dit is de Mila uit het Editorial Framework (zie `docs/specs/01-intake-en-personalisatie.md`, hoofdstuk 7.7). |
| Status in Notion | Voorlopig geaccepteerd op 13-12-2026: "Uitkomst: voorlopig geaccepteerd door [de eigenaar]." (Editorial Review 03). De eigenaar vroeg wel om een andere zin in spread 4; die wijziging is niet uitgevoerd. De Master noemt deze tekst niet: het is geen aangewezen bronmanuscript voor een voorbeeldboek. |
| Label | VOORLOPIG. Eén volwassen beoordelaar, geen test met kinderen. Eén gevraagde taalwijziging staat nog open. |
| Datum | Geschreven en beoordeeld op 13-12-2026. |
| Opbouw | 8 verhaalspreads met 33, 35, 33, 40, 28, 32, 52 en 38 woorden; samen 291 woorden; gemiddeld 36,4 per spread. Deze telling is van deze specificatie, met de telregel van de Master. Notion geeft voor deze tekst geen telling. |
| Plaats in de schrijfproeven | Derde schrijfexperiment, met een nieuw verzonnen profiel: "Acht spreads als testkeuze." |

## Bron

| Notion-pagina | Pagina-id | Plek op de pagina | Laatst bewerkt (UTC) |
| --- | --- | --- | --- |
| 07 — Editorial Framework \| V0.1 & eerste schrijfexperiment | `43511982eef48161a4ecde30d017f78c` | 'Schrijfexperiment 03 — Mila, nieuw fictief contrastprofiel (13 december 2026)', kopje 'Tekstprototype — Mila en de dino die wilde logeren' | 2026-12-16T11:01:29.795Z |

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
- **Tekens in deze tekst.** Buiten gewone letters, cijfers en leestekens komen deze tekens voor: `‘` enkel aanhalingsteken openen (U+2018); `’` enkel aanhalingsteken sluiten (U+2019); `…` beletselteken (U+2026); letters met een accent: `é` (U+00E9). Er komt geen rechte apostrof (U+0027) voor. Er staan geen tabs, geen dubbele spaties en geen spaties aan het begin of eind van een alinea. Alle tekens staan in de samengestelde vorm (NFC).

## De tekst

### Spread 1

```txt
Mila staat in de keuken.

Samen met papa maakt ze koekjes.

‘Deze wordt een dinosaurus!’

Papa kijkt naar het deeg.

‘Met zes poten?’

Mila telt ze.

‘Dat is een héél bijzondere dinosaurus, papa.’
```

33 woorden, 7 alinea's, 196 tekens. sha256: `5f5b64a37ed0d34c7ae8a5b159c210b7b5c337a0906383d1414f83ad475162e3`

### Spread 2

```txt
‘Mama, wanneer komt mijn broertje?’

‘Dat weten we nog niet precies,’ zegt mama.

‘Als het zover is, ga jij een tijdje bij oma logeren.’

Mila kijkt naar haar koekjes.

‘Maar wat als het zondag is?’
```

35 woorden, 5 alinea's, 198 tekens. sha256: `499ed05e48f080b550e45c39361d4f3ad8946bfeaf7d0b109e3124dc03334c20`

### Spread 3

```txt
Mila haalt haar logeertas tevoorschijn.

Haar pyjama gaat erin.

Haar tandenborstel ook.

En Dikkie, haar dinosaurusknuffel.

Mila probeert de tas dicht te maken.

Rits, rits…

O nee!

Dikkies kop steekt er nog uit.
```

33 woorden, 8 alinea's, 215 tekens. sha256: `bdd8c820d318525e69e8ed85a67617312fa27357986ddd81b2746e74af2f951a`

### Spread 4

```txt
‘Dikkie wil naar buiten kijken,’ zegt papa.

‘Nee!’ giechelt Mila. ‘Hij wil koekjes bakken!’

Ze kijkt naar de keuken.

‘Kunnen we de oven ook meenemen?’

Papa kijkt naar de oven. Dan naar de tas.

‘Dat wordt een héél moeilijke ritssluiting.’
```

40 woorden, 6 alinea's, 242 tekens. sha256: `c1d2a5ff5bd8a97e680412f0e1895108c37c25a0ffa19624b038f0d501384d6e`

### Spread 5

```txt
Papa belt oma.

‘Oma!’ roept Mila. ‘Heb jij een oven?’

‘Jazeker!’

‘En aardbeien?’

‘Die kunnen we halen.’

‘En dinosaurussen?’

Oma denkt even na.

‘Die moet jij maar meenemen!’
```

28 woorden, 8 alinea's, 179 tekens. sha256: `1b41cc954c9e047bb37d15ab40806321c43ff871530ad63a91e03eb37cee028f`

### Spread 6

```txt
Mila maakt samen met papa een receptkaart.

Met een aardbei, een koekje en een dinosaurus.

‘Dan weet oma precies wat we gaan maken.’

Papa tekent een dinosaurus met zes poten.

‘PAPAAA! Alweer!’
```

32 woorden, 5 alinea's, 195 tekens. sha256: `cb8496219725d4f347c7485e104f5f7f1df76a71ea282e75825b93aefe66fee2`

### Spread 7

```txt
Mama komt naast Mila zitten.

‘Als je broertje geboren wordt, zorgen papa en ik ervoor dat jij weet wat er gaat gebeuren. En oma is er voor jou.’

Mila kruipt tegen mama aan.

‘En als ik jullie mis?’

‘Dan mag je dat altijd tegen oma zeggen.’

Mama geeft haar een dikke kus.
```

52 woorden, 6 alinea's, 274 tekens. sha256: `ea9356b5d548d140ed17f72740e12fdb124c5e159f94975a8e849f45f6ff70d3`

### Spread 8

```txt
Mila stopt de receptkaart in haar tas.

Dikkie krijgt een plekje bovenop.

Nu past alles.

‘Klaar om te logeren!’ zegt Mila.

Papa wijst naar de keuken.

‘En die arme koekjes dan?’

Mila rent terug.

Ook dinosaurussen krijgen honger!
```

38 woorden, 8 alinea's, 233 tekens. sha256: `d1ef629eda00d175668c7af0bf26028038d5876e9ef0a54fc2445128a83ba025`

## Controlegetallen

| Spread | Woorden | Alinea's | Tekens | sha256 |
| --- | --- | --- | --- | --- |
| 1 | 33 | 7 | 196 | `5f5b64a37ed0d34c7ae8a5b159c210b7b5c337a0906383d1414f83ad475162e3` |
| 2 | 35 | 5 | 198 | `499ed05e48f080b550e45c39361d4f3ad8946bfeaf7d0b109e3124dc03334c20` |
| 3 | 33 | 8 | 215 | `bdd8c820d318525e69e8ed85a67617312fa27357986ddd81b2746e74af2f951a` |
| 4 | 40 | 6 | 242 | `c1d2a5ff5bd8a97e680412f0e1895108c37c25a0ffa19624b038f0d501384d6e` |
| 5 | 28 | 8 | 179 | `1b41cc954c9e047bb37d15ab40806321c43ff871530ad63a91e03eb37cee028f` |
| 6 | 32 | 5 | 195 | `cb8496219725d4f347c7485e104f5f7f1df76a71ea282e75825b93aefe66fee2` |
| 7 | 52 | 6 | 274 | `ea9356b5d548d140ed17f72740e12fdb124c5e159f94975a8e849f45f6ff70d3` |
| 8 | 38 | 8 | 233 | `d1ef629eda00d175668c7af0bf26028038d5876e9ef0a54fc2445128a83ba025` |
| Hele manuscript | 291 | 53 | 1753 | `91117390540e175166e38db9c4410c5dd4d9a6d45fd6db21ea2fa805d4086986` |

## Wat Notion over deze tekst zegt

- Oordeel van de eigenaar (letterlijk uit het formulier): "Leesplezier: Goed.", "Centrale thema: Goed." en "Personalisatie: Goed."
- Kritiek van de eigenaar op de laatste zin van spread 4: "Ik denk dat dit te lastig is om te begrijpen, en het komt er denk ik ook niet natuurlijk uit voor kinderen. Een wat luchtiger makkelijker antwoord is beter."
- Waarom het thema werkt: "De komst van het broertje is de aanleiding voor de voorbereiding; de baby is niet slechts decor. Niet iedere spread hoeft de baby te noemen."
- De ouder vroeg in de verzonnen invoer: "Graag een grappig verhaal. Niet te veel over het ziekenhuis." Het woord ziekenhuis komt in de tekst niet voor (waarneming van deze specificatie).
- Het logeren is een plan, geen zekerheid: "Geen garantie exacte timing of duur; het logeren is een verwacht plan." In spread 2 houdt de tekst dat zelf open.
- Over de vraag van Mila in spread 7: "Een fictieve vraag over missen is geen claim dat Mila werkelijk bang is."

## Voorgestelde wijzigingen die niet zijn uitgevoerd

De tekst hierboven is de oorspronkelijke tekst. Notion noemt wel voorstellen voor een wijziging. Die horen
niet bij dit manuscript. Een wijziging vraagt een nieuwe versie van het manuscript.

- Spread 4, laatste alinea (de belangrijkste). "Voorgestelde vervanging: ‘Oei! Dan hebben we een véél grotere tas nodig!’" Notion: "Aanpassing spread 4 is de belangrijkste revisie; overige suggesties optioneel."
- Spread 6, laatste alinea (optioneel). "Optionele vervanging: ‘Hé, die heeft óók zes poten!’"
- Spread 7, tweede alinea (optioneel). "Voorstel: ‘Als het bijna zover is, vertellen we je wanneer je naar oma gaat. Dan neemt Dikkie zijn recept mee!’"
- Geen van de drie is uitgevoerd of opnieuw goedgekeurd: "Originele tekst bewaren als testdata. Geen volledige herschrijfcyclus of nieuwe goedkeuring van gewijzigde passages uitgevoerd." (Editorial Review 03, 'Kritische AI-audit en revisievoorstellen').

## Wat niet bewezen is

- De tekst is door één volwassene beoordeeld, de eigenaar zelf. Er is geen test met kinderen of ouders gedaan
  en er was geen onafhankelijke beoordelaar. Notion: "Geen representatief slagingspercentage; geen echte
  kinderen, onafhankelijke modelruns, geïllustreerde boeken, proefdrukken of verkoopvalidatie."
- De tekst is in één gesprek door één AI geschreven, zonder onafhankelijke tweede poging.
- Alle gebeurtenissen en gesprekken in de tekst zijn verzonnen.
