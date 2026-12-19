# Manuscript Sophie B: 'Sophies kleine dierentuin' (letterlijk)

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
| Titel | Sophies kleine dierentuin (kop in Notion: 'Verhaal B — Sophies kleine dierentuin') |
| Fictief kind | Sophie, 5 jaar. Haar zusje is al geboren. In de tekst komen voor: mama, papa, het zusje (de baby) en hond Bo. |
| Status in Notion | Voorlopig geaccepteerd als tekstprototype op 13-12-2026: "Vier voorlopig geaccepteerd (Sophie A/B, Noah C, Mila), twee afgekeurd (Noah A/B)." (Editorial Framework V1.0, 'Status en bewijsgrenzen'). De Master noemt deze tekst niet: het is geen aangewezen bronmanuscript voor een voorbeeldboek. |
| Label | VOORLOPIG. Eén volwassen beoordelaar, geen test met kinderen. |
| Datum | Geschreven en beoordeeld op 13-12-2026. |
| Opbouw | 8 verhaalspreads met 38, 34, 37, 34, 41, 42, 33 en 42 woorden; samen 301 woorden; gemiddeld 37,6 per spread. Deze telling is van deze specificatie, met de telregel van de Master. Notion geeft voor deze tekst geen telling. |
| Plaats in de schrijfproeven | Variant B van het eerste schrijfexperiment: "B met modulaire functies (herkenbare verandering → wens/actie → klein obstakel → creatieve oplossing → gedeelde ervaring → verbinding)". |

## Bron

| Notion-pagina | Pagina-id | Plek op de pagina | Laatst bewerkt (UTC) |
| --- | --- | --- | --- |
| 07 — Editorial Framework \| V0.1 & eerste schrijfexperiment | `43511982eef48161a4ecde30d017f78c` | '3.2 — Eerste schrijfexperiment: Sophie', kopje 'Verhaal B — Sophies kleine dierentuin' | 2026-12-16T11:01:29.795Z |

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

## Bijzonderheden

- **Vet in Notion.** In spread 3 staat de vierde alinea in Notion vet. Het is de tekst op het bordje dat Sophie maakt: `Pas op: wilde hond!`. In het codeblok hieronder staat die tekst zonder opmaak. Notion zegt nergens of die nadruk in het gedrukte boek moet komen. Zie de specificatie, hoofdstuk 10.

## De tekst

### Spread 1

```txt
‘Mama, kom je?’

Sophie heeft haar pyjama al aan.

Maar haar zusje huilt en mama wiegt haar heen en weer.

Sophie zucht.

‘De baby mag altijd bij jou.’

Papa gaat naast Sophie zitten.

‘Je mist mama vanavond, hè?’
```

38 woorden, 7 alinea's, 213 tekens. sha256: `3e269e896cfe4ad0e5862246d906aaf9f462b8e55ea83ee3f44f99fba45e6d56`

### Spread 2

```txt
De volgende ochtend zit Sophie aan tafel met haar kleurpotloden.

Ze tekent een giraffe.

Dan een olifant.

En natuurlijk Bo.

Opeens weet Sophie het.

Ze gaat een dierentuin maken. Een echte, in de woonkamer!
```

34 woorden, 6 alinea's, 209 tekens. sha256: `f9e1c7ffc7e394a686554b4f4fc67484a78cd7826f20ffb8a32e35554bbad763`

### Spread 3

```txt
De giraffe hangt tegen de kast.

De olifant krijgt een plekje bij de bank.

Voor Bo maakt Sophie een bordje.

Pas op: wilde hond!

Bo ligt languit op het kleed.

Hij ziet er helemaal niet wild uit.
```

37 woorden, 6 alinea's, 197 tekens. sha256: `bfc801664b0d78916f00bd29338e806533f3788fb93a16a7fbe48b48f9371df5`

### Spread 4

```txt
‘Welkom in mijn dierentuin!’ roept Sophie.

Papa krijgt het eerste kaartje.

‘En mama krijgt deze.’

Maar mama zit met de baby op de bank.

Sophie houdt het kaartje stevig vast.

‘Jij komt toch ook?’
```

34 woorden, 6 alinea's, 199 tekens. sha256: `12dfe0c12e0bfe473b8f990fc24eae8335e3b89faa793f0f210e1ce30a8e6b20`

### Spread 5

```txt
‘Graag,’ zegt mama. ‘Ik kan nu even niet opstaan.’

Sophie kijkt naar de giraffe.

Dan naar de olifant.

‘Wacht eens!’

Ze haalt de giraffe van de kast.

Als mama niet naar de dierentuin kan komen, komt de dierentuin toch naar mama?
```

41 woorden, 6 alinea's, 232 tekens. sha256: `26806a0bb1fd7529dc821f7a47961367f4f0112d9aeef9c13aaf93bf6fb79098`

### Spread 6

```txt
‘Dit is de giraffe,’ vertelt Sophie.

‘En die daar heeft een hele lange slurf.’

Mama maakt een slurf van haar arm.

‘Toet!’

De baby beweegt met haar kleine handjes.

Bo komt ook kijken.

‘Kijk uit!’ roept Sophie. ‘De wilde hond is ontsnapt!’
```

42 woorden, 7 alinea's, 243 tekens. sha256: `b1159c9e6a6b79ee9a9579d5b0954ff61dc74b7d85cd256bc77e7b4d0772924f`

### Spread 7

```txt
Papa brengt een stapel pannenkoeken.

De dierentuin krijgt zelfs een restaurant.

Mama kijkt naar Sophies tekeningen.

‘Welke vind jij het mooist?’

Sophie wijst naar de olifant.

Samen bedenken ze een naam.

Meneer Toeter.
```

