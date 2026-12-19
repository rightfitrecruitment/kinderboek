# AFGEKEURD tekstprototype Noah B: 'De zachtste auto van de wereld' (letterlijk)

Dit bestand bewaart een AFGEKEURD tekstprototype uit Notion, teken voor teken.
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
| Titel | De zachtste auto van de wereld (kop in Notion: 'Verhaal B — De zachtste auto van de wereld') |
| Fictief kind | Noah, 2 jaar. De baby is op komst; of het een broertje of een zusje wordt, is onbekend. In de tekst komen voor: mama en papa. |
| Status in Notion | AFGEKEURD op 13-12-2026. De eigenaar: "Voorkeur: neither (geen van beide goed genoeg)." De AI-audit: "Afgekeurd voor deze propositie; bruikbare humor/ritme behouden als inspiratie." (Editorial Review 02). |
| Label | Afgekeurd. Dit is een negatief voorbeeld. Gebruik deze tekst nooit als boektekst. |
| Datum | Geschreven en beoordeeld op 13-12-2026. |
| Opbouw | 6 verhaalspreads met 22, 23, 18, 18, 20 en 22 woorden; samen 123 woorden; gemiddeld 20,5 per spread. Deze telling is van deze specificatie, met de telregel van de Master. Notion geeft voor deze tekst geen telling. |
| Plaats in de schrijfproeven | Variant B van het tweede schrijfexperiment: "B vrijere schrijfopdracht met dezelfde kerndata en grenzen". |

## Bron

| Notion-pagina | Pagina-id | Plek op de pagina | Laatst bewerkt (UTC) |
| --- | --- | --- | --- |
| 07 — Editorial Framework \| V0.1 & eerste schrijfexperiment | `43511982eef48161a4ecde30d017f78c` | 'Schrijfexperiment 02 — Noah (13 december 2026)', kopje 'Verhaal B — De zachtste auto van de wereld' | 2026-12-16T11:01:29.795Z |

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
- **Tekens in deze tekst.** Buiten gewone letters, cijfers en leestekens komen deze tekens voor: `‘` enkel aanhalingsteken openen (U+2018); `’` enkel aanhalingsteken sluiten (U+2019); letters met een accent: `á` (U+00E1), `é` (U+00E9). De apostrof binnen een woord is een rechte apostrof (U+0027): `papa's`. Er staan geen tabs, geen dubbele spaties en geen spaties aan het begin of eind van een alinea. Alle tekens staan in de samengestelde vorm (NFC).

## Bijzonderheden

- **Waarvoor dit bestand dient.** Een redactionele beoordelaar moet deze tekst afkeuren op het criterium samenhang en thematische functie, ook al is de tekst grappig en prettig voor te lezen. Het is dus een vast testgeval voor de beoordelaar, niet voor het boek. Zie de specificatie, hoofdstuk 4 en 9.
- **Lengte.** Met 123 woorden zit deze tekst onder het latere streefgebied voor 2 jaar (150–250 woorden). Notion keurde de tekst af om het thema, niet om de lengte. Dat het streefgebied later kwam, is een waarneming van deze specificatie.

## De tekst

### Spread 1

```txt
Noah rijdt met zijn auto door de kamer.

‘BROEM! TOET! TOET!’

Papa doet zijn handen voor zijn oren.

‘Wat een grote motor!’
```

22 woorden, 4 alinea's, 124 tekens. sha256: `c35230c4d976325430d0f062478085cadbe54855ae57df9bb1fdd8ad52ae9ee3`

### Spread 2

```txt
Mama houdt een pop vast.

‘Kijk, Noah. Zo klein kan een baby zijn.’

Ze wiegt de pop.

Heen en weer. Heen en weer.
```

23 woorden, 4 alinea's, 114 tekens. sha256: `76ba1ef7a9b2ad06df7293e0da6bfdfd934fe8a94d320c313388723e77d86778`

### Spread 3

```txt
‘De pop gaat slapen,’ zegt mama.

Noah rijdt erlangs.

‘TOET!’

Papa schrikt.

‘Oei! Die auto is nog wakker!’
```

18 woorden, 5 alinea's, 109 tekens. sha256: `cbefd676f2800b99dd710b7471e0e87a1d1645cadeb57319ceec8ee022364016`

### Spread 4

