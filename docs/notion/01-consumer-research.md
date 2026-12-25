# 01 — Consumer Research

> Letterlijke export uit Notion. Bron: https://app.notion.com/p/43411982eef481beab0cfc56cf0d36c4 · laatst bewerkt in Notion: 2026-12-12T20:30:06.108Z (meest recente rij; de database zelf geeft geen eigen bewerkdatum) · geëxporteerd: 2026-12-25.
> Notion was de bron tot deze export; dit bestand is niet inhoudelijk bewerkt.

Notion-database (inline) onder de pagina [Children's Books — Product Development](00-hub-product-development.md).
Data source: `collection://43411982-eef4-810e-8fd2-000b3bacabf0`

Opmerking bij de export: de database bevat 5 rijen. Per rij staan hieronder eerst alle eigenschappen en daarna de volledige pagina-inhoud. De koppen binnen de rij-pagina's zijn één niveau ingesprongen (Notion `##` staat hier als `###`, Notion `###` als `####`) zodat elke rij onder zijn eigen `##`-kop valt; de tekst zelf is ongewijzigd.

## Beschrijving van de database

Eén record per onafhankelijke bron of discussie. Bronmateriaal, eigen analyse, feedback en hypotheses gescheiden.

## Schema

| Eigenschap | Type | Opties |
|---|---|---|
| Name | title | |
| Current solution | text | |
| Emotion | text | |
| Hypothesis | text | |
| Observation | text | |
| Problem | text | |
| Source | url | |
| Status | select | Eerste observatie (gray) · Aanvullend bewijs nodig (yellow) · Gevalideerd (green) · Ontkracht (red) |
| Tegenbewijs / beperking | text | |
| Thema | select | Nieuw broertje of zusje (blue) |
| Unmet need | text | |

Systeemkolommen (SQLite-weergave van Notion): `url` (TEXT UNIQUE), `createdTime` (ISO-8601 datetime, automatisch gezet).

SQLite-tabeldefinitie zoals Notion die teruggeeft:

```sql
CREATE TABLE IF NOT EXISTS "collection://43411982-eef4-810e-8fd2-000b3bacabf0" (
	url TEXT UNIQUE,
	createdTime TEXT, -- ISO-8601 datetime string, automatically set. This is the canonical time for when the page was created.
	"Problem" TEXT,
	"Hypothesis" TEXT,
	"Status" TEXT, -- one of ["Eerste observatie", "Aanvullend bewijs nodig", "Gevalideerd", "Ontkracht"]
	"Observation" TEXT,
	"Current solution" TEXT,
	"Tegenbewijs / beperking" TEXT,
	"Emotion" TEXT,
	"Thema" TEXT, -- one of ["Nieuw broertje of zusje"]
	"Source" TEXT,
	"Unmet need" TEXT,
	"Name" TEXT
)
```

## Views

| View | Type | Zichtbare eigenschappen (volgorde) |
|---|---|---|
| Default view (`view://43411982-eef4-8140-9626-000c399951e5`) | table | Name, Current solution, Emotion, Hypothesis, Observation, Problem, Source, Status, Tegenbewijs / beperking, Thema, Unmet need |

## Alle rijen (overzicht)

| Name | Status | Thema | Source | Notion-pagina | Laatst bewerkt in Notion |
|---|---|---|---|---|---|
| CR-001 — Preparing toddler for a new sibling | Aanvullend bewijs nodig | Nieuw broertje of zusje | (leeg) | https://app.notion.com/p/43411982eef481a49a1bed444d8cdbdc | 2026-12-12T17:06:29.472Z |
| CR-002 — Positive books about welcoming a sibling? | Aanvullend bewijs nodig | Nieuw broertje of zusje | https://www.reddit.com/r/BeyondTheBumpUK/comments/1xr7fit/positive_books_about_welcoming_a_sibling/ | https://app.notion.com/p/43411982eef48130a898cbf597566bcc | 2026-12-12T18:54:18.993Z |
| CR-003 — Best books for toddler becoming big sibling? | Aanvullend bewijs nodig | Nieuw broertje of zusje | https://www.reddit.com/r/toddlers/comments/1ajvm73 | https://app.notion.com/p/43411982eef48133a9ecc0be3b24f2e1 | 2026-12-12T19:39:37.330Z |
| CR-004 — Diverse books for older toddlers about getting a new sibling? | Aanvullend bewijs nodig | Nieuw broertje of zusje | https://www.reddit.com/r/toddlers/comments/1awdt2c | https://app.notion.com/p/43411982eef481acb753f8f72f9dd465 | 2026-12-12T19:48:17.662Z |
| CR-005 — New baby sibling books for toddlers | Aanvullend bewijs nodig | Nieuw broertje of zusje | https://www.reddit.com/r/toddlers/comments/1sjjqzk/new_baby_sibling_books_for_toddlers/ | https://app.notion.com/p/43411982eef481d3aad3e985357470d2 | 2026-12-12T20:30:06.108Z |

De overige eigenschappen (Problem, Observation, Emotion, Current solution, Unmet need, Hypothesis, Tegenbewijs / beperking) staan volledig per rij hieronder.

---

## CR-001 — Preparing toddler for a new sibling

Notion-pagina: https://app.notion.com/p/43411982eef481a49a1bed444d8cdbdc · aangemaakt in Notion: 2026-12-12 17:06:29Z · laatst bewerkt in Notion: 2026-12-12T17:06:29.472Z

### Eigenschappen (CR-001)

| Eigenschap | Waarde |
|---|---|
| Name | CR-001 — Preparing toddler for a new sibling |
| Status | Aanvullend bewijs nodig |
| Thema | Nieuw broertje of zusje |
| Source | (leeg) |
| Problem | Moeder wil haar zoon (3,5 bij geboorte) geleidelijk voorbereiden op gezinsuitbreiding, veranderingen in routine en aandacht. |
| Observation | “He’s seems excited, but also a bit more needy.” “He really thrives on knowing what’s going to happen and what the routine is, so I’d love to start preparing him gently rather than suddenly springing a newborn on him.” |
| Emotion | Kind: enthousiast, meer aanhankelijk volgens moeder. Onzekerheid is een mogelijke interpretatie. Ouder: betrokken en anticiperend; mate van stress onbekend. |
| Current solution | Vragen naar boeken, routines, individuele aandacht en inclusie. Commenters noemen There's a House Inside My Mummy, When I Became Your Big Brother, praten over baby, samen knuffelen en babybedjes opzetten. |
| Unmet need | Mogelijke behoefte aan voorbereiding die aansluit op de eigen routines en beleving van het kind. Ontevredenheid met bestaande boeken is niet aangetoond. |
| Hypothesis | Een verhaal dat de concrete gezinssituatie, verwachte veranderingen en behoefte aan voorspelbaarheid verwerkt, kan voor ouders relevanter voelen dan een generiek boek. |
| Tegenbewijs / beperking | Eén thread; bestaande boeken worden positief aanbevolen. Geen bewijs voor superioriteit van personalisatie, effect op zenuwstelsel of betalingsbereidheid. |

### Bron

Reddit — Preparing toddler for a new sibling. Aangeleverd door Tobias, 12 december 2026. Directe URL niet aangeleverd; nog toevoegen. De onderstaande tekst komt uit de aangeleverde post en reacties, niet uit zelfstandig geverifieerd brononderzoek.

### Letterlijke observaties

> I’m pregnant with our second and our son will be about 3.5 when the baby arrives. He’s a very sweet, sensitive little boy and I’m conscious this is going to be a huge change for all of us.

> He’s seems excited, but also a bit more needy. He really thrives on knowing what’s going to happen and what the routine is, so I’d love to start preparing him gently rather than suddenly springing a newborn on him.

> For those who had a similar age gap, what actually helped? Any books your toddler particularly loved? Did you change any routines beforehand, especially bedtime/one-to-one time? Anything you did after the birth that helped your older child feel secure and included?

> I have already been told to not overdo the whole “you’re a big boy/big brother now!” thing when he’ll still only be three and very much our baby too

Reacties uit de aangeleverde tekst:

- “There's a house inside my mummy” was a lovely book for this.
- Een andere zwangere ouder leest “When I became your big brother”, praat over de baby, heeft babybedjes klaargezet en doet gezinsknuffels. De oorspronkelijke poster reageert positief op de boektip en knuffels.
- De reactie bevat ook een onbevestigde verklaring over oxytocine; niet gebruiken als wetenschappelijk bewijs.

### Eigen analyse — Tobias

De ouder zoekt een passende voorbereiding op een grote verandering in de gezinssamenstelling. Het kind lijkt enthousiast én mogelijk onzeker. De behoefte aan routine en weten wat er gaat gebeuren kan een aanknopingspunt zijn voor een verhaal. Boeken worden actief aanbevolen in de thread. Personalisatie zou kunnen helpen om het kind geleidelijk mee te nemen in een herkenbare, visuele verhaallijn. De reactie van het kind op ons product blijft onbewezen.

Oorspronkelijke verdergaande interpretaties van Tobias: generieke adviezen kunnen averechts werken; een boek zou het zenuwstelsel kunnen kalibreren en het probleem grotendeels oplossen; de moeder lijkt niet in paniek. Deze interpretaties zijn niet vastgesteld door de bron.

### Feedback — AI

- Sterk: onderscheid tussen een boek als cadeau en als hulpmiddel bij een overgang; koppeling aan expliciete behoefte aan voorspelbaarheid; erkenning dat het effect van ons boek onbewezen is.
- Meer aanhankelijkheid is gerapporteerd; onzekerheid is een plausibele, maar onbevestigde interpretatie.
- De ouder wijst generieke adviezen niet af. Ze vraagt juist om ervaringen en krijgt positieve aanbevelingen voor bestaande boeken. Niet concluderen dat bestaande oplossingen tekortschieten.
- Vervang “zenuwstelsel kalibreren” door “de komende veranderingen herkenbaar en begrijpelijk maken”. Geen neurologisch of therapeutisch effect geclaimd.
- Een boek kan mogelijk een gesprek ondersteunen, maar deze bron bewijst niet dat het de uitdaging grotendeels oplost.
- Meerdere reacties binnen dezelfde discussie zijn geen onafhankelijke steekproef van de markt. Tobias meldt tientallen boekreacties; het exacte aantal is niet aangeleverd.

### Hypotheses (nog te toetsen)

H1 — Ouders van jonge kinderen die behoefte hebben aan voorspelbaarheid waarderen een verhaal dat concreet beschrijft wat er thuis gaat veranderen.<br />H2 — Ouders waarderen een verhaal dat ruimte laat voor gemengde gevoelens en het kind niet verplicht tot de rol van grote broer of zus.<br />H3 — Situationele personalisatie levert mogelijk extra waarde op boven bestaande generieke boeken.

### Mogelijke productimplicaties

Later onderzoeken of vragen over leeftijd, timing van geboorte, huidige reactie, dagelijkse routines en gewenste boodschap relevant zijn. Geen definitieve vragenlijst op basis van deze ene bron.

### Vervolg

Zoek onafhankelijke bronnen waarin ouders aangeven wat bestaande boeken wel en niet goed doen. Zoek ook tevreden ouders en situaties waarin een gewoon boek voldoende is. Onderzoek betalingsbereidheid afzonderlijk.

---

## CR-002 — Positive books about welcoming a sibling?

Notion-pagina: https://app.notion.com/p/43411982eef48130a898cbf597566bcc · aangemaakt in Notion: 2026-12-12 18:49:07Z · laatst bewerkt in Notion: 2026-12-12T18:54:18.993Z

### Eigenschappen (CR-002)

| Eigenschap | Waarde |
|---|---|
| Name | CR-002 — Positive books about welcoming a sibling? |
| Status | Aanvullend bewijs nodig |
| Thema | Nieuw broertje of zusje |
| Source | https://www.reddit.com/r/BeyondTheBumpUK/comments/1xr7fit/positive_books_about_welcoming_a_sibling/ |
| Problem | Twee bestaande boeken sluiten onvoldoende aan op gewenste fase, toon en gezinssamenstelling. |
| Observation | Ouder zoekt positief boek voor vierjarige dochter. Twee boeken sluiten onvoldoende aan. Respondent noemt Peppa and the new baby een hit: grootouders pasten op, ouders kwamen thuis met broertje, precies zoals in eigen gezin. Kind volgens ouder voorbereid en vraagt bijna een jaar later nog om boek. |
| Emotion | Kind: apprehensive en upset volgens ouder. Ouder: zoekt actief naar passende positieve voorbereiding; verdere emotionele toestand onbekend. |
| Current solution | There is a House in my Mummy; Little Tigers Big Surprise. Reacties: Peppa and the new baby (George), I'm a big sister, My new baby, You're the biggest en Princess Polly. |
| Unmet need | Positief en leeftijdsgeschikt verhaal over de baby die er daadwerkelijk is, bij voorkeur over grote zus en klein broertje. |
| Hypothesis | H3–H6: situationele personalisatie van fase, gezinsrollen, toon en verwachte gebeurtenissen kan herkenbaarheid en ervaren voorbereiding vergroten; nog te toetsen. |
| Tegenbewijs / beperking | Bestaand niet-gepersonaliseerd Peppa-boek werkte volgens respondent goed; vertrouwdheid met Peppa mede genoemd. Geen causaal bewijs, neurologische meting of betalingsbereidheid. Reacties zijn uit dezelfde thread. |

### Bron

Reddit — Positive books about welcoming a sibling? (CR-002). Posttekst aangeleverd door Tobias. URL overgenomen uit de eerder geselecteerde bronnenlijst; niet opnieuw geverifieerd. Reacties zijn niet aangeleverd.

### Letterlijke bron

> Hi, can anybody recommend any books suitable for a 4 year old that talk about welcoming a sibling in a positive way?
>
> We have There is a House in my Mummy which is lovely, but is more about being pregnant than the actual baby being here. We also have another called Little Tigers Big Surprise, but it mainly focuses on all the yucky things babies do so not really helping.
>
> I am 23 weeks pregnant and my 4 year old is a bit apprehensive about welcoming a sibling, so would really like to get her some books that frame getting a sibling in a positive light. Bonus points if it focuses on a big sister and little brother, as she’s also a bit upset about baby being a boy!

### Eigen analyse — Tobias

Zoekt naar een boek die de welkomst van een nieuw broertje/zusje positief neerzet. Dit is waar onze vragenlijst op inhaakt, het boek dat ze nu hebben gaat in op de moeder die zwanger is, niet de baby die er al is. Het andere boek focust zich op alle dingetjes die baby's doen dus dat helpt niet echt. Dit betekent dus dat ze mogelijk een boek willen waarbij de oudste centraal staat en waarin het kind wordt voorbereid voor hoe het eruit gaat komen te zien. Het onderliggende verlangen is dus een boek dat het persoonlijk maakt en waar het verhaal wat meer ingaat op hun specifieke situatie. Personalisatie wordt hier dus ook als wenselijk gezien, er wordt letterlijk gezegd dat het boek bonuspunten krijgt als het zich focust op een grote zus en een klein broertje, ze is ook best gefrustreerd dat het een baby broertje wordt.

### Feedback — AI

Sterk: expliciete tekortkomingen in twee bestaande boeken geïdentificeerd; onderscheid tussen zwangerschap en periode na geboorte; behoefte aan positieve toon en specifieke gezinsrollen herkend. Dit is directer bewijs van een onvervulde behoefte bij deze ouder dan CR-001.

Nuance: de ouder vraagt om inhoudelijke aansluiting, niet letterlijk om een gepersonaliseerd boek. Een bestaand boek over een grote zus en klein broertje zou mogelijk volstaan. De oudste als hoofdpersoon is een producthypothese, geen expliciete eis. Het kind is volgens de moeder 'apprehensive' en 'upset'; frustratie is een interpretatie. Positieve framing betekent niet dat moeilijke emoties of realistische veranderingen moeten worden weggelaten.

### Hypotheses

- H3 (vervolg CR-001): situationele personalisatie kan meerwaarde bieden doordat een boek aansluit op de eigen gezinssamenstelling en beleving.
- H4: de gewenste fase (zwangerschap, geboorte, leven met baby) is een relevante personalisatievariabele.
- H5: ouders kunnen waarde hechten aan een verhaal waarin de toon aansluit op hun gewenste boodschap, zonder moeilijke gevoelens te ontkennen.

### Mogelijke productimplicaties — nog niet definitief

Vraag naar leeftijd, gewenste verhaalperiode, rol van oudste, broertje/zusje/weet nog niet, reactie op komst baby en gewenste toon. Onderscheid feitelijke timing van geboorte van de periode die de ouder in het verhaal wil behandelen.

### Vervolg / bewijs tegen

Lees de reacties om vast te stellen of andere ouders een bestaand boek aanbevelen dat al aan de vraag voldoet. Zoek uit of die oplossing daadwerkelijk is gekocht of gewaardeerd. Geen bewijs voor betalingsbereidheid, effect op het kind of marktbrede schaarste.

### Aanvulling — reacties en analyse

De volgende reacties zijn later aangeleverd door Tobias; de eerdere vermelding dat reacties ontbraken beschreef de oorspronkelijke onderzoeksstand.

#### Letterlijke reacties

> We had "I'm a big sister", "my new baby" (includes breastfeeding which was a nice touch for us) and someone bought us "you're the biggest" which was good too "Peppa and the new baby" (a really old copy about George, not one of the new Evie ones) was absolutely the biggest hit for us though. It helped that my toddler was Peppa mad at the time, but the storyline where the grandparents came to look after Peppa then mummy and daddy came home with a baby brother was EXACTLY how our situation played out and our toddlwr was entirely prepared for it haha. It's been nearly a year and she still asks for that book all the time.

> I'm A Big Sister was a hit for us too along with the Princess Polly book about getting a little sibling.

> My 3.5 year old was also upset about getting a brother instead of a sister, and now he's here (born in July) she's absolutely obsessed with him!

#### Eigen analyse — Tobias

Nou kijk dit is dus een voorbeeld waarbij de situatie in het boek precies zo blijkt te gaan als de echte situatie, waardoor het zenuwstelsel van het kind al was gekalibreerd en erop was voorbereid. Dit is wederom precies waarom personalisatie zo belangrijk is; die voorbereiding is het allerbelangrijkste en des te dichter het bij de werkelijkheid komt, des te meer het kind "het boek" gaat volgen. Dat is mijn hypothese.

Laatste comment hierna wederom het boek over het zusje, waar de grote broer boos was dat het geen broertje werd maar uiteindelijk heel blij was, wellicht ook mede dankzij het boek.

#### Feedback — AI

- Sterk: de ouder benadrukt spontaan de precieze overeenkomst tussen boek en werkelijkheid en rapporteert dat het kind voorbereid was en bijna een jaar later nog om het boek vraagt.
- De voorkeur voor Peppa wordt expliciet als mede verklarende factor genoemd. We kunnen het effect van situationele herkenbaarheid niet isoleren van vertrouwdheid met het personage, herhaling of overige voorbereiding.
- Geen neurologische meting: gebruik 'weten wat er gaat gebeuren' of 'volgens ouder voorbereid zijn' in plaats van 'zenuwstelsel gekalibreerd'.
- De laatste geciteerde reactie beschrijft een meisje dat teleurgesteld was over een broertje en later enthousiast was. Geen oorzakelijk verband met een boek aangetoond. Tobias verwijst daarnaast naar een boek met omgekeerde gezinsrollen; die verdere reactie is niet letterlijk aangeleverd.
- Tegenbewijs: een bestaand, niet-gepersonaliseerd boek bleek juist voldoende passend voor deze respondent. Personalisatie kan de kans op zo'n aansluiting vergroten, maar is niet noodzakelijk bij een al passend boek.

#### Hypothese H6 — situationele overeenkomst

Hoe beter een verhaal aansluit op de verwachte concrete gebeurtenissen in het eigen gezin, hoe groter mogelijk de ervaren herkenbaarheid en voorbereiding. Toets met vergelijkbare verhalen die verschillen in situationele aansluiting; meet ouderrapportage, begrip van het kind en bereidheid tot opnieuw lezen. Geen therapeutische claim. H3 krijgt aanvullende kwalitatieve steun, maar is niet gevalideerd.

#### Mogelijke productimplicaties

Naast naam en uiterlijk kan de vragenlijst praktische gebeurtenissen uitvragen, bijvoorbeeld wie op het kind past tijdens de geboorte, hoe de eerste ontmoeting naar verwachting verloopt en welke routines blijven bestaan. Bied 'nog niet bekend' aan en presenteer onzekere gebeurtenissen als mogelijkheden, niet als beloften. Vertrouwde interesses/personages kunnen betrokkenheid vergroten; gebruik eigen of gelicentieerde personages.

#### Onderzoeksstatus

Aanvullend bewijs nodig. Reacties horen bij CR-002 en tellen niet als nieuwe onafhankelijke discussies. Geen bewijs voor betalingsbereidheid of marktbrede schaarste.

---

## CR-003 — Best books for toddler becoming big sibling?

Notion-pagina: https://app.notion.com/p/43411982eef48133a9ecc0be3b24f2e1 · aangemaakt in Notion: 2026-12-12 19:39:37Z · laatst bewerkt in Notion: 2026-12-12T19:39:37.330Z

### Eigenschappen (CR-003)

| Eigenschap | Waarde |
|---|---|
| Name | CR-003 — Best books for toddler becoming big sibling? |
| Status | Aanvullend bewijs nodig |
| Thema | Nieuw broertje of zusje |
| Source | https://www.reddit.com/r/toddlers/comments/1ajvm73 |
| Problem | Voorbereiding van een tweejarige op de komst van een nieuw gezinslid. |
| Observation | Ouder vraagt boekentips en andere manieren om een tweejarige voor te bereiden. Respondent noemt genderovereenkomst als mogelijke hulp bij identificatie, maar relativeert het belang ervan. |
| Emotion | Niet expliciet beschreven. |
| Current solution | Little Big Girl; Daniel Tiger — The Baby Is Here!; Andre the Best Big Brother (varianten naar geslacht). |
| Unmet need | Niet vastgesteld; bestaande boeken worden positief aanbevolen. |
| Hypothesis | H3: herkenbare kenmerken kunnen identificatie vergroten, maar meerwaarde van diepere personalisatie moet worden getoetst. Marketinghypothese: concrete probleemsituatie kan ook ouders bereiken die niet actief naar boeken zoeken. |
| Tegenbewijs / beperking | Respondent zegt expliciet dat genderovereenkomst weinig uitmaakt; generieke boeken werken volgens deze ouder goed. Geen bewijs voor betalingsbereidheid of advertentieprestaties. |

### Bron

Reddit — r/toddlers. Aangeleverde post en één reactie, niet de volledige discussie.<br />[Reactie](https://www.reddit.com/r/toddlers/comments/1ajvm73/comment/kp3z0d5/)

### Letterlijke observaties

> Would love your recommendations on books or other things you've done to help a 2 year old prepare for a little sibling!

> “Little Big Girl” is really cute regardless of kids’ genders

> Daniel Tiger has a couple books, the one I’m looking at on our shelf right now is “the baby is here!”

> Our son also loved “Andre the Best Big Brother” that’s sold on Amazon, you can get it with the genders that match your kids which helps them identify a bit more though tbh it really doesn’t matter

### Eigen analyse — Tobias

Wederom op zoek naar een boek, dit houdt in dat er actief wordt gezocht naar boeken voor dit soort situaties. Ook al wordt er niet actief gezocht, als je in de advertentie ingaat op een tastbaar en concreet probleem dan kan je ze mogelijk alsnog bereiken.

Hier gaat het wederom om personalisatie, en gender is nog maar een klein stukje van de mogelijke personalisatie; wat ik hiermee wil zeggen is dat gender op zichzelf wel gecombineerd met een generiek verhaal al veel kan doen. Maar ze zegt daarachter aan "het maakt niet uit". Hier ben ik het deels mee eens, een generiek verhaal met hetzelfde gender zorgt er niet per definitie voor dat een kind zich er in kan vinden, wat op zich logisch is. Maar het betekent wel dat ouders de psychologie achter personalisatie begrijpen. Dat komt nu ook herhaaldelijk terug.

### Feedback — AI

- De vraag naar boeken is opnieuw een kwalitatieve aanwijzing voor bestaande behoefte. De ouder vraagt ook om andere oplossingen.
- Respondent noemt matching van geslacht als mogelijke hulp bij identificatie maar relativeert dit expliciet. De observatie ondersteunt niet dat het veel effect heeft.
- Eén ouder die herkenbaarheid benoemt bewijst niet dat ouders in het algemeen de psychologie van personalisatie begrijpen.
- Geen expliciete ontevredenheid met bestaande boeken. Positieve aanbevelingen vormen potentieel tegenbewijs voor de noodzaak van personalisatie.
- Concrete advertentiehoeken zijn een afzonderlijke marketinghypothese; te testen met werkelijke klik- en aankoopdata.

### Hypotheses

H3 krijgt gemengd bewijs: enige ervaren meerwaarde van oppervlakkige herkenbaarheid, maar ook expliciete relativering en tevredenheid met generieke boeken.<br />Marketinghypothese M1: een advertentie over een concrete gezinsverandering kan ook vraag activeren bij ouders die niet actief naar kinderboeken zoeken. Nog onbewezen.

### Vervolg

Tobias vraagt AI expliciet om aanvullend onderzoek naar tegenbewijs en alternatieve oplossingen om confirmation bias te beperken. Analyse blijft voorlopig bij de aangeleverde passage; geen volledige thread geverifieerd.

---

## CR-004 — Diverse books for older toddlers about getting a new sibling?

Notion-pagina: https://app.notion.com/p/43411982eef481acb753f8f72f9dd465 · aangemaakt in Notion: 2026-12-12 19:48:17Z · laatst bewerkt in Notion: 2026-12-12T19:48:17.662Z

### Eigenschappen (CR-004)

| Eigenschap | Waarde |
|---|---|
| Name | CR-004 — Diverse books for older toddlers about getting a new sibling? |
| Status | Aanvullend bewijs nodig |
| Thema | Nieuw broertje of zusje |
| Source | https://www.reddit.com/r/toddlers/comments/1awdt2c |
| Problem | Bestaand aanbod sluit volgens deze ouder niet altijd aan op gezinssamenstelling en gewenste inhoudelijke diepgang. |
| Observation | Ouder van 3,5-jarige boekenliefhebber zoekt betere representatie van gemengd gezin en meer tekst en informatie dan eenvoudige kartonboeken. Respondent vindt goede boeken moeilijk te vinden; andere respondent stelt zelf een boek maken voor. |
| Emotion | Geen expliciete emotionele problematiek van het kind beschreven; ouder spreekt waardering uit voor passend boek. |
| Current solution | Welcome to The Big Kids Club wordt gewaardeerd. Reacties noemen Lola Reads to Leo, The New Baby (dierpersonages) en zelf een boek maken. |
| Unmet need | Meer representatie en inhoudelijke diepgang voor een kind dat graag lang wordt voorgelezen; andere respondent meldt moeite met vinden van kwalitatief goede boeken. |
| Hypothesis | H7: afstemming op gezinssamenstelling kan herkenbaarheid voor ouders vergroten. H8: afstemming op voorleesvoorkeur en gewenste hoeveelheid informatie naast leeftijd kan relevant zijn. H3 krijgt beperkte aanvullende steun via DIY-suggestie. |
| Tegenbewijs / beperking | Ouder heeft reeds een gewaardeerd boek; dierpersonages en andere bestaande titels kunnen alternatieven zijn. DIY-suggestie bewijst geen koopintentie of motief; kwaliteitsoordeel respondent niet gespecificeerd. Geen effectmeting. |

### Bron

Reddit — r/toddlers, CR-004. Post en reacties aangeleverd door Tobias; directe URL uit de eerdere bronnenlijst, niet opnieuw extern geverifieerd. Advertentie en interface-elementen buiten analyse gehouden.

### Letterlijke bron

> Our 3.5 year old loves books and loves to be read to for long periods of time. We are a mixed race family and would like to read her more books about siblings arriving that have better representation. We love Welcome to The Big Kids Club for this as well as because it offers a little more text and information (many new sibling books are simple board books for younger big siblings). Do you have any you’ve liked?

Reactie:

> Lola reads to Leo!!! It's so cute and sweet! The New Baby by Mercer Meyer is animals and not people so maybe that counts? I was looking for new sibling books recently, not specifically diverse ones, and also had a hard time finding ones that I thought were actually very good.

Reactie:

> What if you made your own little book :)?

### Eigen analyse — Tobias

De comment over het maken van een eigen book intrigeert me. Dit betekent dus dat het het bewustzijn van een commenter heeft bereikt, we weten natuurlijk niet waarom dit wordt gesuggereerd, maar het is erg goed mogelijk dat ze hiermee hint op personalisatie of in ieder geval meer diepgang in het verhaal voor hun specifieke situatie.

### Feedback — AI

Tobias signaleert terecht een spontane suggestie om zelf een boek te maken, en erkent dat de motivatie onbekend is. Het is een zwakke aanwijzing voor maatwerk als mogelijke oplossing, niet voor bereidheid om een AI-boek te kopen. De DIY-oplossing kan ook een goedkoop substituut zijn.

De hoofdpost bevat twee explicietere signalen: behoefte aan betere representatie van het eigen gezin en aan meer tekst en informatie. De leeftijd van het kind alleen vertelt niet welke voorleeslengte bij het gezin past. Een andere respondent meldt moeite met het vinden van goede boeken, maar legt niet uit wat er inhoudelijk mis is. Niet zonder aanvullend bewijs gelijkstellen aan slechte woordkeuze of AI-kwaliteit.

### Hypotheses

- H7 — Representatie: ouders kunnen waarde hechten aan een herkenbare weergave van de eigen gezinssamenstelling.
- H8 — Voorleesvoorkeur: het aanpassen van hoeveelheid tekst en detail aan de voorkeur van kind en ouder, naast leeftijd, kan de ervaren relevantie verhogen.
- H3 — Situationele personalisatie: de DIY-suggestie is een beperkte aanvullende aanwijzing voor maatwerk als mogelijke oplossing; geen bewezen meerwaarde.

### Mogelijke productimplicaties

Later onderzoeken of ouders voorkeuren willen aangeven voor de weergave van gezinsleden, voorleesduur en informatiedichtheid. Vraag naar gewenste uiterlijke kenmerken zonder etniciteit uit foto's af te leiden. Behoud leeftijdsgeschikte taal en kwaliteit; meer tekst is niet automatisch beter.

### Tegenbewijs

De ouder waardeert reeds Welcome to The Big Kids Club. Andere bestaande boeken en dierpersonages worden als mogelijke alternatieven genoemd. Zelf een boek maken kan een substituut voor een betaald product zijn. Geen bewijs voor betalingsbereidheid of marktbrede schaarste.

### Onderzoeksstatus

Aanvullend bewijs nodig. Eén onafhankelijke discussie; geen kwantitatieve validatie.

---

## CR-005 — New baby sibling books for toddlers

Notion-pagina: https://app.notion.com/p/43411982eef481d3aad3e985357470d2 · aangemaakt in Notion: 2026-12-12 20:30:06Z · laatst bewerkt in Notion: 2026-12-12T20:30:06.108Z

### Eigenschappen (CR-005)

| Eigenschap | Waarde |
|---|---|
| Name | CR-005 — New baby sibling books for toddlers |
| Status | Aanvullend bewijs nodig |
| Thema | Nieuw broertje of zusje |
| Source | https://www.reddit.com/r/toddlers/comments/1sjjqzk/new_baby_sibling_books_for_toddlers/ |
| Problem | Geschikte boeken vinden voor de leeftijd van het kind. |
| Observation | Ouder van bijna driejarige zoon verwacht tweede kind in november, zoekt boeken om hem te laten wennen aan het idee. Heeft Big Brother Daniel; sommige online gevonden boeken zijn meer gericht op oudere kinderen. |
| Emotion | Geen specifieke emoties van het kind genoemd. |
| Current solution | Big Brother Daniel (Daniel Tiger); online zoeken naar aanvullende boeken. |
| Unmet need | Aanvullende leeftijdsgeschikte boeken over gezinsuitbreiding. Individueel maatwerk niet expliciet gevraagd. |
| Hypothesis | H8 (aanvulling): afstemming op leeftijd en voorleesvoorkeur kan relevant zijn voor begrijpelijkheid. H3: AI-maatwerk is een mogelijke, nog onbewezen oplossing. |
| Tegenbewijs / beperking | Ouder vraagt om aanbevelingen, niet om maatwerk; een bestaand leeftijdsgeschikt boek kan volstaan. Reacties niet aangeleverd. Geen bewijs voor koopbereidheid voor premium personalisatie. |

### Bron

Reddit — r/toddlers, CR-005. Posttekst aangeleverd door Tobias; directe URL uit eerdere bronnenlijst, niet opnieuw extern geverifieerd. Reacties niet aangeleverd.

### Letterlijke bron

> My son is almost 3 and we are expecting our second child in November. I want to get him some books to help understand he has a new sibling is coming and just expose him to the idea. We already have Big Brother Daniel from the Daniel Tiger series.

> I’ve found some other books online but some are more geared towards older kids. Any recommendations would be appreciated. 🥰

### Eigen analyse — Tobias

Wederom wordt er letterlijk gezocht naar persoonlijkere boeken, personalisatie speelt een centrale rol waar we met AI nu goed op in kunnen spelen.

### Feedback — AI

De ouder zoekt expliciet leeftijdsgeschikte boeken, niet letterlijk persoonlijkere boeken. Het onderscheid tussen behoefte (een passend en begrijpelijk verhaal) en mogelijke oplossing (individuele AI-personalisatie) is essentieel. De vraag naar boeken voor voorbereiding komt opnieuw terug. De ouder noemt een bestaand boek en een tekortkoming bij sommige andere gevonden boeken, maar zegt niet dat het gehele aanbod onvoldoende is.

### Hypotheses

H8 krijgt aanvullende kwalitatieve steun: leeftijd en gewenste inhoudelijke complexiteit zijn relevante variabelen. Deze bron en CR-004 laten verschillende voorkeuren zien: een bijna driejarig kind waarvoor de ouder boeken voor oudere kinderen minder passend vindt, tegenover een 3,5-jarige waarvoor juist meer tekst en informatie wordt gezocht. Geen bewijs dat individuele generatie nodig is.

### Tegenbewijs en beperkingen

Een regulier boek voor de juiste leeftijd kan de behoefte vervullen. Reacties en ervaringen met aanbevolen boeken zijn niet aangeleverd. Geen bewijs voor betalingsbereidheid, effect op het kind of marktbrede schaarste.

### Productimplicatie — voorlopig

Toets of leeftijdscategorie en voorleesvoorkeur voldoende zijn, voordat een uitgebreide individuele personalisatie wordt gebouwd. Geen nieuwe zelfstandige producthypothese toegevoegd.
