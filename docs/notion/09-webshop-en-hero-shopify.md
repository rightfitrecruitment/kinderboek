# 09 — Webshop & Hero | Shopify-implementatie Dear Chapter

> Letterlijke export uit Notion. Bron: https://app.notion.com/p/43711982eef4812b8122f0d52e76df0a · laatst bewerkt in Notion: 2026-12-23T11:19:47.623Z · geëxporteerd: 2026-12-25.
> Notion was de bron tot deze export; dit bestand is niet inhoudelijk bewerkt.

> 📌 Lees dit eerst als je iets aan de webshop of de hero wilt wijzigen. Stand: 2026-12-19. Begin bij sectie 0: die beschrijft de huidige stand en gaat voor als een oudere sectie iets anders zegt. De stijlregels staan ook in het thema zelf, in `DESIGN.md`.

## Update 23 december 2026: de geschilderde wereld (live, achter het wachtwoord)

Deze update gaat voor op de oudere stukken hieronder waar ze verschillen.

- **Eén landschap, één dag.** Ochtend (hero met huisje), groene weide, middagheuvels, nacht, en hetzelfde huisje met licht aan. De avond loopt door in de footer. Alle achtergronden zijn eigen schilderwerk in gouachestijl. De boekillustraties zijn niet aangeraakt.
- **Nieuwe sectie "Het begin"** (`sections/dc-beginning.liquid`). Een ouder typt een voornaam, kiest wat het kind leuk vindt en leest een titel en eerste zinnen. De naam wordt niet bewaard of verstuurd. De vijf teksten zijn voorbeeldteksten van Claude, nog niet goedgekeurd door Tobias, en aan te passen als blokken in de thema-editor.
- **Lettertype.** Grote koppen gebruiken de lichtere snit (400) van Fraunces uit Shopify zelf. Eigen lettertypebestanden kunnen niet bij Bestanden op een proefaccount.
- **Productlijst uitgezet, niet verwijderd.** Er stonden alleen voorbeeld-T-shirts. Weer aanzetten zodra er echte producten zijn.
- **Balk bovenaan en footer** zijn in het Nederlands gezet en hebben de kleuren van de stijl.
- **Bestanden in Shopify:** dc-hero-ochtend.jpg, dc-hero-ochtend-mobiel.jpg, dc-weide-doek.jpg, dc-weide-bloemen.webp, dc-scheur-weide.webp, dc-middag-lucht.jpg, dc-middag-heuvels.webp, dc-scheur-middag.webp, dc-avond-doek.jpg, dc-avond-lucht.jpg, dc-avond-heuvels.webp, dc-ballon.webp.
- **Nog open:** twee extra Noah-pagina's, echte producten, toestemming van Sophies ouders, winkelnaam "My Store 3".

## Update 19 december 2026, avond: de geschilderde tuin (live, achter het wachtwoord)

