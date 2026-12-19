# AFGEKEURD tekstprototype Noah A: 'Noah en het kleine sokje' (letterlijk)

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
| Titel | Noah en het kleine sokje (kop in Notion: 'Verhaal A — Noah en het kleine sokje') |
| Fictief kind | Noah, 2 jaar. De baby is op komst; of het een broertje of een zusje wordt, is onbekend. In de tekst komen voor: mama en papa. |
| Status in Notion | AFGEKEURD op 13-12-2026. De eigenaar: "Voorkeur: neither (geen van beide goed genoeg)." De AI-audit: "Afgekeurd voor deze propositie, niet noodzakelijk voor algemeen voorleesboek." (Editorial Review 02). |
| Label | Afgekeurd. Dit is een negatief voorbeeld. Gebruik deze tekst nooit als boektekst. |
| Datum | Geschreven en beoordeeld op 13-12-2026. |
| Opbouw | 6 verhaalspreads met 17, 28, 21, 25, 25 en 24 woorden; samen 140 woorden; gemiddeld 23,3 per spread. Deze telling is van deze specificatie, met de telregel van de Master. Notion geeft voor deze tekst geen telling. |
| Plaats in de schrijfproeven | Variant A van het tweede schrijfexperiment: "A krijgt modulaire functies (herkenning, introductie babyattribuut, speels probleem, zoektocht, grappige wending, verbinding)". |

## Bron

| Notion-pagina | Pagina-id | Plek op de pagina | Laatst bewerkt (UTC) |
| --- | --- | --- | --- |
| 07 — Editorial Framework \| V0.1 & eerste schrijfexperiment | `43511982eef48161a4ecde30d017f78c` | 'Schrijfexperiment 02 — Noah (13 december 2026)', kopje 'Verhaal A — Noah en het kleine sokje' | 2026-12-16T11:01:29.795Z |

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
- **Tekens in deze tekst.** Buiten gewone letters, cijfers en leestekens komen deze tekens voor: `‘` enkel aanhalingsteken openen (U+2018); `’` enkel aanhalingsteken sluiten (U+2019); letters met een accent: `é` (U+00E9). Er komt geen rechte apostrof (U+0027) voor. Er staan geen tabs, geen dubbele spaties en geen spaties aan het begin of eind van een alinea. Alle tekens staan in de samengestelde vorm (NFC).

## Bijzonderheden

- **Waarvoor dit bestand dient.** Een redactionele beoordelaar moet deze tekst afkeuren op het criterium samenhang en thematische functie. Het is dus een vast testgeval voor de beoordelaar, niet voor het boek. Zie de specificatie, hoofdstuk 4 en 9.
- **Lengte.** Met 140 woorden zit deze tekst onder het latere streefgebied voor 2 jaar (150–250 woorden). Notion keurde de tekst af om het thema, niet om de lengte. Dat het streefgebied later kwam, is een waarneming van deze specificatie.

## De tekst

### Spread 1

```txt
‘Brrrrroem!’

Noah rijdt met zijn auto over het kleed.

Langs de tafel. Onder de stoel.

Toet, toet!
```

17 woorden, 4 alinea's, 100 tekens. sha256: `4fcc4db6869c4c0326316ba2f1b2f8702de81c5f12a548c0093b66577254a803`

### Spread 2

```txt
Mama heeft twee piepkleine sokjes.

‘Kijk, Noah. Voor de baby die straks bij ons komt.’

Noah houdt een sokje bij zijn eigen voet.

Die is véél te klein!
```

28 woorden, 4 alinea's, 153 tekens. sha256: `2f05d805d767b2e4659aa2efc785b9e66c2bba3c779ec0104fb39922d7c5a174`

### Spread 3

```txt
Noah legt een sokje op zijn auto.

‘Brrrrroem! Daar gaat-ie!’

Langs de tafel. Onder de stoel.

Oeps!

Het sokje valt eraf.
```

21 woorden, 5 alinea's, 123 tekens. sha256: `e4485aadc16a276ca5a94e8e9f9b49224ba37078769cda32d69b90a9e01a569e`

### Spread 4

```txt
Waar is het sokje?

Noah kijkt onder de stoel.

Papa kijkt onder de tafel.

Mama wijst naar de auto.

Daar zit het! Aan een wieltje.
```

25 woorden, 5 alinea's, 132 tekens. sha256: `e2b312b18c4e92dcba9c02ceba3163f3063a6aa165345ecd24736cefde55406d`

### Spread 5

```txt
Noah brengt het sokje terug.

Papa pakt een grote sok.

‘Kan deze ook mee?’

De sok hangt helemaal over de auto.

Weg auto!

Noah lacht.
```

25 woorden, 6 alinea's, 136 tekens. sha256: `9ea2418bed1556064f6e3a4010adf67746cc7f7feaed252d38d77d0163893adb`

### Spread 6

```txt
Mama legt de kleine sokjes bij elkaar.

Noah kruipt bij haar op schoot.

Papa laat de auto over zijn knie rijden.

Brrrrroem!

Toet, toet!
```

24 woorden, 5 alinea's, 138 tekens. sha256: `b69ace4e4b94397b6454ca289b74648e2f555c9682d5769788af3c8de4a3d52b`

## Controlegetallen

| Spread | Woorden | Alinea's | Tekens | sha256 |
| --- | --- | --- | --- | --- |
| 1 | 17 | 4 | 100 | `4fcc4db6869c4c0326316ba2f1b2f8702de81c5f12a548c0093b66577254a803` |
| 2 | 28 | 4 | 153 | `2f05d805d767b2e4659aa2efc785b9e66c2bba3c779ec0104fb39922d7c5a174` |
| 3 | 21 | 5 | 123 | `e4485aadc16a276ca5a94e8e9f9b49224ba37078769cda32d69b90a9e01a569e` |
| 4 | 25 | 5 | 132 | `e2b312b18c4e92dcba9c02ceba3163f3063a6aa165345ecd24736cefde55406d` |
| 5 | 25 | 6 | 136 | `9ea2418bed1556064f6e3a4010adf67746cc7f7feaed252d38d77d0163893adb` |
| 6 | 24 | 5 | 138 | `b69ace4e4b94397b6454ca289b74648e2f555c9682d5769788af3c8de4a3d52b` |
| Hele manuscript | 140 | 29 | 797 | `0732bcf51c10110b6dacda8e7f1a0b4294caedaa08ed0c0c82b4514e7a3582b2` |

## Wat Notion over deze tekst zegt

- Oordeel van de eigenaar: "Verhaal A draait vrijwel volledig om sokken en heeft geen leuk narratief." En over beide teksten: "Het babythema komt bijna niet terug, bij B helemaal niet".
- De AI-audit over de plot: "Wel een mini-plot (sok valt/vermist/gevonden), maar zoektocht weinig relevant voor gezinsuitbreiding."
- De AI-audit over het thema: "Baby expliciet genoemd in spread 2; babysokje verbindt oppervlakkig, slot keert niet inhoudelijk terug naar komst baby."
- Notion gebruikt deze tekst als slecht voorbeeld bij de themavervangingstest: "Negatief voorbeeld: babysok vervangen door speelgoeddoekje in A, vrijwel zelfde zoektocht." (Editorial Review 02, 'Foutoorzaak en kandidaatoplossing').
- Wat wel goed was: "Korte zinnen, herhaling, geluiden; geen bewijs van werkelijke aandacht bij tweejarigen."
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
