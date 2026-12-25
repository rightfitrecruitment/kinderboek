# Children's Books — Product Development

> Letterlijke export uit Notion. Bron: https://app.notion.com/p/43411982eef48188a0a5c425de278753 · laatst bewerkt in Notion: 2026-12-16T11:01:26.033Z · geëxporteerd: 2026-12-25.
> Notion was de bron tot deze export; dit bestand is niet inhoudelijk bewerkt.

## LEES EERST — Actueel hervatpunt 16 december 2026 (leidend)

[00 — LEES EERST | Dear Chapter — Master Production Standard & Handover V1.1](00-lees-eerst-master-production-standard.md) is vanaf nu het centrale overdrachtsdocument. Lees dit eerst bij iedere nieuwe chat en vervolgens de gekoppelde primaire bronnen; eerdere hervatpunten hieronder zijn historisch. De inhoudelijke frameworks, exacte manuscripten, huidige visuele stijl, nieuwe kind-specifieke paginaornamenten, leeftijdsafhankelijke woordenaantallen (kandidaat), scènevariatie, uniforme prompttemplate, QA, technische status en webshopstatus staan daar samengebracht. Actief: Sophie opnieuw illustreren vanaf spread 1 met bestaande goedgekeurde tekst en Noah-layout; Noah vervolgen vanaf spread 2; voorbeeldboek Noah in Shopify. Technische repo-status is gerapporteerd, niet zelfstandig geverifieerd; inspecteer bij hervatting, geen herbouw. Niet alle afbeeldingen zijn binair gearchiveerd in Notion. Geen automatische contextgarantie, lees de bronnen expliciet. Geen nieuwe projectfase.

[00 — LEES EERST | Dear Chapter — Master Production Standard & Handover V1.1](00-lees-eerst-master-production-standard.md)

## Hervatpunt maandag 14 december 2026 — voorstel eerste bouwsessie

Tobias wil zo snel mogelijk een werkend systeem, eerste boek, creatives en livegang; hij begrijpt het systeem bij het zien van het schema maar ervaart moeite met zelfstandig ophalen. Afgesproken leermethode: korte uitleg in context, active recall in eigen woorden, gerichte feedback, praktische toepassing en gespreide herhaling; geen lange theoretische sessies als extra blokkade. Start morgen met vijf onderdelen (interface, orchestrator, productie-engine, opslag, externe diensten), daarna één concrete gegevensstroom Sophie. Leg minimaal contract vast (project, scène, referentie, promptversie, poging, review) binnen fase 6; bij begrip en akkoord Tobias in fase 7 eerste kleine werkende doorsnede in Claude Code: project Sophie openen, bestaande referentie importeren, scène/prompt bewaren, resultaat handmatig importeren, vergelijken, AI-review later toevoegen en menselijke foutfeedback versieerbaar opslaan. Bouw geen losse wegwerpapplicatie; Lab gebruikt centrale kern. Geen externe API of code gestart. Technologiestack nog kiezen; geen echte kinderdata. Vervolgens generatieadapter, integrale QA/regressies, complete Sophie-productie en proefdruk, vroege ouderfeedback en betaalde pilot, pas dan opschalen. Geen nieuwe projectfase.