- Nieuw in het thema: `sections/dc-howto.liquid` ("Van verhaal tot boek") en `sections/dc-evening.liquid` ("Avond"), plus een tuinlaag in `sections/dc-story.liquid` (instellingen onder "Tuin").
- Volgorde van de homepage: hero, verhaal en voorbeeldboek, Van verhaal tot boek, producten, Avond.
- 26 plaatjes staan in Shopify Files, allemaal met een naam die begint met `dc-`: luchten, weides, planten, vlinders, ballon, maan, sterren, kaartverf, penseelstreek en de impressiefoto van Sophie. Elk plaatje is een afbeeldingskiezer in zijn sectie, dus vervangen kan in de thema-editor.
- De planten en luchten zijn zelf geschilderd (in code). Alleen het takje op de tekstpagina komt uit het boek van Noah.
- Regels staan in [DESIGN.md](http://DESIGN.md) onder "Ornaments": versiering alleen aan randen en hoeken, nooit achter tekst of knoppen. In elke weide blijft het midden laag, zodat de knop vrij staat.
- Gecontroleerd: een pixeltest in het voorbeeld (niets raakt tekst of knoppen) en Shopify-screenshots op telefoon en computer.
- Nog open: schriftelijke toestemming van de ouders van Sophie voor de impressiefoto, de demoproducten in het productblok, en de aankondigingsbalk.
- Overgang verbeterd: het groene landschap scheurt nu direct open naar de lucht van "Van verhaal tot boek", zonder witte strook. Nieuwe achtergronden: `dc-landschap-desktop-v2.jpg`, `dc-landschap-mobiel-v2.jpg`, `dc-sky-desk-v2.jpg` en `dc-sky-mob-v2.jpg`. Alle weides staan nu boven de scheurrand, op een percentage van de hoogte.
- Voorbeeldboek van Noah gevuld met de vier definitieve pagina's uit "Noah en de kleinste coureur" (`dc-noah-1.jpg` tot en met `dc-noah-4.jpg`, 2400 x 1200), elk met een beschrijving voor schermlezers. Er komen nog twee pagina's bij.
- Let op voor de drukker: op pagina 2 valt mama's wang en oor in de middenvouw.

## 0. Huidige stand (19 december 2026): richting 'Klei en inkt'

- Op 2026-12-19 koos Tobias richting 1, 'Klei en inkt', uit drie voorbeelden (de andere twee waren 'Avondlicht' en 'Uitgeverij'). Aanleiding: logo, koppen, tekst en knop waren allemaal hetzelfde groen. Daardoor viel niets op en had de pagina geen duidelijke volgorde.
- Het thema Horizon is live gezet. De winkel staat nog achter een wachtwoord.
- De stijlregels staan nu in het thema zelf, in `DESIGN.md`: kleuren, letters, knoppen, onderdelen, do's en don'ts. Wie kleur, letters of knoppen wijzigt, werkt dat bestand ook bij.

| Rol | Kleur | Waar ingesteld |
| --- | --- | --- |
| Tekst (inkt) | #2B2724 | Thema-instellingen, Kleuren (voorgrond). Hero en sectie 2: 'Tekstkleur'. Doorzichtige header: `text_color_transparent_home` |
| Lopende tekst (warm grijs) | #5A534D | Hero: tekstblok `intro`. Sectie 2: 'Kleur van de lopende tekst'. Niet op het groene landschap gebruiken (te weinig contrast) |
| Knoppen (klei) | #A9502F met tekst #FBF8F2 | Thema-instellingen, Knoppen (primaire knop). De hero-knop is nu een gewone primaire knop. Sectie 2 volgt de winkelknop zolang 'Knopkleur' leeg is |
| Accent in de hero-kop | klei | Alleen 'nieuw hoofdstuk'. Hero-instelling 'Accentkleur in de kop' (leeg = knopkleur) |
| Logo | #33483E (groen, blijft) | `snippets/dear-chapter-logo.liquid`, vaste kleur |
| Kaft van het voorbeeldboek | #33483E | Sectie 2: 'Kleur van de kaft van het boek' |
| Lijnen en randen | #E2DCD2 | Palet, color2 |

- **Letters:** Fraunces voor koppen en DM Sans voor tekst, knoppen en prijzen gelden nu voor de hele winkel (header, winkelwagen, footer), niet meer alleen voor de hero en sectie 2. Knoppen zijn overal pilvormig.
- **Hero op telefoon:** de kop is groter (ongeveer 33 px op 390 breed), het boek loopt over de volle breedte, de knop is even breed als de pagina (56 px hoog) en staat onderaan het eerste scherm, met de prijs eronder in inkt. Het eerste scherm is 100svh hoog: de zichtbare hoogte met de werkbalken van de browser. Is de inhoud hoger (kleine telefoons), dan staat de knop direct onder het boek.
- **Getest:** in een proefopstelling op 375 x 667, 390 x 844 en 430 x 932, en in Shopify op telefoon, desktop en de winkelwagen. De voorvertoning van Shopify heeft een lage schermhoogte; daar staat de knop direct onder het boek.
- **Onderbouwing:** bij snelle keuzes weegt wat opvalt zwaarder dan wat iemand het liefst wil (Milosavljevic e.a., 2012, Journal of Consumer Psychology). Daarom is de knop het enige vlak in klei. Bijna de helft van de mensen bedient de telefoon met één hand (Hoober, 2013), dus de knop staat onderaan. WCAG 2.2 vraagt 4,5:1 contrast voor tekst en 3:1 voor knoppen; crème op klei haalt 5,1:1. Er is geen bewijs dat één knopkleur altijd wint. Alleen een A/B-test laat zien wat het meest verkoopt.
- **Sectie 2 (sinds 17 december):** een geschilderd landschap als achtergrond (bovenkleur #ABBAA8, gelijk aan de overloop van de hero), foto en tekst samen in één open boek, daaronder het voorbeeldboek van Noah met een notitie per spread ('Gek op speelgoedauto’s') en een pijl, en de knop 'Maak jullie boek' onder het boek. Bestanden in Shopify: `dear-chapter-landschap-desktop.jpg`, `dear-chapter-landschap-mobiel.jpg`, `noah-spread-1_1.jpg` en `noah-voorlezen-v2.jpg` (de voorleesfoto, gerepareerd op 19 december).

### Nog open (19 december)

- [ ] Aankondigingsbalk 'Welcome to our store' vervangen door een echte boodschap, of weghalen
- [ ] De standaardteksten van de winkel staan in het Engels (bijvoorbeeld 'Your cart is empty'); naar Nederlands zetten
- [ ] De productlijst onder sectie 2 toont voorbeeldproducten; er zijn nog geen echte producten
- [ ] Spreads 2 tot 4 van Noah aanleveren, met per spread het persoonlijke detail
- [ ] Productpagina en collectiepagina ontwerpen in dezelfde stijl
- [ ] Schriftelijke toestemming van de ouders van Sophie (geldt nog steeds)

## 1. Stand in het kort

- Merk: **Dear Chapter**. Het goedgekeurde logo (boekicoon en ster) mag niet worden aangepast. Sinds 15 december (18:45) staat het logo in de header. Tobias stuurde een afbeelding die rechts en onder was afgesneden en gaf toestemming het logo opnieuw te maken. De eerste natekening (Fraunces, breed boek boven het hele woord) vond Tobias afschuwelijk en te breed. Stand sinds 18:55: woordmerk 'dear chapter.' op één regel in EB Garamond medium (Forest Ink), met een klein open boek en een ster in brons (#6B4F2A, pagina's crème) precies boven het steeltje van de h, symmetrisch. Zo past het in de menubalk en staat het woord op dezelfde hoogte als het menu. Tobias kreeg vier lettertypes te zien (1 Cormorant Garamond, 2 Instrument Serif, 3 Playfair Display, 4 EB Garamond); hij koos nummer 4, EB Garamond, en dat staat er nu in. Het is een natekening, niet het originele bestand.
- De hero op de homepage is gebouwd als eigen sectie in het thema. Tekst en knop zijn echte elementen, los van de afbeeldingen.
- De wijzigingen zijn **opgeslagen maar nog niet live** (thema wacht op publiceren).
- De **afbeeldingen staan nog niet in Shopify**. Tobias moet ze zelf uploaden via Content > Bestanden. Tot die tijd toont de hero een egaal verloop.
- Er zijn twee versies: **A** (staand boek, keuze van Tobias) en **B** (open boek, als vergelijking). Nog niet beslist welke live gaat.
- Versie B is op 15 december (middag) opnieuw gemaakt: het boek is nu een echt 3D-model, met een ronde foto van Sophie, een pijl naar het getekende meisje en twee korte teksten met een pijltje ('Houdt van tijgers', 'Wordt grote zus'). Zie 5b.
- 15 december (avond): op telefoon staan knop en prijs nu **onder het boek**. Kop en tekst zijn daar kleiner, zodat de knop op het eerste scherm past. In Shopify is versie B nu ingesteld; alleen de afbeeldingen ontbreken nog.
- 15 december (avond, later): Tobias gaf een **nieuwe kop en subtekst** op (zie 4) en de **opbouw op telefoon is rustiger** gemaakt (zie 5c). Beide staan in Shopify: opgeslagen, nog niet live.
- 15 december (laat): logo en doorzichtige menubalk staan erin (zie 9), en er is een **tweede sectie** onder de hero: tekst, foto en een bladerbaar voorbeeldboek (zie 5d). Het beeld daarvoor ontbreekt nog; er staan tijdelijke plekken.
- 16 december: sectie 2 heeft een **nieuwe opzet**: alle tekst gecentreerd, de foto van Sophie eronder in een boogvenster met een fijne gouden lijn, daaronder het boek (zie 5d). Tobias stuurde de foto in de chat; hij staat nog niet in Shopify. Opgeslagen, niet live.
- 16 december (middag): Tobias stuurde een foto van een zwangere moeder die op de bank voorleest aan een peuter, met een open boek met lege pagina's, en vroeg de spread van Noah 'toe te voegen in het boek'. Claude heeft de spread op die lege pagina's gezet (bestand `noah-voorlezen.jpg`, 1728 x 2304, in de chat). In de voorbeelden staat deze foto nu in het boogvenster van sectie 2, in plaats van de foto van Sophie. In Shopify is dat nog niet veranderd. Zie 5d.
- 16 december (later): het voorbeeldboek in sectie 2 is een **realistisch open boek** geworden, met een pagina die echt omslaat (zie 5d). Tobias: 'we gaan Noah gebruiken als voorbeeldverhaal'. Het boek heet daarom nu 'het verhaal van Noah'. Spread 1 van Noah staat in de chat, nog niet in Shopify. Opgeslagen, niet live.

## 2. Shopify

| Onderdeel | Waarde |
| --- | --- |
| Winkel | [yarske-ig.myshopify.com](http://yarske-ig.myshopify.com) (naam nu nog 'My Store 3') |
| Abonnement | Proef; winkel staat achter een wachtwoord |
| Thema | Horizon, live thema, ID `gid://shopify/OnlineStoreTheme/203446550912` |
| Sectiebestand | `sections/sky-hero.liquid` (in de editor heet de sectie 'Lucht-hero') |
| Template | `templates/index.json`, sectiesleutel `sky_hero`, staat als eerste |
| Blokken in de hero | `heading` (tekst, h1), `intro` (tekst, paragraph), `cta` (knop), `price` (tekst, de prijsregel) |
| Producten | Nog geen; de drie pakketten zijn nog niet aangemaakt |

### Instellingen van de sectie

| ID | Wat het doet | Standaard |
| --- | --- | --- |
| `image` | Achtergrond desktop | leeg |
| `image_mobile` | Achtergrond mobiel | leeg |
| `position` | Uitsnede: bottom, center, top of focal | bottom |
| `show_grain` | Papierstructuur over de achtergrond | aan |
| `text_wash` | Lichte waas achter de tekst, 0 tot 80% | 0 |
| `fade_bottom` | Onderkant loopt over in de pagina | aan |
| `ground_color` | Kleur van die overloop; leeg = achtergrondkleur van de pagina | leeg |
| `book_image` | Boek (doorzichtige achtergrond) | leeg |
| `book_alt` | Beschrijving van het boek voor schermlezers | ingevuld |
| `balloon_image` | Luchtballon naast het boek (alleen versie A) | leeg |
| `visual_shape` | `tall` = versie A, `wide` = versie B | tall |
| `show_story` | Foto en teksten bij het boek tonen (werkt alleen bij `wide`) | uit |
| `who_image`, `who_alt` | Ronde foto van het kind en de beschrijving ervan voor schermlezers | leeg, 'Foto van Sophie' |
| `who_name`, `who_note` | Naam en kleine regel bij de foto. Op telefoon is van de kleine regel alleen de eerste regel te zien | 'Dit is Sophie', 'Geen foto nodig. Jij beschrijft, wij tekenen.' |
| `who_x`, `who_y` | Plek van de foto op desktop, in procenten van de boekafbeelding | 61, -4 |
| `who_x_mobile`, `who_y_mobile` | Plek van de foto op telefoon. Daar rust de foto op de bovenrand van het boek, recht boven het meisje, en staat de naam er rechts naast | 60, 4 |
| `who_target_x`, `who_target_y` | Punt waar de pijl naar wijst (het hoofd van het meisje) | 61, 35 |
| `note1_title`, `note1_sub` | Tekst 1: regel in sierletters en kleine regel eronder | 'Houdt van tijgers', 'En ze tekent graag.' |
| `note1_side` | Plek van tekst 1: `before` (links van het begin van de pijl) of `below` (eronder) | before |
| `note1_x`, `note1_y` | Tekst 1: begin van de pijl op desktop | 28, 76 |
| `note1_x_mobile`, `note1_y_mobile` | Tekst 1: begin van de pijl op telefoon | 44, 78 |
| `note1_target_x`, `note1_target_y` | Tekst 1: punt waar de pijl naar wijst (de tijgertekening) | 54, 58 |
| `note2_title`, `note2_sub` | Tekst 2: regel in sierletters en kleine regel eronder | 'Wordt grote zus', 'Haar ouders wilden haar voorbereiden op de baby.' |
| `note2_side` | Plek van tekst 2 | below |
| `note2_x`, `note2_y` | Tekst 2: begin van de pijl op desktop | 61, 88 |
| `note2_x_mobile`, `note2_y_mobile` | Tekst 2: begin van de pijl op telefoon | 56, 88 |
| `note2_target_x`, `note2_target_y` | Tekst 2: punt waar de pijl naar wijst (de baby) | 64, 65 |
| `heading_font` | Lettertype kop | fraunces_n5 |
| `body_font` | Lettertype tekst en knop | dm_sans_n4 |
| `text_color` | Tekstkleur | #33483e |
| `max_height`, `gap`, `mobile_top_space` | Maten | 1100, 22, 48 |

Een geüploade afbeelding koppel je in `templates/index.json` als `shopify://shop_images/<bestandsnaam>`.

### Zo zet je versie A of B aan

- **Versie A:** `image` = hero-desktop, `image_mobile` = hero-mobiel, `book_image` = boek-voorbeeld, `balloon_image` = ballon, `visual_shape` = tall.
- **Versie B:** zelfde twee achtergronden, `book_image` = dear-chapter-open-boek-3d, `balloon_image` leeg, `visual_shape` = wide, `show_story` aan, `who_image` = dear-chapter-sophie-foto. De overige waarden staan goed als standaard. Sinds 15 december (avond) staan `visual_shape` = wide en `show_story` aan al in het template, en bestaat het prijsblok onder de knop. Terug naar A: zet `visual_shape` op tall.

## 3. Merkidentiteit (door Tobias vastgesteld)

Modern Editorial Storytelling: ongeveer 70% volwassen, verfijnd en redactioneel, 30% fantasierijk en speels. De ouder is de koper, het kind de eindgebruiker.

| Kleur | Hex | Gebruik in de hero |
| --- | --- | --- |
| Paper White | #F8F5EF | Papier, tekst op de knop |
| Warm Linen | #EDE4D6 | Warme schaduw in wolken |
| Forest Ink | #33483E | Tekst, knop, boekkaft |
| Soft Sage | #A8B4A0 | Heuvels |
| Clay Rose | #C88E78 | Ballon, initiaal in het boek |
| Storybook Gold | #D8B477 | Sterren, titel op de kaft |

Lettertypes: Fraunces voor koppen (medium, met cursief als accent), DM Sans voor tekst en knop. Beide komen uit de lettertypebibliotheek van Shopify en zijn alleen binnen de hero ingesteld, niet voor de hele site.

## 4. Tekst in de hero (nieuw sinds 15 december, avond)

- Kop: Een broertje of zusje. Een *nieuw hoofdstuk* voor jouw kind. Opgegeven door Tobias. Na de eerste zin staat een regelafbreking; 'voor jouw kind.' blijft bij elkaar door vaste spaties. Het cursief op 'nieuw hoofdstuk' is een keuze van Claude, in de lijn van de vorige kop.
- Tekst: Een persoonlijk voorleesboek over de komst van de baby, gemaakt rond wie jouw kind is. (Ingekort op 15 december, 18:20, met akkoord van Tobias. Zijn langere versie was: 'Een gepersonaliseerd voorleesboek over de komst van de baby, afgestemd op de persoonlijkheid, gevoelens en leefwereld van jouw kind.')
- Vorige tekst (tot 15 december): kop 'Een boek waarin jouw kind de hoofdrol speelt', tekst 'Jij vertelt wie je kind is. Wij maken er een voorleesboek van.'
- Knop: Maak jullie boek (link nu naar alle producten; moet later naar de vragenlijst)
- Prijsregel onder de knop: Hardcover vanaf €39,95. Staat sinds 15 december (avond) als tekstblok `price` in de hero.
- De hero zegt nu dat het boek over de komst van een baby gaat. Komen er later andere thema's, dan moet deze tekst mee veranderen.

## 5. Afbeeldingen

Alle afbeeldingen zijn door Claude met code geschilderd (waterverfstijl), in het merkpalet. Het zijn eigen beelden, geen kopie van een andere site. De bestanden staan in de chat van 15 december 2026 en moeten nog naar Shopify.

| Bestand | Maat | Waarvoor |
| --- | --- | --- |
| dear-chapter-hero-desktop.jpg | 2800 x 1400 | Achtergrond desktop: lucht, zachte wolken, saliegroene heuvels, gouden sterren. Links rustig voor de tekst. |
| dear-chapter-hero-mobiel.jpg | 1400 x 2160 | Achtergrond mobiel, rustige versie van 15 december (avond, later): egale zachte lucht, kleine wolkjes alleen in de bovenhoeken, twee lichte heuvels alleen onderaan achter de knop, geen ballon. Tobias vond de vorige versie te druk: die vroeg 'op bijna iedere hoogte aandacht'. Gebruik altijd de laatste versie uit de chat. |
| dear-chapter-boek-voorbeeld.png | 1272 x 1300 | Versie A: staand boek, kaft in Forest Ink met gouden titel 'Sophie wordt grote zus'. |
| dear-chapter-ballon.png | 600 x 900 | Versie A: losse luchtballon naast het boek. |
| dear-chapter-open-boek-3d.png | 2400 x 1390 | Versie B: open boek als 3D-model, met de illustratie van Sophie over twee pagina's en verhaaltekst links. Doorzichtige achtergrond met zachte schaduw. Vervangt dear-chapter-open-boek-voorbeeld.png en dear-chapter-open-boek-sophie.png. |
| dear-chapter-sophie-foto.jpg | 744 x 744 | Versie B: foto van Sophie, vierkant. De sectie maakt hem rond. |

> ⚠️ De boeken zijn tijdelijke mock-ups. Kaft, plaat en het stukje verhaal zijn verzonnen voorbeelden met het fictieve profiel Sophie. Vervang ze door het echte boek voordat de site live gaat, en presenteer ze niet als definitief product.

## 5b. Versie B: boek, foto en kaartje (15 december, middag)

Tobias vond het eerste open boek niet realistisch: de witte pagina's eronder en de vouw waren amper te zien. Daarna is het boek opnieuw gebouwd. Ook wil hij dat de personalisatie duidelijk te zien is.

- **Boek:** een echt 3D-model, gerenderd in de werkomgeving van de chat. Gebogen pagina's, een duidelijke vouw, een zichtbare stapel pagina's aan de voorkant en rechts, een harde kaft in Forest Ink en een zachte schaduw. De pagina's zijn vierkant, omdat de illustratie 2:1 is.
- **Foto en pijl:** een ronde foto van Sophie boven het boek, met een pijl naar het getekende meisje. Erbij staat 'Dit is Sophie' en 'Geen foto nodig. Jij beschrijft, wij tekenen.'
- **Twee teksten met een pijltje:** 'Houdt van tijgers / En ze tekent graag.' wijst naar de tijgertekening. 'Wordt grote zus / Haar ouders wilden haar voorbereiden op de baby.' wijst naar de baby. Ze hebben dezelfde stijl als 'Dit is Sophie': schuine sierletters, een dun pijltje en een zachte witte achtergrond achter de tekst.
- Eerst stond hier een papieren kaartje met plakband en kopjes in hoofdletters. Tobias vond dat lelijk en niet passend. De pijlen bij de tekst en de witte achtergrond vond hij juist goed. Gebruik dus geen kaartjes, vakjes of hoofdletters meer in de hero.
- **Volgorde op telefoon** (15 december, avond): kop en tekst, dan foto, boek en de twee teksten met pijltjes, dan de knop en de prijsregel. De knop en de prijs staan in de code vóór het boek; CSS zet ze op telefoon eronder (`display: contents` op de tekstkolom en `order`). Op desktop blijft de knop links onder de tekst.
- Om de knop op het eerste scherm te houden is op telefoon de kop kleiner (ongeveer 28 px, twee regels), de foto 64 px en de ruimte krapper. Gemeten in een proefopstelling met een menubalk van 103 px: de knop staat volledig in beeld op 360, 390, 393, 412 en 430 px brede telefoons, en net onder het eerste scherm op een iPhone SE. Deze maten zijn later die avond vervangen; zie 5c.
- Een voorstel om de hero kaler te maken (kop 'Hun wereld. Hun eigen verhaal.', geen pijltjes, alleen een foto) heeft Tobias dezelfde avond teruggedraaid. De pijltjes en teksten bij het boek blijven, omdat die duidelijk maken wat het product is. De kop en subtekst heeft Tobias daarna zelf vervangen (zie 4).
- Foto, pijlen en teksten zijn echte elementen in de sectie, geen deel van de afbeelding. De pijlen worden getekend door `snippets/sky-hero-arrow.liquid`. Zo blijven ze scherp en leesbaar op een telefoon, en kan Tobias de tekst zelf wijzigen in de thema-editor.
- De plek van de foto en de pijl hoort bij deze ene boekafbeelding. Komt er een ander boek, meet dan opnieuw waar het hoofd van het kind en de andere doelen zitten en pas de posities van de foto en van tekst 1 en 2 aan.
- De code voor het 3D-boek staat in de werkomgeving van de chat van 15 december, in de map `/home/claude/b3d` (`scene.html`, `render.py`, `tex.py`). Die map blijft niet onbeperkt bewaard.

> ⚠️ Drie dingen moeten kloppen voordat versie B live gaat. (1) De foto en de gegevens van Sophie mogen alleen online met schriftelijke toestemming van haar ouders. (2) 'Geen foto nodig' moet waar zijn voor dit voorbeeld. Is de tekening met een foto gemaakt, dan belooft de hero meer gelijkenis dan een klant met alleen een beschrijving krijgt. (3) Het boek is in de mock-up dikker getekend dan een echt prentenboek van ongeveer 32 pagina's. Vervang het door een foto van het echte boek zodra dat er is.

## 5c. Rustige opbouw op telefoon (15 december, avond)

Tobias noemde vijf dingen die op telefoon niet werkten. Hij wilde visuele rust, zonder dat er inhoud verdwijnt.

| Wat niet werkte | Oplossing |
| --- | --- |
| Subtekst en 'Dit is Sophie' voelden als één tekstblok | De naam staat rechts naast de foto, lager en los van de subtekst |
| Kop, subtekst en teksten bij het boek waren even zwaar | Drie niveaus: kop (Fraunces medium, ongeveer 27 px), subtekst (15 px, 80% dekking), teksten bij het boek (15 px cursief met 12 px eronder) |
| De foto hing los tussen subtekst en boek | De foto (64 px) rust op de bovenrand van het boek, recht boven het getekende meisje |
| 'Wordt grote zus' stond ver van het boek | De tekst staat direct onder de hoek van het boek; het pijltje is korter |
| De achtergrond vroeg overal aandacht | Nieuwe, egale achtergrond (zie 5) |

- Bij de foto staat op telefoon alleen 'Dit is Sophie' en 'Geen foto nodig.'. 'Jij beschrijft, wij tekenen.' is daar verborgen; op desktop staat het er nog. 'Geen foto nodig' blijft bewust bij de foto, omdat de foto zelf de vraag oproept of je er een moet insturen.
- De zachte witte achtergrond achter de teksten is op telefoon lichter gemaakt, omdat de lucht daar nu rustig is.
- **Later die avond nog rustiger:** Tobias vroeg of het nog te druk was. Daarna is de subtekst ingekort (zie 4) en is de tekst 'Wordt grote zus' met zijn pijltje weggehaald, omdat de kop en subtekst dat nu al zeggen. In het template staan `note2_title` en `note2_sub` daarom leeg; vul ze in en de tekst is terug. Alleen 'Houdt van tijgers' staat nog bij het boek. De knop heeft nu ruim plek: 52 tot 91 px over op 360, 390 en 393 breed. Op een iPhone SE valt nog 40 px van de knop buiten beeld.
- De volgorde op telefoon is gelijk gebleven: kop en subtekst, dan foto, boek en teksten, dan knop en prijsregel.
- **Past de knop op het eerste scherm?** Ja, met de nieuwe, langere tekst nog net. Gemeten in een proefopstelling met 103 px voor aankondigingsbalk en header (in de voorvertoning van Shopify is dat ook ongeveer 103 px): 29 px over op 360 breed, 19 px op 390, 12 px op 393, ruim op 412 en 430. Op een iPhone SE (375 x 667) staat de knop 47 px onder de rand. Op 390 en 393 breed valt de prijsregel net onder het eerste scherm.
- Wie de tekst langer maakt of de foto groter, duwt de knop van het eerste scherm. Meet dat dan opnieuw.
- **Tussenmaat (750 tot 999 px breed):** de twee teksten staan daar onder het boek, net als op telefoon. Met de langere subtekst liepen ze anders door de tekstkolom heen.
- **Brede schermen:** de kop is kleiner gemaakt, zodat hij in drie regels naast het boek past. Verder is desktop niet veranderd: daar staat de naam nog links van de foto en is de achtergrond de oude.
- Staat er nog geen boekafbeelding, dan houdt de knop op telefoon 20 px afstand tot de subtekst.
- Dit alles staat in het `style`-blok van de sectie, onder de opmerking 'Open book, the copy and its order'.
- Getest in een proefopstelling met dezelfde stijlregels en dezelfde blokstructuur als het thema. In Shopify zelf is alleen de tekst te zien, omdat de afbeeldingen er nog niet staan.

## 5d. Sectie 2: verhaal en voorbeeldboek (15 december, laat; nieuwe opzet 16 december)

Doel volgens Tobias: vertrouwen wekken, kwaliteit laten zien en bewijzen hoe ver de personalisatie gaat. De hero en de menubalk zijn hiervoor niet aangeraakt.

| Onderdeel | Waarde |
| --- | --- |
| Sectiebestand | `sections/dc-story.liquid` (in de editor: 'Verhaal en voorbeeldboek') |
| Hulpbestand | `snippets/dc-story-book.liquid` tekent één bladerbaar boek; het wordt twee keer gebruikt (op de pagina en in het venster) |
| Template | `templates/index.json`, sectiesleutel `dc_story`, staat als tweede: hero, deze sectie, daarna de productlijst |
| Blokken | `spread`: één afbeelding van twee pagina's naast elkaar, plus een beschrijving voor schermlezers. Nu vier lege blokken |

- **Tekst** (van Tobias): kleine regel 'Meer dan een gepersonaliseerde naam', kop 'Een verhaal dat écht bij jouw kind past.', tekst 'Van favoriete bezigheden tot de gevoelens rondom de komst van de baby. De kleine én grote dingen die jouw kind uniek maken, krijgen een plek in het verhaal.', kop bij het boek 'Blader door het verhaal van Sophie.', knop 'Bekijk het volledige voorbeeldboek'. Het cursief op 'écht' is een keuze van Claude. Sinds 16 december is Noah het voorbeeldverhaal: de kop bij het boek is nu 'Blader door het verhaal van Noah.' en het venster heet 'Het verhaal van Noah'. Die twee namen heeft Claude aangepast, omdat de pagina anders 'Sophie' zegt boven de pagina's van Noah.
- **Opbouw (sinds 16 december):** één gecentreerde kolom op elk scherm: tekst, foto, kop bij het boek, boek, knop. Tobias wilde de tekst in het midden en de foto eronder. Het boek is op brede schermen maximaal 1040 px breed. De eerste opzet (15 december) had op desktop twee kolommen; die is vervallen.
- **Foto (16 december):** Tobias wilde de foto 'echt heel mooi afgebeeld', 'niet zomaar een plain afbeelding eronder geplakt'. De foto staat daarom in een eigen venster: staand (4:5) met een ronde boog bovenaan, maximaal 580 px breed, een zachte schaduw eronder en een fijne lijn in Storybook Gold (#D8B477) op 11 px afstand eromheen. Geen kaartje, geen sticker, geen scheve foto. Vier varianten zijn vergeleken (boog met gouden lijn, boog met linnen rand, liggende rechthoek met lijn, rechthoek met verschoven vlak); de boog met gouden lijn was het sterkst, vooral op telefoon.
- De foto zelf is liggend (1152 x 864). In het staande venster is ongeveer 60% van de breedte te zien: Sophie en het boek, zonder de lege bank. De uitsnede volgt het focuspunt dat je in Shopify bij de afbeelding instelt.
- Instellingen voor de foto: `photo`, `photo_alt`, `photo_ratio` (verhouding), `photo_shape` (`arch` = boog, `rounded` = afgeronde hoeken), `line_color` (leeg = geen lijn). De boog rekent zelf mee met de gekozen verhouding.
- **Foto met het boek van Noah (16 december):** de spread 'Klaar voor de race?' is op de twee lege pagina's van Tobias' voorleesfoto gezet. Werkwijze: de randen van beide pagina's zijn in de foto opgemeten (randen, vouw en hoeken op de pixel), de spread is per pagina langs die randen vervormd, bij de vouw iets samengedrukt, en daarna vermenigvuldigd met het licht op het lege papier. Zo nemen de pagina's de schaduw in de vouw, de bolling en de schaduw van handen over. De vingers van moeder en kind liggen over de print heen. Het boek ligt naar de moeder gericht, zoals in een echte foto uit deze hoek: voor de kijker staat de tekst op zijn kop. Omdraaien zou nep ogen. De code staat in de chat-omgeving in `/home/claude/mk` (`edges.py`, `composite.py`, `render.py`); met een andere spread kan dezelfde foto opnieuw worden gemaakt. Is de foto met AI gemaakt, gebruik hem dan als sfeerbeeld en niet als foto van een klant. Zijn het echte mensen, dan is hun toestemming nodig.
- **Beweging:** komt de foto voor het eerst in beeld, dan schuift hij 18 px omhoog en gaat het beeld van 106% naar 100% (0,9 s). De foto is nooit verborgen, ook niet zonder JavaScript. Bij de instelling 'minder beweging' gebeurt er niets.
- **Boek:** (sinds 16 december) een harde kaft die open ligt, recht van bovenaf gezien. Tobias wilde dat het er echt uitziet als een boek, 'met de splitsing'. Te zien zijn: de rand van de kaft rondom (kleur: instelling `cover_color`, nu Forest Ink), de rug in het midden, de uitwaaierende randen van de stapel pagina's links en rechts, de vouw met schaduw op de linkerpagina en licht op de rechter, en een zachte schaduw onder het boek. Alle maten zijn een deel van de breedte van het boek (`--u`, via container-eenheden), dus het boek houdt zijn verhoudingen op elk scherm. Alles is CSS; er is geen extra afbeelding voor nodig.
- **Omslaan:** de pagina draait in 3D om de vouw (0,86 s), met schaduw op het blad en op de pagina's eronder. De voorkant van het blad is de pagina die weggaat, de achterkant de pagina die komt. Bedienen: de twee pijltjes onder het boek, de pijltjestoetsen, vegen over het boek, of klikken op de linker- of rechterpagina. Twee snelle klikken worden na elkaar afgespeeld. Bij 'minder beweging' wisselt de spread direct, zonder animatie. Geen bibliotheek; het script staat onderaan het sectiebestand.
- **Telefoon:** op de pagina staat het hele boek (klein, zodat je ziet dat het een boek is). Een tik op het boek opent het venster. Daar is het boek groter dan het scherm, zodat de tekst leesbaar is: je schuift van de linker- naar de rechterpagina, en een veeg voorbij de rand of het pijltje slaat de pagina om. De teller telt daar pagina's ('3 / 8'), op grotere schermen spreads ('2 / 4'). Ligt de telefoon op zijn kant, dan vult het venster het scherm en zie je de hele spread.
- Per spread staat de afbeelding twee keer in de pagina: één keer per pagina, elk met zijn eigen helft. Alleen de open spread en zijn buren worden geladen.
- In de thema-editor springt het boek naar de spread die je daar selecteert.
- **Knop:** opent het hele boek in een venster over de pagina (`dialog`), dus de bezoeker verlaat de pagina niet. Het venster gaat open op de spread waar je op de pagina was. De pijltjestoetsen werken overal in het venster. Onder het boek staat daar 'Maak jullie boek', met dezelfde link als de knop in de hero. De instelling `preview_count` (nu 3) bepaalt hoeveel spreads op de pagina zelf staan; het venster toont alle blokken.
- **Overgang vanaf de hero:** de hero loopt uit in de achtergrondkleur van de pagina (wit). Deze sectie begint in die kleur en loopt in ongeveer 130 px over naar ivoor (#F8F5EF). Zo is de hero niet aangepast. Strakker alternatief, als Tobias dat wil: `ground_color` van de hero op #F8F5EF zetten, dan lopen de heuvels direct in ivoor uit.
- **Tijdelijke plekken:** waar beeld ontbreekt staat een duidelijk gemarkeerd vlak ('Tijdelijke plek', 'Tijdelijke pagina'). Instelling `show_placeholders`. Er zijn geen pagina's, recensies of illustraties verzonnen.

> ⚠️ Wat nog ontbreekt in sectie 2. (1) De foto waarop Sophie haar boek uitpakt staat nog niet in Shopify. Tobias stuurde hem op 16 december in de chat (1152 x 864); hij moet hem zelf uploaden, liefst het originele, grotere bestand, want op grote schermen is 1152 px aan de krappe kant. Daarna koppelen als `photo` in `dc_story`. De beschrijving voor schermlezers (`photo_alt`) is al ingevuld. (2) De spreads van het verhaal van Noah. Tobias stuurde op 16 december spread 1 in de chat ('Klaar voor de race?', 2816 x 1408). Die staat nog niet in Shopify: Tobias moet hem zelf uploaden, daarna koppelen als `image` van blok `spread_1`. De beschrijving voor schermlezers (`alt`, met de tekst van de pagina) is al ingevuld. De overige spreads zijn er nog niet; daar staan tijdelijke pagina's. De keukenscène van Sophie hoort bij de hero, niet bij dit boek. (3) Bij elke spread hoort een beschrijving met de tekst van de pagina's, voor schermlezers. Zet `show_placeholders` uit of vul alles in voordat de winkel live gaat. Voor de foto van Sophie is toestemming van haar ouders nodig.

- Getest in een proefopstelling met exact dezelfde stijlregels en hetzelfde script: bladeren, toetsenbord, venster openen en sluiten (kruisje, Escape, klik ernaast), geen zijwaarts scrollen op 360, 390, 768, 1024 en 1440 px. In Shopify zelf is alleen de opmaak nagekeken; klikken kan in de voorvertoning niet.
- 16 december, na de nieuwe opzet opnieuw getest in de proefopstelling (met de echte foto): geen zijwaarts scrollen op 360, 390, 768, 1024, 1440 en 1920 px, bladeren en het venster werken nog, de beweging van de foto werkt en blijft uit bij 'minder beweging'. In Shopify is de opmaak nagekeken op desktop en telefoon, met de tijdelijke plek in plaats van de foto.
- 16 december, het realistische boek, getest in de proefopstelling met de echte spread van Noah: omslaan vooruit en terug (knoppen, toetsen, klik op een pagina, vegen), twee snelle klikken, het venster op desktop, laptop (1366 x 768), tablet, telefoon rechtop en op zijn kant, tik op het boek op telefoon, schuiven en omslaan in de leesweergave, 'minder beweging', en geen zijwaarts scrollen op 360 tot 1920 px, ook niet halverwege het omslaan. In Shopify is de opmaak nagekeken op desktop en telefoon met tijdelijke pagina's; klikken en omslaan kan in de voorvertoning niet. Niet getest op een echte iPhone.
- **Twee dingen om te beslissen.** (a) Boven het boek van Noah staat de foto van Sophie met haar eigen boek, en de hero gaat ook over Sophie. Dat zijn nu twee kinderen op één pagina. (b) Op de boekenplank in spread 1 staan twee boekjes met onzintekst op de kaft (bijvoorbeeld 'The Niking'); dat valt in een echt boek op.
- De werkbestanden staan in de chat-omgeving in `/home/claude/s2` en in de thema-omgeving in `/tmp/s2`. Die mappen blijven niet onbeperkt bewaard.

## 6. Beslissingen en waarom

- De hero was eerst helderblauw en kinderlijk. Tobias vond dat te kinderlijk en niet premium. Daarna opnieuw gemaakt in het merkpalet.
- De achtergrond is een afbeelding omdat een geschilderde stijl niet in code na te maken is op dit niveau. Tekst en knop blijven echte tekst.
- De ballon is een losse laag naast het boek. Zo botst hij op geen enkel schermformaat met het boek.
- Er is geen beweging in de hero. Dat houdt het rustig en snel.
- Op telefoon staat geen ballon meer en bijna geen wolk. Tobias wil daar visuele rust, zonder dat er inhoud verdwijnt.
- Sticky knop op telefoon: Tobias wil die alleen als de knop niet op het eerste scherm past ('anders moet de CTA sticky worden bovenaan'). Met de nieuwe tekst past de knop nog, dus er is geen sticky knop gebouwd. Komt die er toch, bedenk dan dat de header van Horizon zelf al sticky is (`enable_sticky_header` = always).
- Tobias vindt de personalisatie het belangrijkste. Daarom laat versie B zien wat de ouders vertelden (tijgers, tekenen, hun wens rond de baby) naast wat er in het boek van is gemaakt.
- De overloop onderaan gebruikt de achtergrondkleur van de pagina. Die is nu wit. Krijgt sectie 2 de kleur Paper White, zet dan `ground_color` op #F8F5EF of maak de pagina-achtergrond Paper White.

## 7. Oordeel A tegenover B (Claude, 15 december 2026)

|  | A: staand boek | B: open boek |
| --- | --- | --- |
| Productbegrip | Boek met een naam | Plaat en tekst zichtbaar, dus meteen een echt kinderboek |
| Premium | Sterker | Goed, iets drukker |
| Mobiel | Boek is hoog en staat lager | Boek past breed en komt eerder in beeld |

Voor conversie adviseert Claude B, A oogt luxer. Dit is een oordeel op het oog, niet gemeten. Een echte A/B-test vraagt een test-app of twee landingspagina's. Voor een eerlijke test moet de prijsregel in beide versies staan of in geen van beide.

## 8. Openstaand

- [ ] Tobias uploadt de afbeeldingen naar Shopify (Content > Bestanden). Voor A: hero-desktop, hero-mobiel, boek-voorbeeld, ballon. Voor B: hero-desktop, hero-mobiel, open-boek-3d, sophie-foto
- [ ] Schriftelijke toestemming van de ouders van Sophie voor de foto en haar gegevens op de site
- [ ] Nagaan of 'Geen foto nodig' klopt voor de tekening van Sophie
- [x] Afbeeldingen koppelen aan de sectie en controleren op desktop en mobiel (versie B)
- [ ] Kiezen: A of B op de homepage
- [x] Thema Horizon publiceren (gedaan op 19 december na akkoord van Tobias; de winkel staat nog achter een wachtwoord)
- [x] Logo in de header (nagetekend, zie 1)
- [ ] Winkelnaam in Shopify nog 'My Store 3' (staat in de footer en als titel)
- [ ] De doorzichtige menubalk tijdens het scrollen nakijken op een echte telefoon; in de voorvertoning is alleen de bovenste stand te zien
- [ ] Mock-ups vervangen door het echte boek
- [x] Notities in versie B groter maken; op een telefoon waren ze te klein (opgelost: het zijn nu echte teksten met een pijltje)
- [ ] De nieuwe onderdelen van versie B in Shopify zelf nakijken zodra de afbeeldingen er staan. Tot nu toe alleen getest in een proefopstelling buiten Shopify
- [ ] Sectie 2: foto van Sophie met haar boek uploaden naar Shopify (aangeleverd in de chat op 16 december; liefst het originele, grotere bestand) en koppelen als `photo`
- [x] Sectie 2: spread 1 van Noah uploaden naar Shopify en koppelen aan blok `spread_1` (bestand `noah-spread-1_1.jpg`)
- [ ] Sectie 2: de overige spreads van het verhaal van Noah aanleveren en uploaden (2:1, liefst 2400 x 1200 of groter), met per spread de tekst van de pagina's
- [ ] Beslissen: foto van Sophie boven het verhaal van Noah zo laten, of foto, hero en boek over hetzelfde kind laten gaan
- [ ] Het omslaan en de leesweergave nakijken op een echte iPhone
- [ ] Sectie 2 in de echte winkel op een telefoon doorklikken (bladeren en het venster met het hele boek)
- [ ] Aankondigingsbalk bovenaan staat nog op de standaardtekst 'Welcome to our store'. Aanpassen of weghalen (hij is ongeveer 42 px hoog op telefoon)
- [ ] Drie pakketten aanmaken (€39,95, €54,95, €79,95) en de knop naar de vragenlijst laten wijzen
- [ ] Vragenlijst bouwen en koppelen aan de bestelling
- [ ] Rest van de homepage; pagina-achtergrond eventueel naar Paper White

## 9. Praktische punten voor wie hieraan verder werkt

- Claude kan vanuit de chat zelf geen afbeeldingen in Shopify zetten. Dat gaat via de upload van Tobias. Zit Tobias achter zijn computer met Chrome open en de Claude-extensie aan, dan kan Claude de bestanden mogelijk via die browser in Shopify zetten (nog niet geprobeerd).
- De thematools van Shopify laten maar ongeveer één bewerking per minuut toe. Bundel wijzigingen.
- Tijdelijke bestanden in `/tmp` van de thema-omgeving blijven tussen twee bewerkingen bewaard. Bouw een grote wijziging daar op, controleer hem, en kopieer hem dan pas naar het thema.
- Opslaan op het live thema zet niets live. Dat gebeurt pas bij publiceren.
- **Header (15 december, 18:45):** op de homepage is de menubalk doorzichtig tot je scrolt. Dat is een instelling van Horizon: `enable_transparent_header_home` = true en `text_color_transparent_home` = #33483e in `sections/header-group.json`. De balk blijft sticky (`enable_sticky_header` = always) en krijgt bij scrollen zijn gewone achtergrond.
- Het logo staat als vector in `snippets/dear-chapter-logo.liquid` (44 px hoog op desktop, 38 px op telefoon; het snippet schuift het logo 16% omhoog, zodat het midden van de kleine letters op de middenlijn van de balk ligt). `blocks/_header-logo.liquid` toont dat snippet zolang er in de thema-instellingen geen logo-afbeelding is gekozen. Kiest Tobias daar later een afbeelding, dan wint die. De originelen van vóór deze wijziging staan in `/tmp/hd` van de thema-omgeving.
- Met een doorzichtige header trekt Horizon de eerste sectie helemaal naar de bovenkant van de pagina, achter de aankondigingsbalk. De hero schuift zijn inhoud daarom omlaag met `--header-group-height` (de aankondigingsbalk) plus `--header-height`. Die regel staat onderaan het `style`-blok van de sectie. Komt er in de headergroep ooit een sectie onder de header, dan telt Horizon de header al mee in de groepshoogte en moet die regel worden aangepast.
- De sectie wordt in de thema-omgeving opgebouwd uit `/tmp/sk/orig.liquid` en de stukken in `/tmp/sk2` (`head.txt`, `css.txt`, `overlay.txt`, `edit.sed`, `settings_c.json`). De stand van vóór de rustige opbouw staat in `/tmp/sk2/b5`. Die mappen kunnen verdwijnen; het thema zelf bewaart elke opgeslagen versie.
- Stijlen voor deze sectie staan in een `style`-blok in het sectiebestand. Met een `stylesheet`-blok was de opmaak in de voorvertoning niet zichtbaar.
- In deze omgeving voegt `sed` geen regeleinden in via `\n`. Schrijf een bestand opnieuw of herstel met awk.
- `templates/index.json` begint met een commentaarblok van negen regels. Knip dat niet weg met `sed`: op 16 december stond de openingsaccolade op dezelfde regel als het einde van het commentaar, verdween mee, en schreef jq daarna een leeg bestand terug (hersteld vóór het opslaan). Lees het JSON-deel met `tail -n +10`, kijk eerst met `head` waar de accolade staat, en schrijf pas terug als de uitvoer niet leeg is (`test -s`) en de sleutels kloppen.
- Een grote wijziging in `sections/dc-story.liquid` (nu ongeveer 39 kB) hoeft niet in zijn geheel opnieuw te worden verstuurd. Op 16 december is het bestand in `/tmp/s3` opgebouwd uit regelbereiken van de oude versie (`head -n`, `sed -n 'a,bp'`) en nieuwe stukken, en pas naar het thema gekopieerd toen het aantal bytes en regels klopte met de lokaal geteste versie. De versies van vóór het realistische boek staan in `/tmp/s3/dc-story.before.liquid` en `/tmp/s3/dc-story-book.before.liquid`.
- De code waarmee de afbeeldingen zijn geschilderd staat alleen in de werkomgeving van de chat van 14 en 15 december en blijft niet onbeperkt bewaard. Wil je kleuren of compositie aanpassen, vraag dan in die chat om een nieuwe versie, of laat een nieuwe afbeelding maken met dezelfde maten en hetzelfde palet.