33 woorden, 7 alinea's, 223 tekens. sha256: `57e3be2417eaa6f1b9cf253c4d605dad02a23ac4ab22d80fc174829fd3b409e5`

### Spread 8

```txt
Die avond komt Sophie mama en haar zusje welterusten zeggen.

Mama steekt haar vrije arm uit.

Sophie kruipt tegen haar aan.

‘Morgen is mijn dierentuin weer open.’

‘Dan wil ik graag een kaartje,’ zegt mama.

Sophie glimlacht.

‘Voor jou is het gratis.’
```

42 woorden, 7 alinea's, 254 tekens. sha256: `bb57848c38751157b32b68828ca42ed726d4139b17a8d68da4cd1e62aa053c25`

## Controlegetallen

| Spread | Woorden | Alinea's | Tekens | sha256 |
| --- | --- | --- | --- | --- |
| 1 | 38 | 7 | 213 | `3e269e896cfe4ad0e5862246d906aaf9f462b8e55ea83ee3f44f99fba45e6d56` |
| 2 | 34 | 6 | 209 | `f9e1c7ffc7e394a686554b4f4fc67484a78cd7826f20ffb8a32e35554bbad763` |
| 3 | 37 | 6 | 197 | `bfc801664b0d78916f00bd29338e806533f3788fb93a16a7fbe48b48f9371df5` |
| 4 | 34 | 6 | 199 | `12dfe0c12e0bfe473b8f990fc24eae8335e3b89faa793f0f210e1ce30a8e6b20` |
| 5 | 41 | 6 | 232 | `26806a0bb1fd7529dc821f7a47961367f4f0112d9aeef9c13aaf93bf6fb79098` |
| 6 | 42 | 7 | 243 | `b1159c9e6a6b79ee9a9579d5b0954ff61dc74b7d85cd256bc77e7b4d0772924f` |
| 7 | 33 | 7 | 223 | `57e3be2417eaa6f1b9cf253c4d605dad02a23ac4ab22d80fc174829fd3b409e5` |
| 8 | 42 | 7 | 254 | `bb57848c38751157b32b68828ca42ed726d4139b17a8d68da4cd1e62aa053c25` |
| Hele manuscript | 301 | 52 | 1791 | `d0a444a44a7c6c05a2ac08d6589ce7b252f0a44e8bdaed75f29e84e56b03af51` |

## Wat Notion over deze tekst zegt

- Oordeel van de eigenaar (Editorial Review 01): "Voorkeur: both (beide ongeveer even goed)." Dat gaat over de varianten A en B samen.
- Sterk volgens de AI-kritiek: "Sophie maakt dierentuin en wil mama als bezoeker; mama kan niet opstaan; dierentuin naar mama is een duidelijke wending die uit Sophies doel voortkomt."
- Aandachtspunt: "Risico: Sophie moet in de centrale wending zélf naar mama toe om contact te krijgen." Notion zegt erbij: "Dit is geen daadwerkelijke beschaming of liefde als beloning in de huidige tekst; wel aandachtspunt voor revisie, laat volwassene ook initiatief tonen."
- Over het bordje in spread 3: "Bordje 'Pas op: wilde hond!' is creatieve scène, geen claim over echte lees-/schrijfvaardigheid van Sophie".
- Over een zin in spread 6: "'En die daar heeft een hele lange slurf' kan zonder illustratie onduidelijk verwijzen; beeld kan dit oplossen."
- Over het slot: "Gratis kaartje is een kernachtige grap die het dierentuinmotief afrondt; fysiek warm slot, maar minder expliciete terugkeer naar oorspronkelijke bedtijdverandering."
- Notion gebruikt deze tekst als goed voorbeeld bij de themavervangingstest: "Positieve tegenhanger: Sophie brengt haar dierentuin naar mama omdat mama voor baby zorgt; de specifieke verandering beïnvloedt de actie." (Editorial Review 02, 'Foutoorzaak en kandidaatoplossing').

## Voorgestelde wijzigingen die niet zijn uitgevoerd

De tekst hierboven is de oorspronkelijke tekst. Notion noemt wel voorstellen voor een wijziging. Die horen
niet bij dit manuscript. Een wijziging vraagt een nieuwe versie van het manuscript.

- Spread 5. Notion noemt een mogelijke kleine wijziging waarin mama zelf het initiatief neemt: "Mogelijke kleine revisie B spread 5: mama zegt bijvoorbeeld 'Ik wil je dierentuin heel graag zien. Zullen we hem hier maken?' of nodigt Sophie uit, waarna Sophie haar eigen idee uitwerkt; geen verplichting om het verhaal zo te herschrijven." Dit is niet doorgevoerd: "Originele versies behouden als testdata. Geen feitelijke herziening of nieuwe harde regel doorgevoerd." (Editorial Review 01, 'Regelonderzoek en revisievoorstellen').

## Wat niet bewezen is

- De tekst is door één volwassene beoordeeld, de eigenaar zelf. Er is geen test met kinderen of ouders gedaan
  en er was geen onafhankelijke beoordelaar. Notion: "Geen representatief slagingspercentage; geen echte
  kinderen, onafhankelijke modelruns, geïllustreerde boeken, proefdrukken of verkoopvalidatie."
- De tekst is in één gesprek door één AI geschreven, zonder onafhankelijke tweede poging.
- Alle gebeurtenissen en gesprekken in de tekst zijn verzonnen.