Commerciële hypothese: betekenisvolle levensgebeurtenis + diepgaande verhalende personalisatie + hoge visuele kwaliteit kan koopmotivatie en premium betalingsbereidheid opleveren. Niet bewezen. Concurrenten bieden vergelijkbare proposities: [https://www.wonderbly.com/nl/personalized-products/new-sibling-for-you-book](https://www.wonderbly.com/nl/personalized-products/new-sibling-for-you-book) ; [https://www.customheroes.ai/new-sibling-book](https://www.customheroes.ai/new-sibling-book) ; [https://personalizestorybook.com/big-brother-big-sister-book](https://personalizestorybook.com/big-brother-big-sister-book) . Aanbod bewijst geen eigen vraag, marges of omzet; onderscheid door daadwerkelijke productkwaliteit en ervaring toetsen. Illustratief scenario, geen gekozen prijs: €59,95 incl aangenomen 9% btw (te verifiëren), €23 variabele kosten incl menselijke controle, €20 CAC => circa €12 bijdrage per order vóór vaste lasten/belasting. Geen gemeten kosten/CAC/WTP. Begin met één fysiek prototype en kwalitatieve oudertests, daarna kleine echte betaalde pilot; meet aankoopgedrag, CAC, uitval, correcties en tijd. Vermijd therapeutische claims. Geen gegarandeerde winst of livegangdatum.

## LEES EERST — Actueel hervatpunt (13 december 2026)

Tobias wil top-down het volledige systeem begrijpen, niet steeds nieuwe fases/componenten erbij krijgen. Eén roadmap 0–9 blijft leidend: 0 Consumer Research, 1 Questionnaire, 2 Personalization Logic, 3 Editorial Framework (0–3 voorlopig afgerond op ontwerpniveau), 4 Visual Framework (actief), 5 volledig boekprototype, 6 Workflow & Agent Design (top-down architectuur nu besproken; parallel met 4/5 mogelijk), 7 implementatie, 8 validatie/pilot, 9 integratie/lancering. System/Data Architecture zijn ontwerpactiviteiten binnen fase 6, geen nieuwe fases. Lab = interne interface van dezelfde centrale productie-engine, geen aparte generator. Nog geen code of definitieve architectuurgoedkeuring.

Lees eerst deze actuele status, daarna het bovenste geconsolideerde architectuurblok in [03 — AI Book Production System | Technical & Editorial Blueprint V1](03-ai-book-production-system-blueprint.md) en laatste aanvulling in [00 — Project Instructions | Gefaseerd leren & ontwikkelen](00-project-instructions.md). Daar staan de samenhang, centrale gegevensbron en expliciete eis aan integrale visuele analyse, menselijke feedback, gemiste/onterechte fouten, regressietesten en gecontroleerde release. Historische voorstellen hieronder zijn niet bindend. Eerstvolgende gesprek: één volledige gegevensstroom met Sophie uitleggen en minimale gegevenscontracten vastleggen binnen fase 6, zonder nieuwe projectfase; pas bouwen na begrip en akkoord Tobias.

Visuele voortgang in [08 — Visual Framework | Working Draft V0.1](08-visual-framework.md): keuken V1/V2 afgekeurd op meubel/objectcontinuïteit; V3 met één referentie ontvangen (image(4).webp), op het eerste gezicht betere meubelplaatsing en zichtbare fles, nog niet volledig beoordeeld of geaccepteerd. Geen gevalideerde QA, definitieve beeldmodelkeuze of proefdruk. Notion bevat kernbesluiten, analyses en werkversies, niet alle oorspronkelijke chats, exacte beeldprompts, raw beelden/video's of externe modelinstellingen. Bestanden apart duurzaam opslaan vóór afhankelijkheid van chatbijlagen. Geen automatische garantie op volledige context in nieuwe chat; actuele hub en bronpagina's expliciet laten lezen.

## Actuele projectstatus — Fase 4 gestart (13 december 2026)

Tobias wil professionele kinderboekillustraties, consistente personages/stijl/layout en drukbare formaten. [08 — Visual Framework | Working Draft V0.1](08-visual-framework.md) bevat actuele bronnencheck, uitgebreide shortlist (Nano Banana 3, Kling Image 4.0, GPT Image 2.6 Sunburst, MAI Image 2.7; Seedream 5.5 en FLUX 3.1 als extra kandidaten), voorgestelde vergelijkingsproef en voorlopige boekopmaak. Geen modelwinnaar of beeldtest vastgesteld, geen API-credentials voor externe modellen. Eerst stijlproeven en fictieve karakterreferenties, daarna consistente vergelijkingsscènes, kosten per goedgekeurd beeld meten en proefdruk. Geen echte kinderfoto's in tests. Fase 4 actief.

## Actuele projectstatus — Fase 3 voorlopig afgerond (13 december 2026)

Editorial Framework V1.0 vastgelegd in [07 — Editorial Framework | V0.1 & eerste schrijfexperiment](07-editorial-framework.md). Zes tekstprototypes op drie fictieve profielen (Sophie 5, Noah 2, Mila 4): vier voorlopig geaccepteerd door Tobias, twee afgekeurd. Noah C met dezelfde input herstelde de thematische tekortkoming; geen extra verplichte vragen of regels. Mila positief beoordeeld, concrete taalrevisie voorgesteld voor de oven/ritssluiting-grap; origineel en feedback bewaard. Compacte schrijfopdracht, harde grenzen, zes redactionele criteria, optionele technieken en themavervangingstest vastgelegd. Geen onafhankelijke modelproef, echte kindtest, geïllustreerd boek of bewezen verkoopkwaliteit; leeftijd 3 nog niet rechtstreeks getest in schrijfronde. Fase 3 voldoende afgerond op ontwerpniveau; eerstvolgende fase 4 Visual Framework (nog niet uitgevoerd). Begin met fictieve karakterreferenties en stijl, test consistentie in meerdere scènes; vervolgens fase 5 volledig boek/proefdruk, daarna technische productie-engine. Geen nieuwe theoretische teksttest als blokkade voor beeldontwikkeling; tekst blijft revisieerbaar.

## Actuele projectstatus — Fase 3 gestart (13 december 2026)

Tobias heeft akkoord gegeven om fase 3 Editorial Framework te beginnen. Fase 2 is voorlopig afgesloten op ontwerpniveau; open voorwaarden en regelvalidatie blijven staan. [07 — Editorial Framework | V0.1 & eerste schrijfexperiment](07-editorial-framework.md) bevat bronnencheck, voorlopige zes beoordelingscriteria en twee complete tekstprototypes voor Sophie (acht spreads per verhaal, nog zonder illustraties). Volgende stap: Tobias leest beide verhalen hardop en kiest gemotiveerd zijn voorkeur, benoemt sterke en zwakke passage. Pas daarna zelfkritiek, methodevergelijking en revisie; niet voortijdig nieuwe regels vastleggen. Eén chat en twee versies, geen onafhankelijke gecontroleerde proef of kindtest. Geen engineering nu.

## Actuele projectstatus — Fase 2 interne stresstest afgerond (13 december 2026)

Tobias heeft de drie resterende analyses expliciet gedelegeerd aan AI: eerst onvolmaakte menselijke redenering simuleren, dan kritisch corrigeren, alleen nieuwe regels toevoegen als bestaande regels een concrete fout niet afvangen. **5/5 eerste handmatige Story Briefs** vastgelegd (Sophie en Noah met Tobias, Emma/Lucas/Levi AI-simulaties); 13 bestaande kandidaatregels handmatig aan positieve en negatieve voorbeelden getoetst, één nieuw technisch kandidaatprincipe PL-14 (profiel-/versie-integriteit, twee verschillende Lucassen en gecorrigeerde Levi-inzending). V0.2 consolideert naar bronnen/toestemming, emotionele geloofwaardigheid, relevantie/samenhang, ontbrekende input en experimentele opties. PL-12/13 blijven hypotheses, geen bewezen vereisten. Geen uitvoering van engine, onafhankelijk experiment, nieuwe wetenschappelijke validatie of complete boeken. Noah/Levi gebruiksmoment open, Levi ambigue wens open, visuele keuzes nog bevestigen. Fase 2 op ontwerpniveau gereed voor voorlopige beoordeling; nog niet automatisch afgesloten. Lees [06 — Personalization Logic | Working Draft V0.1](06-personalization-logic.md). Daarna fase 3 Editorial Framework: broncheck schrijf-/leeftijdscriteria, vergelijk daadwerkelijke verhaalversies met en zonder modulaire functies, houd regels minimaal en voeg alleen toe op concrete fouten/tegenvoorbeelden. Geen engineering nu.

## Actuele projectstatus — Fase 2 gestart (13 december 2026)

Tobias geeft voorlopig akkoord op vragenlijst V1.1 en vraagt verdere ontwikkeling via de feedbackloop. Fase 1 intern op ontwerpniveau afgesloten; echte ouderpilot en productvalidatie blijven open. Actieve fase: **2 — Personalization Logic**. Lees eerst [05 — Projectrapport | Fase 1 afgesloten, fase 2 gestart](05-projectrapport.md) en [06 — Personalization Logic | Working Draft V0.1](06-personalization-logic.md). Eerste opdracht: Tobias analyseert Sophie zelfstandig (3–5 belangrijkste inputs, motivatie, functies, grenzen/tegenstrijdigheden), AI geeft kritische feedback en logt de iteratie. Daarna Noah en overige cases. Geen manuscript, engineering of fase 3 vooraf. Oude statusblokken hieronder zijn historisch; deze update prevaleert. Roadmap 0–9 en bewijsgrenzen staan in rapport.

## Actuele projectstatus — vijf interne vragenlijsttests en V1.1 (13 december 2026)

Fase 1: 5/5 fictieve gevallen geanalyseerd (Levi interactief door Tobias; Emma, Noah, Sophie en Lucas handmatige AI-desk-simulaties met vage, ontbrekende en tegenstrijdige antwoorden). V1.1 kandidaatversie, vijf schermen, 18 vraaggroepen inclusief conditionele/optionele stappen, inputbeleid en handmatige regressiecheck staan onderaan [Personalization Questionnaire](04-personalization-questionnaire.md). Belangrijkste verbeteringen: gebruiksmoment expliciet, neutrale gezinsrollen, concrete babykennis, ouderobservatie versus verwachting, exclusieve opties, optionele gerichte verduidelijking, visuele preview, volledig aanpasbaar overzicht. Geen verplichting ieder gat te vullen. V1.1 niet goedgekeurd of commercieel gevalideerd; geen werkende UI, volledige boeken of gemeten conversie. Eerst Tobias' voorlopige beoordeling; daarna voorgesteld Fase 2 Personalization Logic (story brief, bronstatus en prioriteiten), vervolgens handmatig volledig testboek. Geen engineering nu.

## Actuele projectstatus — vragenlijsttest 01 (13 december 2026)

Fase 1: 1 van 5 geplande fictieve profielen doorlopen. Levi (4, zusje op komst, nog niet geïnformeerd) is door Tobias in vijf prototype-schermen ingevuld. Volledige brondata, 11 bevindingen, wijzigingsvoorstellen en mini story brief staan onderaan [Personalization Questionnaire](04-personalization-questionnaire.md). Belangrijkste open punten: gebruiksmoment/verhaalperiode, concrete kennis van baby's, ontbrekende visuele kenmerken, volledige bevestiging, gezinsvorm zonder defaults, bevestiging van ambigue ouderwensen. AI voert resterende vier fictieve desk-tests uit zoals afgesproken; daarna consolideren naar V1.1 en beoordelen. Geen echte klantvalidatie, gemeten invultijd, CRO-resultaten of volledig testboek. Geen engineering.

## Actuele projectstatus — 13 december 2026 (laatste update)

Fase 1 — Personalization Questionnaire: V1 evidence-informed concept staat onderaan [04 — Personalization Questionnaire | Working Draft V0.2](04-personalization-questionnaire.md). Tobias heeft de volledige vragenlijstontwikkeling expliciet gedelegeerd aan AI; dit wijzigt het eerdere hervatpunt voor deze taak. 13 kernvraaggroepen, conditionele/optionele verrijking, bronnen, bewijsgrenzen en pilotplan. Niet definitief of getest. Eerst V1 beoordelen, vijf fictieve profielen doorlopen, itereren. Geen engineering of nieuwe fase starten. Projectinstructies blijven gelden: objectief toetsen, niet klakkeloos bevestigen, hypotheses scheiden van bewijs, Tobias houdt regie.

[00 — Project Instructions | Gefaseerd leren & ontwikkelen](00-project-instructions.md)

[04 — Personalization Questionnaire | Working Draft V0.2](04-personalization-questionnaire.md)

## Projectdoel

Een kwalitatief, gepersonaliseerd kinderboekenmerk ontwikkelen rond belangrijke levensgebeurtenissen. Eerste thema: een nieuw broertje of zusje. Eerst behoeften en schrijfkwaliteit valideren; daarna automatisering en webshop.

## Roadmap — actuele werkwijze

- [x] Consumer Research — voorlopig afgerond, kwalitatieve inzichten; commerciële validatie open.
- [ ] Fase 1 — Personalization Questionnaire (actief)
- [ ] Volgende fase — samen bepalen na afronding fase 1.

Eerdere roadmap (historisch referentiekader, geen vaste volgorde): Children's Literature Research, Child Development Research, Editorial Framework, Product Design, Prototype Development, Product Validation, Automation & Development. Uitgebreide analyse van tien boeken door Tobias geschrapt; beknopte desk research staat in het Blueprint. Unit economics en technische voorstellen zijn voorlopig.

## Onderzoeksmethode

Tobias doet een eerste analyse en formuleert hypotheses; AI helpt kritisch beoordelen en aanvullend onderzoek uitvoeren. Scheid letterlijke bronobservaties, interpretaties, hypotheses, tegenbewijs en productimplicaties. Een thread is geen representatieve steekproef. Vermijd therapeutische claims zonder bewijs.

## Huidige fase

Fase 1 — Personalization Questionnaire, V0.3 (werkversie; laatste aanvullingen onderaan het vragenlijstdocument). Tobias denkt zelfstandig na over de noodzakelijke input; AI beoordeelt en geeft kleine hints. Nog geen implementatie. Lees bij hervatting eerst [00 — Project Instructions | Gefaseerd leren & ontwikkelen](00-project-instructions.md) en [04 — Personalization Questionnaire | Working Draft V0.2](04-personalization-questionnaire.md).

## Eerstvolgende mijlpaal

Actueel: emotionele belevingswereld. Eerste kandidaatvraag van Tobias: 'Hoe lijkt je kind nu om te gaan met de komst van de nieuwe baby?' Eerste optie: boos of gefrustreerd. Laat hem bepalen of hij gevoel of observeerbaar gedrag wil uitvragen en daarna herformuleren. Interesses en routines zijn besproken; definitieve formuleringen en verplicht/optioneel blijven open. Vragenlijst pas afsluiten na bespreking van ontbrekende input, uitzonderingen, overlap en frictie.

## Besluit ontwikkelmethode — 13 december 2026

## Verdieping ontwikkelstrategie — 13 december 2026

Tobias wil op de roadmap blijven, serieus een onderscheidend systeem bouwen en actief meedenken bij elk onderdeel. Hij wil geen generieke alles-in-één AI-generator. Zijn voorkeur is een systeem met afgebakende, onafhankelijk werkende en geverifieerde agents en systematische verbetering op basis van klantfeedback. Dit is een gewenste richting, geen bewijs dat meer agents beter zijn. Prijzen en digitale upsells blijven te toetsen; nu geen prijsdiscussie.

### Voorgestelde vervolgro admap (indicatief; volgende fase steeds samen vaststellen)

| Fase | Resultaat | Bijdrage Tobias |
| --- | --- | --- |
| 1 — Personalization Questionnaire (actief) | Getoetste vragenlijst, inputvereisten en uitzonderingen | Zelf vragen en motivatie bedenken, beoordelen en testen. |
| 2 — Personalization Logic | Regels voor welke input welke functie krijgt in verhaal of beeld | Zelf fictieve profielen analyseren en prioriteiten bepalen. |
| 3 — Editorial Framework | Eigen schrijf- en verhaalstandaard, voorbeelden en afkeurcriteria | Verhalen kritisch lezen, keuzes maken en onderbouwen. |
| 4 — Visual Framework | Eigen stijl, personagereferenties en visuele continuïteitscriteria | Creatieve richting en vergelijking van illustraties. |
| 5 — Handmatige productieproef | Volledig testboek en log van stappen, fouten en revisies | Zelf de stappen doorlopen, beoordelen waar specialisatie nodig is. |
| 6 — Workflow & Agent Design | Afgebakende verantwoordelijkheden, gedeelde goedgekeurde feiten, controles, outputcontracten | Per taak bepalen waarom deze nodig is; technische uitleg van AI. |
| 7 — Implementatie & evaluatie | Werkende productie-engine met meetbare kwaliteit en kosten | Tests uitvoeren, output beoordelen, verbeteringen prioriteren; AI helpt code bouwen. |
| 8 — Productvalidatie & pilot | Ouderfeedback, proefdruk, betalingsbereidheid, echte kosten | Klanten spreken, feedback analyseren, commerciële keuzes. |
| 9 — Integratie & gecontroleerde groei | Webshop/fulfilment en versieerbare verbetercyclus | Beslissen op basis van meetgegevens. |

Dit is een voorstel voor samenhang en planning; volgorde en scope mogen wijzigen op basis van wat we leren. Geen vaste agenttelling of technische stack goedgekeurd. Kleine productproeven en feedback mogen eerder plaatsvinden; geen maanden onderzoek zonder tastbaar resultaat.

### Kwaliteits- en leerprincipes

Onafhankelijke rollen betekent gescheiden instructies, verantwoordelijkheden en beoordelingen, niet dat alle noodzakelijke context wordt afgeschermd. Iedereen werkt met dezelfde relevante, goedgekeurde feiten en versies. Controleer waar mogelijk met gewone code; AI-beoordeling is niet foutloos. Vergelijk een eenvoudige baseline met gespecialiseerde workflows op menselijk beoordeelde kwaliteit, kosten, doorlooptijd en foutdetectie. Voeg alleen een rol toe wanneer de bijdrage aannemelijk en toetsbaar is.

Klantfeedback verbetert het systeem niet vanzelf. Log fouten en feedback, onderscheid smaak van daadwerkelijke fouten, formuleer een verbeterhypothese, wijzig instructies/regels gecontroleerd, herhaal vaste fictieve tests en laat pas daarna een nieuwe versie toe. Gebruik geen echte kinderdata voor tests/training zonder passende privacygrondslag en toestemming waar vereist. Menselijke controle in de pilot. Geen claim van bewezen concurrentievoordeel.

### Hervatpunt

Fase 1 blijft actief. Interesses als herkenningsdetail zijn door Tobias geaccepteerd; precieze formulering, maximumaantal en verplicht/optioneel zijn nog niet bevestigd. Rond dat blok af en ga daarna naar emotionele belevingswereld. De vier dimensies gevoelens, verwachtingen, begrip en specifieke zorgen moeten afzonderlijk kunnen worden vastgesteld. Laat Tobias eerst zelf voorstellen maken en motiveer feedback. Geen engineering nu.

Tobias wil zelf leren nadenken, niet de keuzes uitbesteden. AI geeft objectieve feedback en technische uitleg, geen kant-en-klare oplossing vooraf. Eerdere multi-agentarchitectuur, agentrollen, technologiekeuzes en prijzen blijven hypotheses/voorstellen. Niet automatisch implementeren. De bestaande onderzoeksdocumenten blijven behouden.

Inline database: [01 — Consumer Research](01-consumer-research.md) (data source: collection://43411982-eef4-810e-8fd2-000b3bacabf0)

[02A — Evidence Register | Raw Data](02a-evidence-register-raw-data.md)

[02B — Validation Report | Evidence & Premium Pricing](02b-validation-report.md)

[03 — AI Book Production System | Technical & Editorial Blueprint V1](03-ai-book-production-system-blueprint.md)

[05 — Projectrapport | Fase 1 afgesloten, fase 2 gestart](05-projectrapport.md)

[06 — Personalization Logic | Working Draft V0.1](06-personalization-logic.md)

[07 — Editorial Framework | V0.1 & eerste schrijfexperiment](07-editorial-framework.md)

[08 — Visual Framework | Working Draft V0.1](08-visual-framework.md)

[09 — Webshop & Hero | Shopify-implementatie Dear Chapter](09-webshop-en-hero-shopify.md)
