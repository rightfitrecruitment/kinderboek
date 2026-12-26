# Standaard V2: zo maken we elk boek

Stand: 26-12-2026. Goedgekeurd door de eigenaar op 26-12-2026.

> **Dit document gaat vóór.** Zegt `CLAUDE.md`, de opdracht, het ontwerp, een specificatie of een bestand in `docs/notion/` iets anders? Dan geldt dit document. Deel 12 noemt de oude regels die vervallen. Al het andere blijft gelden. De vaste grenzen veranderen nooit: geen betaalde aanroep zonder goedgekeurd budget, alleen verzonnen gezinnen, geen echte bestellingen of drukorders, en geen sleutels in de code.
>
> - ✅ **Besluit**: gekozen door de eigenaar op 26 december 2026
> - 🟡 **Akkoord, nog niet bewezen**: voorstel van de AI. De eigenaar gaf akkoord op 26 december 2026. Het geldt nu, en de testboeken moeten laten zien of het werkt
> - 📏 **Gemeten**: nagerekend op de platen, de teksten of de code
> - 📚 **Onderzoek**: met bron
>
> **Status: akkoord.** Alleen de teksten van Lucas (deel 9) en van Noah 5 tot en met 8 (deel 10) wachten nog op het oordeel van de eigenaar. De leesversie staat in Notion, pagina 10. Verandert er iets, dan op allebei de plekken.

## Deel 1 · In één minuut

| Onderdeel | Oordeel | Wat verandert er |
|---|---|---|
| Stijl | Goed | De nieuwste Noah-platen zijn de maatstaf voor elk boek |
| Boekvorm | Te los | Altijd 24 pagina’s van 21 × 21 cm, met 8 verhaalplaten |
| Kamers | Grootste bron van fouten | Een vast huis. De AI schildert alleen mensen en spullen |
| Vragenlijst | Sterk in feiten, te mager over wie het kind is | Versie 1.2 vraagt ook naar humor, eigen zinnetjes en wat helpt |
| Verhaal | Goede regels, nog geen vaste werkwijze | 5 routes, 6 vaste onderdelen, 3 ideeën, dan pas schrijven |
| Controle | Eén gat in de code | Geen oordeel betekent stop |

## Deel 2 · Stijl en vaste maten

### Stijl ✅

De Noah-platen van 19 en 20 december zijn de maatstaf. Pagina 1 is het voorbeeld voor een hele kamer. Pagina 3 is het voorbeeld voor dichterbij. Sophie in de keuken is geen stijlmaatstaf meer. Haar verhaal blijft wel gelden.

- Zachte, warme aquarel met fijne potloodlijnen. Matte verf.
- Natuurlijke verhoudingen. Blosjes. Levende, vrolijke gezichten.
- Crème papier. Links loopt de plaat zacht weg in het papier.
- Nooit: letters in beeld, een takje als versiering, glans op huid of haar, zware arcering, 3D-look of foto-look.

De stijl is gekozen. De losse Noah-platen zelf staan in `docs/notion/08-visual-framework.md` nog op ‘ter beoordeling’.

#### Vast stijlblok voor elke opdracht aan de beeld-AI (Engels) 🟡

```text
Soft, warm watercolour children's picture book illustration with fine coloured-pencil lines. Matte paint, visible paper grain, natural human proportions, rosy cheeks, lively and believable expressions. Warm daylight. Plain cream paper, colour #FDEBD4. The scene fades softly into empty cream paper on the left; the left 30 percent of the image stays completely empty. No text, no letters, no numbers, no signature, no decorative branches or borders. No glossy skin or hair, no heavy hatching, no 3D render look, no photographic look.
```

### Vaste maten 📏

Gemeten op de Noah-platen en omgerekend naar een boek van 21 × 21 cm.

| Wat | Vaste waarde |
|---|---|
| Papier | #FDEBD4 |
| Letter | Liberation Serif, kleur #452E1E |
| Gewone tekst | 21,4 pt |
| Harde woorden (BROEM!) en de eerste zin van het boek | 30 pt |
| Fluisterwoorden | 19 pt 🟡 |
| Linkermarge | 28 mm |
| Breedte van de tekst | 92 mm |
| Regels | 9,2 mm uit elkaar, 7,5 mm extra tussen alinea’s |
| Hoogte van de tekst | hooguit 165 mm, dat is ongeveer 48 woorden |
| Lege zone links | 30% van de dubbele pagina |
| Vouw in het midden | geen gezicht of hand tussen 46% en 54% 🟡 |
| Buitenrand | niets belangrijks binnen 10 mm 🟡 |

De code zet de tekst. De AI tekent nooit letters. Past een tekst niet? Dan wordt de tekst korter. De letters worden nooit kleiner.

### Het boek: vorm ✅, indeling 🟡

| Pagina | Wat |
|---|---|
| 1 | Titel |
| 2–3 | Opdracht en gezinsportret met de namen |
| 4–19 | 8 verhaalplaten over twee pagina’s, tekst links |
| 20–21 | Zoek mee: 5 dingen uit het boek |
| 22–23 | Samen praten, en een plek om te tekenen |
| 24 | Colofon |

Elke leeftijd krijgt 8 verhaalplaten. Alleen het aantal woorden verschilt. De AI maakt per boek 10 beelden: de kaft, het gezinsportret en 8 platen.

### Scherpte 📏