```txt
Noah probeert het nog een keer.

‘Broem.’

En nog een keer.

‘Broempje.’

Mama lacht.

‘Wat een klein motortje!’
```

18 woorden, 6 alinea's, 112 tekens. sha256: `15cc37b48dffce67e8f4be91a790335756318bf38ec3a17afc9d5d70ebf6f2be`

### Spread 5

```txt
Papa ligt op de bank.

Zijn ogen zijn dicht.

‘Prrrrrrr.’

Noah kijkt naar mama.

Wat is dát voor een motor?
```

20 woorden, 5 alinea's, 108 tekens. sha256: `ac5e2fb281c5423628984aa40500a63bc632860810196f2951dbe12c691f3261`

### Spread 6

```txt
Noah klimt naast papa.

Mama komt erbij.

De auto rijdt zachtjes over papa's arm.

‘Broempje.’

Papa opent één oog.

‘Toet!’

Iedereen lacht.
```

22 woorden, 7 alinea's, 141 tekens. sha256: `cb2850ba721c4997c3d64ac71e0d4dec9e3924649a26466578bd22056374b10e`

## Controlegetallen

| Spread | Woorden | Alinea's | Tekens | sha256 |
| --- | --- | --- | --- | --- |
| 1 | 22 | 4 | 124 | `c35230c4d976325430d0f062478085cadbe54855ae57df9bb1fdd8ad52ae9ee3` |
| 2 | 23 | 4 | 114 | `76ba1ef7a9b2ad06df7293e0da6bfdfd934fe8a94d320c313388723e77d86778` |
| 3 | 18 | 5 | 109 | `cbefd676f2800b99dd710b7471e0e87a1d1645cadeb57319ceec8ee022364016` |
| 4 | 18 | 6 | 112 | `15cc37b48dffce67e8f4be91a790335756318bf38ec3a17afc9d5d70ebf6f2be` |
| 5 | 20 | 5 | 108 | `ac5e2fb281c5423628984aa40500a63bc632860810196f2951dbe12c691f3261` |
| 6 | 22 | 7 | 141 | `cb2850ba721c4997c3d64ac71e0d4dec9e3924649a26466578bd22056374b10e` |
| Hele manuscript | 123 | 31 | 723 | `3105721e891f65451766b372923e7611c29de47426cdcdb289c4b65685a24c92` |

## Wat Notion over deze tekst zegt

- Oordeel van de eigenaar: "Verhaal B is het sterkst en ook het grappigst." En over beide teksten: "Het babythema komt bijna niet terug, bij B helemaal niet".
- De AI-audit over de plot: "Duidelijke speelse ontwikkeling van luid naar zacht en grap met snurkende papa; geen echte ontwikkeling van toekomstige gezinsuitbreiding."
- De AI-audit over het thema: "Pop slaapt, daarna gaat het vooral over geluiden en papa."
- De AI-audit over het ouderdoel: "Onvoldoende; risico dat het enkel een verhaal over stil spelen wordt, niet over een nieuwe baby."
- Later, bij de beoordeling van versie C, vat Notion het zo samen: "B (geluidenspel waarbij babythema wegvalt)" (Editorial Review — Hertest 02C).
- Wat wel goed was: "Geluidscontrast, herhaling, korte zinnen, speelse wending; humor volgens [de eigenaar] sterker."
- De tekst blijft bewaard: "Noahs oorspronkelijke testteksten ongewijzigd behouden."
- Het gebruiksmoment was voor de proef aangenomen: "Hypothetisch voor deze twee teksten aangenomen: ouders hebben nieuws inmiddels verteld en kiezen voorbereiding. Dit is geen werkelijk ingevuld gegeven en geen toestemming voor commerciële productie."

## Voorgestelde wijzigingen die niet zijn uitgevoerd

Notion noemt voor deze tekst geen voorstel voor een andere formulering.

## Wat niet bewezen is

- De tekst is door één volwassene beoordeeld, de eigenaar zelf. Er is geen test met kinderen of ouders gedaan
  en er was geen onafhankelijke beoordelaar. Notion: "Geen representatief slagingspercentage; geen echte
  kinderen, onafhankelijke modelruns, geïllustreerde boeken, proefdrukken of verkoopvalidatie."
- De tekst is in één gesprek door één AI geschreven, zonder onafhankelijke tweede poging.
- Alle gebeurtenissen en gesprekken in de tekst zijn verzonnen.