- De Noah-platen zijn 1774 × 887 pixels. In druk is dat ongeveer 105 ppi (beeldpunten per inch). De drukker vraagt minimaal 150. Ze zijn dus goed als stijlvoorbeeld, maar te klein om te drukken.
- OpenAI GPT Image 2.6 kan 3840 × 1920 pixels maken ([bron](https://developers.openai.com/api/docs/guides/image-generation)). Dat is ongeveer 226 ppi. Google komt na bijsnijden op ongeveer 324 ppi.
- 🟡 Maak met allebei dezelfde Noah-plaat. Kies er één en wissel daarna niet meer.
- De Noah-platen komen uit ChatGPT Images. In de code staat alleen Google gepland. OpenAI moet er dus bij.

## Deel 3 · Vaste kamers ✅

### Waarom dit zoveel scheelt 📏

In `docs/notion/08-visual-framework.md` staan 12 soorten beeldfouten uit de Noah-platen. Daarvan gaan er 8 over de kamer: bank, kast, deken, kleed of vloer. Eén gaat over de plek van de garage. Drie gaan over mensen. (Telling van de AI.)

### Zo werkt het

1. Elke kamer maken we één keer. Eerst in 3D, zodat elke kijkhoek klopt. Daarna schildert de AI hem één keer in onze stijl.
2. De eigenaar keurt elke kamerplaat goed. Daarna ligt die vast.
3. De code kiest een kamer en een kijkhoek uit de lijst. De AI verzint nooit een kamer.
4. De AI schildert alleen mensen en spullen, binnen een aangewezen vlak (het masker). Dat vlak is ruim genoeg voor hun schaduw.
5. De code plakt de goedgekeurde kamer terug, overal buiten dat vlak.
6. De code telt de veranderde pixels buiten het vlak. Is dat niet 0? Dan stop.

Stap 5 is echt nodig. Voor OpenAI is het masker een aanwijzing en geen harde grens ([bron](https://developers.openai.com/api/docs/guides/image-generation)).

### Het huis 🟡

| Kamer | Kijkhoeken | Stand |
|---|---|---|
| Woonkamer | hele kamer · bank van voren · kleed dichtbij. Ook avond | 3D-basis klaar voor de eerste twee. Schildertest open |
| Keuken | aanrecht · tafel | nog maken |
| Kinderkamer | hele kamer · bed dichtbij. Ook avond | nog maken |
| Gang met babykamer | deur open · vloer dichtbij | nog maken. Noah pagina 5 en 6 zijn het voorbeeld |
| Tuin | hele tuin · gras dichtbij | nog maken |
| Zonder kamer | alleen mensen op crème papier | geen kamer, dus ook geen kamerfout |

- Samen 11 kamerplaten en 2 avondversies.
- De verhalen van Sophie, Noah, Mila en Lucas passen hierin.
- Hooguit 2 kamers per boek. Hooguit 3 platen per boek zonder kamer.

### Persoonlijk zonder risico 🟡

Elke kamer krijgt vaste plekken: het lijstje op de kast, de speelgoedmand, een plank en de mand van het huisdier. Daar komen de eigen dingen van het kind. Denk aan een tekening, auto’s of de knuffel.

Elk gezin krijgt dus hetzelfde huis. Het eigen zit in de mensen, de spullen en het verhaal. Later kan er een tweede huis bij.

De oude regel ‘geen kopie van het interieur tussen verhalen’ vervalt dus voor de kamers. Voor het gezin, de hond en het verhaal blijft die regel gelden.

### De eerlijke grens

De kamer kan dan niet meer verspringen. Handen, gezichten en schaduwen kunnen nog steeds fout gaan. Daarvoor zijn de controles in deel 7.

#### Woonkamer: dit ligt vast (uit `docs/notion/08-visual-framework.md`)

- Saliegroene bank met twee zitkussens, tegen de dichte wand. Donkere houten poten.
- Lage houten kast met twee vakken, direct rechts tegen de bank. Het raam zit rechts van de kast.
- Op de kast, van links naar rechts: het lage blauwe boek met de haas, het hogere okergele lijstje met de beer, de stapeltoren.
- Stapeltoren van onder naar boven: rood, blauwgrijs, olijfgroen, geel, oranje, met een rode pen.
- Bovenste vak: twee groepen boeken. Onderste vak: links boeken, rechts de rechthoekige gevlochten mand.
- Crème kleed vóór de bank. De lange rand loopt gelijk met de bank. Tussen kleed en poten zit een strook kaal hout.
- De planken lopen van de wand naar de kijker.
- Ronde speelgoedmand rechts op het hout.
- Crème deken met fijne ruit. Kwastjes alleen aan de twee korte kanten.

## Deel 4 · Mensen en spullen

✅ Eerst de voorbeelden goedkeuren, dan pas de platen maken. 🟡 De regels daarbij:

1. Eerst het **gezinsportret**: iedereen van top tot teen, in de kleren van het boek. De knuffel en het huisdier staan erbij.
2. De ouder keurt het portret goed. Pas daarna maken we de 8 platen.
3. Dezelfde kleren in het hele boek. Alleen een pyjama mag erbij.
4. Hooguit 4 figuren op een plaat. De baby en het huisdier tellen mee. Een knuffel telt als spul.
5. Hooguit 4 verhaalspullen per boek, elk met een goedgekeurd voorbeeld. Een set telt als één, zoals de auto’s van Noah.
6. Eén simpele handeling per persoon.
7. De baby past bij de leeftijd. Een slapende baby ligt op de rug, in een slaapzak, in een leeg eigen bedje ([VeiligheidNL](https://www.veiligheid.nl/sites/default/files/2023-09/stappenplan_veilig_slapen.pdf)). Er ligt geen klein speelgoed binnen bereik.
8. Mislukt een plaat? Dan een nieuwe poging. Niet plakken en repareren. Na 3 pogingen kijkt een mens, of we kiezen een eenvoudiger houding.

## Deel 5 · Vragenlijst 1.2 🟡

### Is de huidige lijst genoeg?

Nee, nog niet. Versie 1.1 is sterk in feiten: wie hoort erbij, weet het kind het al, wat mag niet. Hij vertelt te weinig over wie het kind is.

📏 Dat zie je bij de 6 testgezinnen:

- Bij geen enkel gezin staat hoe de ouders eruitzien.
- Vijf gezinnen noemen een bijzonder moment. Bij vier staat niet met wie.
- Waar het kind om lacht, wat het vaak zegt en wat helpt: dat vragen we nu niet.

### Wat het verhaal nodig heeft

| Het verhaal heeft nodig | Nu (1.1) | Straks (1.2) |
|---|---|---|
| Iets wat het kind wil | moment mag leeg blijven | vraag 9 en 10, verplicht |
| Een rol voor de baby | goed | vraag 5, 6 en 14 |
| Een eigen idee van het kind | alleen interesses | vraag 10 en 13 |
| Een ouder die op de goede manier komt | niet gevraagd | vraag 15 |
| Een grap die bij dit kind past | niet gevraagd | vraag 11 en 12 |
| Iedereen herkenbaar in beeld | vrije tekst, mag leeg | vraag 3, 7 en 13, uit plaatjes kiezen |

### De vragen

**Scherm 1 · Jullie kind**

- **1.** Hoe noemen jullie je kind? *(verplicht)*
- **2.** Hoe oud is [naam]: 2, 3, 4 of 5? Schrijven we hij, zij, die, alleen de naam of iets anders? *(verplicht)*
- **3.** Hoe ziet [naam] eruit? Kies uit plaatjes: haarkleur, kapsel, huid, ogen, bril. ‘Kies maar voor ons’ mag ook. *(verplicht)*
- **4.** Wat draagt [naam] het liefst? *(mag leeg)*

**Scherm 2 · De baby**

- **5.** Is de baby er al? *(verplicht)*
	- Nee: in welke maand verwachten jullie de baby? Weet [naam] het al? Kies ‘ja’, ‘nee, dit boek mag het vertellen’ of ‘nee, wij vertellen het eerst zelf’. Gaat het boek over het wachten, of over de dagen rond de geboorte?
	- Ja: hoe oud is de baby?
- **6.** Broertje, zusje of nog een verrassing? *(verplicht)* Heeft de baby een naam die [naam] al mag weten? *(mag leeg)*

**Scherm 3 · Wie komen erin?**

- **7.** Kies hooguit 3 mensen en 1 huisdier. Hoe noemt [naam] hen? Hoe zien ze eruit? Vink aan wie zwanger is. *(verplicht)*
- **8.** Bij wie is [naam] als de baby wordt geboren? *(alleen bij een boek over de geboorte; ‘weten we nog niet’ mag)*

**Scherm 4 · Zo is [naam]**

- **9.** Vertel één klein moment dat echt bij [naam] past. Met wie is dat? *(verplicht)* Voorbeeld: ‘Elke avond wil hij nog één keer van de trap springen, in papa’s armen.’ Hulpknoppen: voorlezen, koken, stoeien, buiten spelen, in bad, naar bed.
- **10.** Wat doet [naam] het liefst? *(1 tot 3 dingen, verplicht)*
- **11.** Waar moet [naam] hard om lachen?
- **12.** Welk woord of zinnetje zegt [naam] vaak?
- **13.** Heeft [naam] een lievelingsknuffel? Hoe heet die, en hoe ziet die eruit? *(mag leeg)*

**Scherm 5 · [naam] en de baby**

- **14.** Wat zegt of doet [naam] over de baby? Schrijf het op zoals [naam] het zegt. Knoppen: blij, nieuwsgierig, spannend, boos, verdrietig, wisselt, merkt er niks van. Weet [naam] het nog niet? Dan vragen we wat de ouders verwachten.
- **15.** Wat vindt [naam] lastig, en wat helpt dan? Knoppen: op schoot, even alleen, een grapje, samen iets doen, de knuffel, een liedje. ‘Niks gemerkt’ mag.
- **16.** Wat hopen jullie van dit boek? Kies er één. ‘Gewoon plezier’ mag.

**Scherm 6 · Tot slot**

- **17.** Wat moet er zeker in? En wat juist niet? *(mag leeg)*
- **18.** Wat zetten we voorin? ‘Voor … van …’
- **19.** Klopt alles? De ouder leest het overzicht en geeft akkoord. *(verplicht)*

### Regels bij de vragenlijst

- **Minimum voor een verhaal:** antwoord 9, antwoord 10 en minstens één van 11, 12 of 14. Ontbreekt dat? Dan stelt het systeem één vriendelijke vraag terug.
- **Uiterlijk kies je uit plaatjes.** Dan krijgt de beeld-AI altijd dezelfde woorden. Nu is het vrije tekst, en dat geeft verschillen.
- **Privacy:** geen foto’s, geen achternamen, geen medische gegevens. Schrijft een ouder toch iets gevoeligs? Dan kijkt een mens mee.
- **Tweeling of een andere leeftijd:** een mens kijkt. Geen automatisch boek.
- **Vervalt:** lievelingskleur, lievelingseten, kennis over baby’s, een tweede doel en terugkijken op de eerste ontmoeting. Wat het kind verwacht, past nu in vraag 14.
- De lijst is ongeveer even lang als nu. Doel: 5 minuten. Dat is nog niet getest met ouders.

## Deel 6 · Verhaalsysteem V2 🟡

### Is het huidige systeem goed?

De regels zijn goed. We verzinnen niets over het gezin. Er is geen verplichte trots en geen les aan het eind. De themavervangingstest werkt ook goed.

Maar het is nog geen vaste werkwijze. Er is maar één verhaalidee. Nergens staat welke onderdelen er altijd in zitten. Er is geen route per babyfase. En niemand kijkt vooraf of de platen te schilderen zijn.

### Stap 1 · De code kiest de route

| Route | Wanneer | Waar het om draait |
|---|---|---|
| **Nieuws** | baby komt, kind weet het niet, boek mag het vertellen | een raadsel dat het kind zelf oplost |
| **Wachten** | baby komt, kind weet het | wat kan de baby nu al, en wat maak ik klaar? |
| **Rond de geboorte** | ouders kiezen dit | wie is er bij mij, en wat neem ik mee? |
| **Pas geboren** | baby is jonger dan 4 maanden | wachten is lastig, dus het kind vindt een eigen manier |
| **Baby doet mee** | baby is 4 maanden of ouder | de baby lacht, en het kind is de grappigste |

- Vertellen de ouders het eerst zelf? Dan is het de route Wachten.
- Voorbeelden: Noah en Lucas zijn Wachten. Mila is Rond de geboorte. Sophie is Pas geboren. Voor Nieuws en Baby doet mee is er nog geen verhaal.
- Baby nog niet geboren: een dikke buik komt alleen in beeld als ‘zwanger’ is aangevinkt. Het boek belooft geen dag en zegt niet hoe de baby wordt.
- Pas geboren: de baby slaapt, drinkt, huilt en kijkt. De baby speelt nog niet mee.
- Vanaf 4 maanden: de baby lacht en pakt iets vast. Laat een jeugdverpleegkundige dit lijstje één keer nakijken.
- Is de baby ouder dan 1 jaar? Dan kijkt een mens of dit boek nog past.

### Stap 2 · Deze 6 onderdelen zitten er altijd in

1. Het kind wil iets. Klein en echt.
2. De baby doet ertoe. Haal je de baby weg, dan klopt het verhaal niet meer.
3. Het kind verzint zelf iets.
4. Een ouder of verzorger komt zelf naar het kind toe. Het kind hoeft daar niets voor te doen.
5. Een grap die terugkomt, het liefst drie keer.
6. Een rustig slot zonder belofte.

De volgorde is vrij. Een verdrietig moment is niet verplicht. Is het kind vooral blij, dan wordt het een vrolijk boek. Dit is een verandering: in `docs/notion/07-editorial-framework.md` waren zulke onderdelen nog vrijwillig.

📏 Achteraf geteld hebben de goedgekeurde verhalen er 5 of 6 van. De afgekeurde Noah A en B hebben er 2 of 3. Dat is een kleine telling door één beoordelaar (de AI).

### Stap 3 · Eerst een verhaalkaart, dan pas schrijven

Het systeem vult één kaart in. Bij elke regel staat de bron: het nummer van de vraag, of ‘verzonnen’.

1. De route
2. Het echte moment van dit kind
3. Wat wil het kind vandaag?
4. Wat zit in de weg, en wat heeft de baby daarmee te maken?
5. Wat verzint het kind zelf?
6. Welke ouder komt, en hoe?
7. De grap, en de drie plekken waar hij terugkomt
8. Het laatste beeld en de laatste zin
9. Per bladzijde: kamer, kijkhoek, wie, welk ding, welke handeling en het haakje naar de volgende bladzijde

Hooguit 3 persoonlijke details krijgen een echte rol. De rest blijft weg of staat stil in beeld.

### Stap 4 · Drie ideeën, één verhaal

Het systeem maakt drie verhaalkaarten. Een aparte AI-lezer kiest de beste. Hij let op de grap, de rol van de baby en of de platen in de vaste kamers passen. Een idee dat te veel lijkt op een eerder boek valt af.

### Stap 5 · Schrijven

- Laat zien, leg niet uit. Hooguit één zin uitleg per bladzijde.
- Elke bladzijde volgt uit de vorige.
- Eindig de meeste bladzijden met een haakje: een vraag, een geluid of iets geks.
- Eén gevoel per bladzijde.
- De ouder vraagt, het kind raadt: ‘Wat zou de baby willen?’
- Meer grappige bladzijden dan moeilijke.
- Geen les aan het eind. Dus niet: ‘grote zus zijn is fijn’.
- Nooit beschamen. Nooit liefde als beloning. Geen belofte die een ouder niet kan waarmaken.
- Geen AI-taal: ‘krijgt een idee’, ‘voor altijd’, ‘vol liefde’, ‘het mooiste avontuur’.

**Zo moet het** (Noah, pagina 3):

| Eerst, 13 december | Nu, 19 december |
|---|---|
| ‘De baby is straks nog zo klein. Die moet veel slapen en drinken.’ | ‘Slapen,’ zegt mama. ‘En drinken. En…’ ‘WÈÈÈÈH!’ De deken op de bank wiebelt. |
| Mama legt het uit | Papa speelt de baby, en Noah ontdekt het zelf |

**Per leeftijd** (richtwaarden, afgeleid van de goedgekeurde teksten):

| Leeftijd | Woorden | Zinnen | Grappen |
|---|---|---|---|
| 2 jaar | 150–250 | tot 10 woorden, ‘nu’ en ‘straks’ | geluiden, iets verkeerd doen, gekke woorden |
| 3 jaar | 200–320 | tot 12 woorden | omdraaien, gekke regels |
| 4–5 jaar | 280–380 | tot 15 woorden | raadsels, woordgrappen |

### Stap 6 · Vijf controles op de tekst

1. **Code:** lengte, past het in het vak, verboden woorden, juiste namen.
2. **Feitenlezer:** leest mét de antwoorden. Is er iets verzonnen over het gezin? Staat er iets in wat niet mag?
3. **Verse lezer:** leest zónder de antwoorden. Waar gaat het over? Wat wil het kind? Waar lach je? Welke zin hapert? Wijst hij geen 3 lachplekken aan, dan gaat het verhaal terug.
4. **Themavervangingstest:** vervang de baby door een nieuwe hond. Klopt het verhaal dan nog? Dan is de baby alleen decor, en moet het terug.
5. **Hardop lezen:** een mens leest de eerste 50 boeken hardop voor.

Alleen zwakke bladzijden worden herschreven. Na 2 keer herschrijven kijkt een mens.

## Deel 7 · Controles: geen oordeel is stop ✅

| Poort | Wie kijkt | Stopt als |
|---|---|---|
| 1. Antwoorden | code | het minimum ontbreekt of antwoorden botsen |
| 2. Verhaal | code en 2 AI-lezers | één controle ‘nee’ of ‘weet niet’ zegt |
| 3. Gezinsportret | AI en de ouder | de ouder nog geen ja heeft gezegd |
| 4. Elke plaat | code en AI-kijker | één vraag hieronder ‘nee’ of ‘weet niet’ is |
| 5. Hele boek | AI, alle platen naast elkaar | iemand of iets er anders uitziet zonder reden |
| 6. Mens | de eigenaar | niet precies deze versie is goedgekeurd |
| 7. Drukbestand | code | maat, letters of scherpte niet kloppen |

📏 In de code zit nu één gat. Een plaat zónder oordeel wordt niet tegengehouden, en ‘Aanpassen’ geeft alleen een waarschuwing. Het hele boek vraagt gelukkig al wel om goedkeuring van een mens. Dit gat gaat dicht.

#### De vragen bij elke plaat 🟡

**De code kijkt**

1. Is de plaat 2 op 1 en groot genoeg voor druk?
2. Zijn er 0 pixels veranderd buiten het vlak?
3. Is de lege zone links echt leeg?
4. Staan er geen letters in beeld?
5. Heeft het papier de juiste kleur?
6. Horen tekst, kamer en voorbeelden bij de goedgekeurde versies?

**De AI-kijker kijkt** (twee keer los van elkaar, zonder te horen wat er is gerepareerd)

7. Staan precies de juiste mensen erop, en niemand extra?
8. Gezicht, haar, bril en kleren gelijk aan het gezinsportret?
9. Heeft iedereen twee armen en twee benen, en hooguit vijf vingers per hand? Hoort elk been bij een lijf?
10. Is het kind klein genoeg naast de ouder?
11. Doet het kind wat de tekst zegt?
12. Kijkt iedereen naar het juiste?
13. Juiste spullen, juist aantal, juiste kleur?
14. Klopt de buik of de baby met de route?
15. Is alles veilig, zoals het babybed en klein speelgoed?
16. Raken voeten, knieën en spullen de vloer? En zie je nergens een rand of naad?
17. Geen gezicht of hand in de vouw of bij de rand?
18. Klopt de plek van alles met de vorige plaat?

**Eerst de controleur testen 🟡.** Geef hem de afgekeurde Noah-platen en de afgekeurde Noah A en B. Vindt hij de bekende fouten niet? Dan vertrouwen we hem nog niet.

**Elke gevonden fout wordt een nieuwe vraag 🟡.** Vindt een mens een fout die de controle miste? Dan komt er een vraag bij in de lijst. Dat gaat nooit vanzelf: de eigenaar keurt de nieuwe lijst goed.

**De testreeks 🟡.** Eerst één boek: Noah. Dan alle 6 testgezinnen één keer. Dan alle 6 drie keer. We tellen elke fout. Grens: 0 ernstige fouten en hooguit 1 handmatige correctie per boek.

## Deel 8 · Wat het onderzoek zegt 📚

| Wat onderzoek laat zien | Wat wij doen |
|---|---|
| Kinderen reageren heel verschillend op een baby. Een crisis is niet de regel ([Volling 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3341504/), 30 studies) | Geen verdriet verzinnen. Het kind bepaalt de toon |
| Praatte moeder met de oudste over de baby? Dan gingen de kinderen vaker vriendelijk met elkaar om ([Howe & Ross 1990](https://doi.org/10.1037/0012-1649.26.1.160), 32 gezinnen). Dit is een verband, geen bewijs van oorzaak | Ouder en kind raden samen wat de baby wil |
| Jonge kinderen nemen meer mee uit een gewone wereld met echte mensen ([overzicht 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC5807901/)) | Geen pratende dieren. Een herkenbaar huis |
| Eén plaat tegelijk werkt beter dan twee (zelfde overzicht) | Eén scène per dubbele pagina |
| Samen praten over het boek helpt het meest (zelfde overzicht) | De pagina ‘Samen praten’ |
| Kinderen van 3 en 4 kozen vaker het boek dat vertelt waaróm iets gebeurt ([Shavlik 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7174774/), 48 kinderen, weetjesboeken) | Elke bladzijde volgt uit de vorige |
| Kinderen van 3 tot 5 snappen vooral gevoelens met een zichtbare oorzaak. Gemengde gevoelens komen later ([Fidalgo 2017](https://link.springer.com/article/10.1007/s10826-017-0956-5)) | Eén gevoel per bladzijde, met een zichtbare reden |
| Humor groeit mee. Rond 2 gekke woorden, rond 3 spelen met regels ([Bristol 2021](https://www.bristol.ac.uk/news/2021/november/humour-study.html), 671 kinderen tot 4 jaar) | Grappen per leeftijd |
| Kinderen van 3 deden een kalmeertrucje uit een boek niet duidelijk na ([Schoppmann 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10395841/)) | Geen trucje of lesje in het verhaal |
| Alleen de naam aanpassen hielp niet ([Kruse 2020](https://link.springer.com/article/10.1007/s10643-020-01069-x)) | Persoonlijk is: het verhaal zelf klopt bij dit kind |
| Onnodige details leiden af ([Eng 2020](https://doi.org/10.1038/s41539-020-00073-5), 60 kinderen) | Weinig spullen op een plaat |
| Herlezen helpt bij nieuwe woorden ([Horst 2011](https://www.frontiersin.org/articles/10.3389/fpsyg.2011.00017)) | Een zin die terugkomt, en ‘Zoek mee’ |

> **Eerlijk:** dit is een overzicht van onderzoek, geen rekenkundige meta-analyse. Veel studies zijn klein. Van de meeste is alleen de samenvatting gelezen. Geen enkele gevonden studie bewijst dat een persoonlijk boek jaloezie voorkomt. Beloof dat dus nooit in de webshop.

## Deel 9 · Proef met het nieuwe systeem: Lucas (3 jaar)

Drie jaar was nog nooit getest. Daarom is testgezin Lucas gebruikt. De code heeft de tekst gemeten: 231 woorden, langste zin 8 woorden, elke bladzijde past. De verboden zinnen komen er niet in voor. Dezelfde AI schreef en beoordeelde dit verhaal. Het is nog geen goedgekeurd verhaal: het oordeel van de eigenaar telt.

### Lees het verhaal: ‘Lucas zegt: ik ook!’

**1** BOEM!\
Lucas schopt de bal over het gras.\
Beer is de keeper. Beer houdt niets tegen.\
‘Doelpunt!’ juicht mami. ‘Poeh. Ik moet even zitten.’\
‘Ik ook!’ roept Lucas.

**2** Op de bank zit mama. Met haar grote buik.\
Lucas klimt erbij.\
Hij schuift naar links. Hij schuift naar rechts. Hij schuift er bijna af.\
‘Mama?’ vraagt hij. ‘Waar is je schoot?’

**3** ‘Mijn schoot is een beetje op,’ zegt mama. ‘Daar zit nu de baby.’\
Op?\
Lucas kijkt naar zijn eigen buik. Die is plat.\
Dan kijkt hij naar de bal.\
En naar zijn trui.

**4** ‘Kijk!’ roept Lucas. ‘Ik heb ook een dikke buik!’\
Mama kijkt. Mami kijkt.\
Mami pakt een kussen. Ze propt het onder haar trui.\
‘Ik ook!’ zegt mami.

**5** Drie dikke buiken willen op één bank.\
Schuif. Schuif. Duw.\
BOINK!\
Daar floept de bal onder Lucas’ trui uit.\
‘Hé!’ roept Lucas. ‘Mijn buik rolt weg!’

**6** Lucas pakt zijn bal van het kleed. Dan is hij even stil.\
‘Mama? Mag ik straks nog wel bij jou zitten?’\
‘Ja,’ zegt mama meteen.\
Ze schuift van de bank. Naast Lucas.\
Ze tilt haar arm op. ‘Wie past hier?’

**7** Lucas past. Precies.\
Beer past ook.\
En mami, als ze haar kussen weglegt.\
Lucas legt zijn hand op mama’s buik.\
Boink.\
‘Wat was dat?’

**8** ‘De baby,’ fluistert mama. ‘Wat zou die willen?’\
Dat weet Lucas wel.\
‘Voetballen!’\
Boink, doet de baby.\
‘Ik ook,’ fluistert Lucas.

### De verhaalkaart en de platen van Lucas

1. **Route:** Wachten.
2. **Echt moment:** Lucas vraagt vaak of hij ook nog bij mama mag zitten. (testgezin)
3. **Wat wil hij?** Bij mama op schoot.
4. **De baby:** mama’s schoot is ‘op’, want daar zit de baby.
5. **Zelf bedacht:** een eigen dikke buik, van een bal.
6. **De ouder:** mama schuift van de bank en tilt haar arm op.
7. **De grap:** ‘Ik ook!’ op 1, 4 en 8. En ‘boink’ op 5, 7 en 8.
8. **Het slot:** ‘Ik ook,’ fluistert Lucas. Geen belofte over later.

Verzonnen testantwoorden: mama is zwanger, Lucas zegt vaak ‘Ik ook!’, hij lacht als mami hem nadoet, dicht bij mama zitten helpt.

| Plaat | Kamer | Wat zie je |
|---|---|---|
| 1 | tuin, hele tuin | Lucas schiet. Beer zit scheef in het doel. Mami juicht |
| 2 | woonkamer, hele kamer | Mama zit op de bank. Lucas hangt half over de leuning |
| 3 | zonder kamer | Lucas tilt zijn trui op en kijkt naar zijn platte buik |
| 4 | woonkamer, bank van voren | Lucas met de bal onder zijn trui. Mami met het kussen |
| 5 | woonkamer, bank van voren | Drie dikke buiken tegen elkaar. De bal schiet weg |
| 6 | woonkamer, bank van voren | Mama zit op het kleed, naast Lucas. Haar arm is omhoog |
| 7 | zonder kamer | Lucas onder mama’s arm, hand op haar buik. Beer zit ertussen |
| 8 | zonder kamer | Lucas vlak bij mama’s buik. Hij grijnst |

Afgevallen ideeën: ‘De kleinste keeper’ leek te veel op Noah. In ‘Beer moet wachten’ was de baby alleen decor.

## Deel 10 · Noah: tekst vastgelegd en voorstel voor het slot

De tekst op de nieuwste platen stond nog nergens. Hij is anders dan de goedgekeurde versie C, en beter. Daarom staat hij nu hier. Noah had 6 verhaalplaten en heeft er 8 nodig. Het hele verhaal is pas goedgekeurd als de eigenaar ook 5 tot en met 8 heeft gelezen. Tot dan blijft versie C het goedgekeurde verhaal.

### Noah 1 tot en met 4: letterlijk van de platen 📏

**1** ‘Klaar voor de race?’\
Noah zet drie auto’s naast elkaar.\
Eén voor mama. Eén voor papa. Eén voor Noah.\
‘Drie, twee, één… BROEM!’\
Papa rijdt achteruit.\
‘Verkeerde kant, papa!’

**2** ‘Wacht!’ Noah rommelt in de mand.\
Tussen de blokken vindt hij een klein geel autootje.\
‘Eén voor de baby!’\
‘De baby kan straks nog niet racen,’ zegt mama.\
Noah kijkt op. ‘Wat dan wél?’

**3** ‘Slapen,’ zegt mama. ‘En drinken. En…’\
‘WÈÈÈÈH!’\
De deken op de bank wiebelt.\
Noah tilt een puntje op.\
‘Papa!’\
Wat een grote baby!

**4** ‘De baby kan straks ook naar jou luisteren,’ zegt mama.\
Noah rijdt het gele autootje over mama’s buik.\
‘Dag baby. Ik ben Noah. Mijn auto doet BROEM! En die van jou doet…’\
Noah fluistert zijn allerkleinste ‘broem’.

### Noah 5 tot en met 8: voorstel, wacht op oordeel

Pagina 5 en 6 passen bij de garageplaten van 20 december. Heeft de eigenaar daar al tekst voor? Dan gaat die voor. De motorgrap op 7 komt uit de afgekeurde Noah B. En Noah verzint de garage nu zelf. Dat was een verbeterpunt bij versie C. Samen heeft het boek nu 248 woorden, en elke bladzijde past.

**5** ‘Nu moet het gele autootje slapen,’ zegt Noah.\
Twee blokken. Een dak erop. Klaar is de garage!\
‘Ik eerst!’ roept papa.\
BONK!\
Papa’s auto zit klem.\
‘Te groot, papa!’

**6** Het gele autootje past precies.\
Noah legt er een doekje overheen.\
‘Slaap lekker, auto.’\
Dan legt hij zijn hand op mama’s buik.\
‘Slaap lekker, baby.’\
‘En Noah?’ vraagt mama.\
‘Noah is wakker!’

**7** RRRRRR!\
Wat is dát voor een motor?\
Noah sluipt naar de bank. Hij tilt een puntje van de deken op.\
Alweer papa!\
‘Ssst,’ zegt Noah. ‘De grote baby slaapt.’

**8** Noah zet de auto’s weer naast elkaar.\
Eén voor mama. Eén voor papa. Eén voor Noah.\
En het gele autootje? Dat slaapt in Noahs arm.\
‘Voor straks,’ fluistert hij.\
‘Broem,’ doet papa in zijn slaap.

Nieuwe platen: 7 is de woonkamer met de bank van voren. 8 is de hele woonkamer, met papa slapend op de bank.

## Deel 11 · Volgorde: wie doet wat

- [x] **De eigenaar:** akkoord op deze standaard (26 december).
- [x] **AI in de chat:** de standaard en de nieuwe startopdracht in de code zetten (26 december).
- [ ] **De eigenaar:** zet de code op GitHub op privé. Alle Notion-teksten staan daar nu ook in.
- [ ] **De eigenaar:** lees Lucas hardop voor en zeg waar het hapert. Kijk ook naar Noah 5 tot en met 8.
- [ ] **De eigenaar:** doe de schildertest op de pagina ‘Noahs woonkamer’. Stuur de twee platen terug.
- [ ] **AI in de chat:** de test nameten en de andere kamers in 3D maken.
- [ ] **Claude Code op de pc:** eerst ronde 5a (deze standaard verwerken). Dan ronde 5 en 6.
- [ ] **Eén echt boek:** Noah, met een budget dat de eigenaar goedkeurt.
- [ ] **Proefdruk** van dat boek.
- [ ] **Testreeks** met alle 6 testgezinnen.

Gebruik alleen de startopdracht uit deel 12. Met de oude startopdracht gaat Claude Code verder met de oude stijl en de oude vragenlijst.

## Deel 12 · Voor Claude Code

### Startopdracht voor Claude Code op de pc

Deze staat ook in `bouw/LEESMIJ.md`, deel A.

```text
Haal eerst de nieuwste versie van deze branch op. Lees daarna CLAUDE.md, docs/START-HIER.md, docs/STANDAARD-V2.md en bouw/LEESMIJ.md helemaal. Standaard V2 gaat vóór op oudere documenten waar ze verschillen.

Werk volgens deel B van bouw/LEESMIJ.md, in deze volgorde:
1. B2: zet deze pc klaar en draai alle tests.
2. Ronde 5a: verwerk Standaard V2 (deel 12 van dat document).
3. Ronde 5 en ronde 6.
4. Haal daarna de echte koppelingen (SV2) naar voren en maak één echt testboek: Noah. Doe dat pas als ik een budget heb goedgekeurd.
5. De rest van ronde 7, en ronde 8.

Houd de vaste werkwijze aan: bouwen, onafhankelijk laten controleren, pas dan samenvoegen. Commit en push zoals deel B dat voorschrijft. Vraag mij alleen iets als je sleutels, bestanden, geld of een productbeslissing van mij nodig hebt, of als het werk anders niet verder kan.
```

### Ronde 5a: eerst deze standaard verwerken

Dit komt vóór ronde 5. Elk onderdeel volgt de vaste werkwijze: bouwen, onafhankelijk controleren, pas dan samenvoegen.

1. **Standaarden.** Maak nieuwe versies van de standaarden die al in de code staan, plus `rooms` en `style_profile`. Wijzig nooit een bestaande versie. De andere nieuwe versies maakt hun eigen pakket in ronde 5. Vul de 6 testgezinnen aan met verzonnen antwoorden op de nieuwe vragen, als nieuwe versie.
2. **Opmaak.** Liberation Serif, drie vaste lettermaten, het nieuwe tekstvak en 24 pagina’s met portret, zoekpagina, praatpagina en tekenplek.
3. **Kamers.** Kamerplaten bewaren, een kamer en kijkhoek kiezen, terugplakken en de pixels tellen.
4. **Ontwerp en aanwijzingen.** Werk het ontwerp bij waar het afwijkt. Zet de V2-punten in de aanwijzingen van ronde 5 en ronde 6. Daarna is de nieuwe stand de basis voor de werkkopieën van ronde 5.

### Welke oude regels vervallen

Toegevoegd toen deze standaard in de code kwam. Het zijn geen nieuwe keuzes. De lijst laat zien welke oude regel door V2 vervalt, zodat niemand hoeft te gokken.

| Oude regel | Waar die staat | Wat nu geldt |
|---|---|---|
| Vragenlijst 1.1 is het contract | opdracht 3, `intake_contract@1.1` | vragenlijst 1.2. De oude versie blijft bewaard |
| EB Garamond, 20 pt, #503C2C, regelafstand 1,4 | opdracht 3, `MASTER_TYPOGRAPHY` | Liberation Serif, 21,4 pt, #452E1E, regelafstand 1,22 |
| Eén lettergrootte per boek | `CLAUDE.md`, `typeset.py`, `checks.py` | drie vaste maten: 21,4, 30 en 19 pt. Nog steeds nooit automatisch kleiner |
| Tekstvak 6–32% breed en 12–88% hoog | `MASTER_TEXT_ZONE` | 6,7–28,6% breed en 10,7–89,3% hoog. De rustige zone loopt tot 30% |
| Stijlmaster VIS-S01 en opmaakmaster VIS-L01 | `core/references.py`, `engine/context.py` | nieuwe sleutels VIS-S02 en VIS-L02 met de Noah-platen. Geef die nooit uit als S01 of L01 |
| Nano Banana is het eerste beeldmodel | opdracht 3 | Google en OpenAI maken dezelfde proefplaat. Daarna één vaste keuze |
| Alles gaat zonder mens tot de eindcontrole | opdracht 1 | één extra wachtmoment: de ouder keurt het gezinsportret. Bij testgezinnen doet de eigenaar dat |
| De engine schrijft geen tekst buiten het verhaal | `page_plan@0.1` | wel ‘Zoek mee’ en ‘Samen praten’, gemaakt uit het vastgelegde verhaal |
| 6 tot 10 verhaalplaten per boek | specificatie 02, deel 5 | altijd 8 |
| Eén verhaalidee | `story_concept@1.0` | drie ideeën, en een aparte lezer kiest |
| De themavervangingstest is een hulpmiddel | `docs/notion/07-editorial-framework.md`, specificatie 02 | het is een poort. Niet gehaald is terug |
| Elk project krijgt eigen locatiebeelden | opdracht 8 | vaste kamerplaten voor alle boeken. Alleen een mens geeft ze vrij |
| De camera verschilt van de platen ernaast | `test_camera_differs_from_neighbours` | dezelfde kijkhoek mag hooguit 3 platen achter elkaar, als de handeling steeds duidelijk anders is |
| Een persoonlijk paginaornament | specificatie 03, deel 3.5 | altijd `NONE` |

Dit blijft gelijk: hooguit 3 pogingen per plaat en 3 versies van een tekst. Een gevonden fout gaat als extra opdracht mee naar een nieuwe poging. Een afgekeurde plaat gaat nooit mee als voorbeeld. Geen betaalde aanroep zonder goedgekeurd budget.

### Let op bij het bouwen

- Kamerplaten passen nog niet in de opslag. De tabel `brand_masters` kent alleen de rollen stijl en opmaak. Dat vraagt waarschijnlijk een nieuwe migratie (0007). Dat is een besluit van de lead.
- De beeldvraag (`ImageRequest` in `services/types.py`) kent nog geen basisplaat en geen masker, en weigert een verhouding van 2 op 1. Dat moet erbij, voor de kamers en voor OpenAI.
- Het gezinsportret kan hetzelfde wachtpatroon gebruiken als beslissing O-26 in het ontwerp: wachten tot een mens besluit, zonder migratie.
- Bijna-dubbele platen (QA-NEW04): vergelijk alleen binnen het vlak. Anders lijkt elke plaat in dezelfde kamer dubbel.
- Koppel de 18 plaatvragen aan de bestaande codes VS01–VS10 en QA-NEW01–06. Maak geen tweede lijst ernaast.
- Levi heeft 4 gezinsleden. In vragenlijst 1.2 mogen er 3 in het boek. Leg vast welke.
- Zijn er nog geen geschilderde kamerplaten? Bouw dan met herkenbare proefbeelden.
- De teksten van Lucas en Noah in deel 9 en 10 zijn nog geen goedgekeurde manuscripten. Tot dan geldt Noah C.

### Wat er per pakket verandert

**Nieuwe versies van de standaarden**

| Bestand | Wie maakt het | Wat verandert |
|---|---|---|
| `intake_contract@1.2` | ronde 5a | vragenlijst 1.2 |
| `page_plan@0.2` | ronde 5a | de 24 pagina’s uit deel 2 |
| `reference_roles@0.2` | ronde 5a | kamerplaat als basis, gezinsportret, nieuwe masters |
| `pricing@0.2` | ronde 5a | de prijs van OpenAI, nagekeken bij de bron |
| `rooms@0.1` en `style_profile@0.1` | ronde 5a | nieuw: kamers, kijkhoeken, vlakken en vaste plekken, en het stijlblok uit deel 2 |
| `intake_rules@1.2` | E-IN | minimum voor een verhaal, de route, één vriendelijke vraag |
| `length_profiles@0.2` en `editorial@1.1` | E-STORY1 | 8 verhaalplaten, woorden per leeftijd, 6 onderdelen, 3 lachplekken, themavervangingstest als poort |
| `storyboard@0.2` en `prompt_template@2.0` | E-VIS1 | kamer en kijkhoek uit de lijst, hooguit 4 figuren en 4 spullen, de cameraregel, het nieuwe stijlblok |
| `visual_checks@1.2` | E-VQA | de 18 plaatvragen, gekoppeld aan de bestaande codes |

- Staat een oude versie alleen in het halve werk van ronde 5? Maak dan meteen de nieuwe versie, met het hogere nummer.
- De opmaak is geen standaardbestand. Zet de nieuwe maten in `taxonomy.py` naast de oude en verhoog `ENGINE_VERSION`. Bestaande boeken blijven gelijk.
- Voeg het lettertype Liberation Serif met zijn licentie toe aan `src/kinderboek/engine/fonts/`.

**Per pakket**

| Pakket | Wat erbij komt |
|---|---|
| E-IN | vragenlijst 1.2, minimum voor een verhaal, route kiezen |
| E-STORY1 | 8 verhaalplaten, lengte per leeftijd, hoogte van de tekst meten, verboden woorden |
| E-VIS1 | kamer en kijkhoek uit de lijst, nieuw stijlblok, hooguit 4 figuren en 4 spullen |
| E-VQA | pixeltest buiten het vlak, de 18 plaatvragen, ‘weet niet’ telt als nee |
| E-BRIEF | de verhaalkaart, met een bron per regel |
| E-STORY2 | drie ideeën, feitenlezer, verse lezer, themavervangingstest, hooguit 2 herzieningen |
| E-REF | eerst het gezinsportret, met goedkeuring van de ouder |
| E-ART | kamerplaat als basis, vlak, terugplakken, elke poging een nieuwe plaat |
| E-BOOK | 24 pagina’s, gezinsportret, zoekpagina, praatpagina, drie lettermaten |
| SV2 | OpenAI naast Google, zelfde proefplaat |
| T14 | de afgekeurde platen en teksten moeten afvallen, de goedgekeurde moeten slagen |

- `review_findings` in `src/kinderboek/core/books.py`: ‘geen oordeel’ en ‘Aanpassen’ worden een blokkade voor drukwerk.
- Kamer terugplakken: werk met bestanden zonder kwaliteitsverlies (PNG). Meng de rand zacht, binnen het vlak. Tel daarna pas de pixels buiten het vlak.
- Het halve werk van ronde 5 is gemaakt voor de oude stijl en vragenlijst 1.1. Toets het opnieuw.
- Nodig van de eigenaar: de 6 originele Noah-platen zonder tekst, en later de goedgekeurde kamerplaten.

### Antwoorden op de 23 open vragen in de specificaties 🟡

**Specificatie 02, deel 10.2 (verhaal)**

1. Goedkeuring achteraf is genoeg. Een mens keurt het hele boek goed, in precies die versie.
2. Drie versies in totaal: één eerste versie en hooguit twee herzieningen.
3. Ja, als richtwaarde. Voor 4–5 jaar wordt het 280–380 woorden, want er zijn altijd 8 verhaalplaten. Voor 3 jaar is 25–40 per plaat goed.
4. Nee, geen plaat zonder tekst.
5. Zie deel 2. De opdracht komt van de ouder. ‘Zoek mee’ en ‘Samen praten’ komen uit het goedgekeurde verhaal.
6. Ja. In Mila 4 komt: ‘Oei! Dan hebben we een véél grotere tas nodig!’
7. Nee. Alleen stijlkenmerken en korte stukjes ‘eerst’ en ‘nu’.
8. Ja, altijd een blokkade.
9. Ja, de soortnaam. Wil de ouder het merk toch? Dan beslist een mens.
10. Ja, met extra aandacht bij de eindcontrole.
11. Nieuwe teksten krijgen de gekrulde apostrof (auto’s), zoals op de Noah-platen. Oude teksten veranderen alleen als aparte herziening.
12. Uit in het verhaal. De vragen staan op ‘Samen praten’.

**Specificatie 01, deel 8.2 (vragenlijst)**

1. De ouder kiest nu zelf bij vraag 5. Blijft die leeg, dan navragen.
2. Ja, met één vriendelijke vraag.
3. Nee. Niet-verplichte vragen mogen leeg blijven.
4. Nee, alleen met het vinkje ‘zwanger’.
5. Een mens kijkt. Geen automatisch boek.
6. De ouder keurt het gezinsportret goed, vóór de 8 platen.
7. De naam gebruiken waar het kan.
8. Hooguit 3.
9. Dit moet geregeld zijn vóór de eerste echte bestelling. Tot die tijd alleen verzonnen gezinnen.
10. Versie 1.2 vraagt naar humor, zinnetjes en wat helpt. Schrijf in de webshop ‘past bij jullie kind’, niet ‘persoonlijkheid’.
11. De ouder kiest bij vraag 7. Wie daar niet staat, komt niet in beeld.

## Deel 13 · Nog niet bewezen

- Of een beeld-AI netjes in een vaste kamer schildert. De schildertest staat nog open.
- Of de koppeling van OpenAI dezelfde stijl geeft als ChatGPT Images.
- Of de AI-kijker de fouten echt ziet.
- Of ouders vragenlijst 1.2 in 5 minuten invullen.
- Of kinderen het leuk vinden.
- Wat één boek kost.
