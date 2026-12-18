# Opdracht: Dear Chapter — Autonomous Production Engine Implementation

> Letterlijke tekst van de opdracht van de eigenaar (18-12-2026). Niet wijzigen; de voortgang staat in
> `docs/IMPLEMENTATIELOGBOEK.md`.


Je hebt de Full Repository & Production Readiness Audit van 18 december 2026 afgerond. Je begint nu met de daadwerkelijke implementatie van de ontbrekende functionaliteit.

1. Hoofdopdracht

Ontwikkel de bestaande Dear Chapter-productie-engine zelfstandig door tot een volledig geautomatiseerd systeem dat vanuit een bevestigde vragenlijstinzending een compleet gepersonaliseerd kinderboek produceert en dit ter beoordeling aan de gebruiker voorlegt.

De gewenste productieketen:

1. Questionnaire intake.
2. Inputvalidatie.
3. Personalisatieanalyse.
4. Story Brief.
5. Story Bible.
6. Manuscriptgeneratie.
7. Onafhankelijke redactionele controle en revisie.
8. Storyboard.
9. Karakter- en wereldreferenties.
10. Promptgeneratie.
11. Illustratie- en kaftgeneratie.
12. Onafhankelijke visuele kwaliteitscontrole.
13. Automatische correcties en regressiecontrole.
14. Deterministische boekopmaak.
15. Integrale boekcontrole.
16. AWAITING_HUMAN_REVIEW.
17. Menselijke feedback, automatische revisie of definitieve goedkeuring.

De gehele normale route tot stap 16 moet zonder menselijke tussenkomst verlopen.

Je opdracht is implementeren, testen, integreren en verifiëren. Niet opnieuw uitsluitend een plan of architectuurvoorstel opleveren.

2. Werkwijze en autonomie

Gebruik je eigen audit van 18 december als technische uitgangspositie en de bestaande Notion-documentatie als inhoudelijke bron.

Lees in ieder geval opnieuw de relevante vastgestelde specificaties:

* Master Production Standard & Handover V1.1.
* Questionnaire V1.1.
* Personalization Logic.
* Editorial Framework V1.0.
* Visual Framework.
* Cover Design Framework.
* Technical & Editorial Blueprint.

Behoud alle bestaande relevante functionaliteiten.

* Gebruik de bestaande Python-codebase, SQLite-database, centrale backend, PDF-engine en Streamlit Lab.
* Bouw geen parallelle applicatie.
* Introduceer geen onnodige microservices of nieuwe architectuurlagen.
* Neem zelfstandig omkeerbare technische beslissingen.
* Test iedere grote wijziging voordat je doorgaat.
* Houd een persistent implementatielogboek bij in de repository, zodat een volgende sessie zelfstandig kan hervatten.
* Maak tussentijdse commits per logisch afgerond onderdeel, zonder bestaande Git-historie te herschrijven.
* Stop niet na het afronden van één onderdeel. Ga zelfstandig door met de volgende noodzakelijke taak.

Vraag alleen om menselijke input wanneer een beslissing werkelijk niet verantwoord zelfstandig genomen kan worden, of wanneer credentials, ontbrekende bronbestanden, financiële toestemming of externe gegevens nodig zijn.

Als een dergelijke afhankelijkheid ontbreekt, implementeer alle overige onafhankelijke functionaliteit gewoon verder.

3. Voorlopige implementatiekeuzes

De elf open beslissingen uit de audit worden als volgt behandeld:

* Beeldmodel: Nano Banana als eerste testkandidaat, via een verwisselbare adapter. Verifieer exacte beschikbare model-ID’s, API-mogelijkheden en instellingen tegen de actuele officiële documentatie.
* Taalmodel: Claude als eerste schrijfkandidaat, met afzonderlijke configureerbare redactionele beoordelingsaanroepen.
* Visuele beoordeling: verwisselbare multimodale provider.
* Budgetten: configureerbaar per project en generatiepoging. Betaalde aanroepen standaard uitgeschakeld. Voor mock-tests gelden nul externe kosten.
* Maximale generatiepogingen: voorlopig drie, configureerbaar.
* Lettertype: EB Garamond, mits correct gelicentieerd en beschikbaar; 20 pt als proefbasis.
* Tekstkleur: #503C2C.
* Boeklayout: 21 × 21 cm per pagina, 2:1-spreads, warme ivoorzone links, illustratie rechts met natuurlijke geschilderde overgang.
* Boekomvang: configureerbaar, 24 fysieke pagina’s als eerste werkdoel. Verwar fysieke paginatelling niet met het aantal verhaalspreads. Voeg geen geforceerde verhaaltekst of betekenisloze pagina’s toe om een drukformaat te vullen.
* Intakecontract: Questionnaire V1.1.
* Hosting: behoud de lokale ontwikkelomgeving.
* Privacy: uitsluitend fictieve gegevens in ontwikkel- en acceptatietests.
* Print: geen automatische bestellingen of externe verzending.
* Masterreferenties: bereid import, versiebeheer en vrijgave voor. Gebruik geen vervangende afbeelding alsof deze de originele VIS-S01 of VIS-L01 is.

Dit zijn omkeerbare technische werkdefaults, geen definitief goedgekeurde commerciële beslissingen.

4. Eerst: integriteit van de bestaande backend

Los de relevante beveiligings-, gegevensintegriteits- en vrijgaveproblemen uit je audit op voordat autonome productie definitieve output kan vrijgeven.

Minimaal:

* Herstel beschadigde bestanden bij een correcte herimport.
* Weiger ongeldige leeftijden en ongeldige veldtypen.
* Dwing geldige project-, prompt- en beeldstatusovergangen af.
* Voorkom dat een afgekeurd beeld opnieuw geselecteerd of vrijgegeven wordt zonder geldige nieuwe beoordeling.
* Blokkeer definitieve export bij ernstige open fouten of afgekeurde beoordelingen.
* Voorkom ongevalideerde of vervalste exportrecords.
* Bescherm historische versies binnen de vastgestelde bewaartermijnen, inclusief tegen INSERT OR REPLACE waar technisch van toepassing.
* Bescherm projectisolatie ook op databaseniveau waar mogelijk.
* Registreer tegengehouden exportpogingen.
* Zorg voor back-ups van zowel database als bijbehorende bestanden en controleer herstelbaarheid.

Voeg regressietests toe voor de werkelijk aangetoonde fouten.

Behoud bestaande tests voor ongewijzigd gedrag. Als eerder getest gedrag bewust wordt aangescherpt, update de betreffende tests met een concrete motivering. Verlaag geen kwaliteitsstandaarden om tests groen te krijgen.

5. Centrale Production Orchestrator

Implementeer een duurzame orchestrator boven de bestaande backend.

De orchestrator beheert:

* Productiejobs en afzonderlijke productiestappen.
* Invoer- en uitvoerversies.
* Afhankelijkheden.
* Statusovergangen.
* Pogingen en time-outs.
* Kosten en budgetten.
* Foutregistratie.
* Hervatting na crashes.
* Verouderde artefacten.
* Review en vrijgave.

Gebruik minimaal equivalente statussen voor:

* QUEUED
* RUNNING
* NEEDS_INPUT
* BLOCKED
* AWAITING_HUMAN_REVIEW
* REVISION_REQUESTED
* APPROVED
* COMPLETED

De workflow moet duurzaam kunnen wachten op menselijke review zonder actief een AI-sessie open te houden.

Bij hervatting mag reeds succesvol afgerond werk niet opnieuw worden uitgevoerd.

Gebruik idempotency op basis van een unieke inzending of orderidentiteit en intakeversie. Twee verschillende orders met dezelfde inhoud mogen niet per ongeluk samengevoegd worden.

Houd rekening met onzekere uitkomsten van externe provider-aanroepen. Claim geen garantie op exact één betaalde aanroep wanneer een provider geen betrouwbare idempotency of statusopvraag ondersteunt.

6. Intake en personalisatie

Implementeer alle relevante vraaggroepen uit Questionnaire V1.1 als versiegebonden contract.

Ondersteun:

* Gezinssamenstelling en gezinsrollen.
* Leeftijd en naam.
* Babyfase en bekendheid met de gebeurtenis.
* Broertje, zusje of onbekend geslacht.
* Ouderobservaties en interpretaties.
* Gevoelens, verwachtingen en begrip.
* Interesses, dagelijkse routines en persoonlijke eigenschappen.
* Ouderdoelen.
* Expliciete voorkeuren en uitsluitingen.
* Visuele kenmerken.
* Onbekende en ontbrekende gegevens.

Bewaar oorspronkelijke input en herkomst per relevant persoonlijk feit.

Implementeer Personalization Logic PL-01 t/m PL-14 overeenkomstig de actuele documentatie. Behandel experimentele opties niet als verplichte regels.

Genereer automatisch een gestructureerde Story Brief en versiegebonden Story Bible.

De engine moet minimale én uitgebreide input aankunnen. Onbekende persoonlijke feiten mogen niet worden verzonnen als werkelijke feiten.

Alleen wezenlijke onduidelijkheden mogen productie blokkeren. Gebruik waar verantwoord neutrale creatieve oplossingen.

7. Autonomous Story Engine

Implementeer de volledige verhaalproductie:

1. Narratieve conceptvorming vanuit de Story Brief.
2. Manuscriptgeneratie.
3. Onafhankelijke redactionele beoordeling.
4. Gerichte revisie.
5. Integrale herbeoordeling.
6. Vastlegging van een versiegebonden manuscript.

Gebruik de zes bestaande redactionele criteria:

* Leesplezier.
* Nieuwsgierigheid.
* Samenhang en thematische functie.
* Voorleeskwaliteit.
* Natuurlijke personalisatie.
* Emotionele en ontwikkelingsgeloofwaardigheid.

Voer ook de themavervangingstest uit.

Gebruik de bestaande leeftijdsprofielen als configureerbare streefwaarden, niet als blind toegepaste harde normen.

De schrijver en beoordelaar moeten afzonderlijke instructies en verantwoordelijkheden hebben. De beoordelaar mag niet uitsluitend vertrouwen op de eigen kwaliteitsinschatting van de schrijver.

Begrens revisierondes en leg alle bevindingen en versies vast.

Illustratieproductie mag pas beginnen nadat de interne redactionele kwaliteitscontrole is gepasseerd en een specifieke manuscriptversie is vastgelegd.

8. Autonomous Visual Production Engine

Dit is de belangrijkste productinhoudelijke prioriteit.

Implementeer achtereenvolgens:

Storyboard

Vertaal het volledige manuscript automatisch naar gestructureerde scene briefs.

Elke scène bevat minimaal:

* Narratieve functie.
* Locatie en tijdlijn.
* Personages.
* Handelingen en emoties.
* Lichaamstaal en blikrichting.
* Camerastandpunt en compositie.
* Relevante objecten.
* Locked elements.
* Intended changes.
* Tekstzone en layouttype.
* Eventueel gepersonaliseerd paginaornament.

Personages, stijl en omgeving moeten consistent blijven, terwijl scènes visueel voldoende van elkaar verschillen.

Reference Engine

Ontwikkel één referentiesysteem met expliciete rollen voor:

* Style master.
* Layout master.
* Character references.
* Location references.
* Object references.
* Relevante eerdere illustraties.

Referentiebeelden moeten een herkomst, versie, hash, goedkeuringsstatus en expliciete gebruiksrol hebben.

Ontwikkel automatische generatie van karakterreferenties en relevante wereldreferenties binnen ieder project.

Bewaar automatisch goedgekeurde projectreferenties als voorlopige canon. Globale merkmasters mogen niet autonoom worden vervangen of gepromoveerd.

Promptcompiler

Implementeer één centrale, versiegebonden promptcompiler zoals beschreven in de Master V1.1.

Dezelfde compiler moet worden gebruikt door het Lab en de automatische productie-engine.

Concrete prompts mogen geen open placeholders bevatten.

Leg promptmanifesten, gebruikte referenties, modelinstellingen, configuratieversies en manuscriptversies vast.

Illustratiegeneratie

Genereer automatisch de afzonderlijke spreads en een speciaal ontworpen kaft.

Gebruik artwork-only generatie als standaard. Het beeldmodel mag niet verantwoordelijk zijn voor de definitieve verhaaltekst of typografie.

Maak een configureerbare beeldadapter voor Nano Banana en een voorspelbare mock-adapter. Implementeer de echte providerinterface, authenticatie, aanvraagopbouw, afbeeldingsverwerking, foutafhandeling en responsvalidatie ook wanneer credentials nog ontbreken.

Controleer de werkelijke aspectratio, resolutie en veilige tekstzone van output. Neem nooit zonder verificatie aan dat een provider exact 2:1 of voldoende resolutie ondersteunt.

9. Multilevel Visual Quality Assurance

Implementeer alle relevante kwaliteitsregels VS01–VS10, CV01–CV12 en QA-NEW01–06.

Maak onderscheid tussen deterministische controles en beoordelingen die een multimodaal model vereisen.

Individuele illustratie

Controleer:

* Identiteit en leeftijd.
* Anatomie.
* Artistieke schildertechniek.
* Referentieovereenkomst.
* Verhaalinhoud.
* Compositie.
* Licht en kleur.
* Tekstzone.
* Technische kwaliteit.

Vergelijkende beoordeling

Vergelijk iedere illustratie met:

* De relevante stijlmaster.
* De karakterreferenties.
* Relevante eerder en eventueel later gegenereerde scènes.
* Terugkerende locaties en objecten.

Detecteer ongewenste stijlverschuivingen en vrijwel identieke composities. Maak onderscheid tussen bedoelde veranderingen en fouten.

Integrale boekreview

Beoordeel alle illustraties, de kaft en het manuscript als samenhangend geheel.

Gebruik waar nodig overlappende beeldgroepen en een samenvattende integrale beoordeling.

Automatische revisie

Bij een concrete tekortkoming:

1. Identificeer de fout en relevante referenties.
2. Bepaal de omvang van de noodzakelijke correctie.
3. Genereer een gerichte revisie.
4. Controleer of het oorspronkelijke probleem is opgelost.
5. Controleer of de revisie geen nieuwe problemen veroorzaakt.
6. Herhaal binnen de ingestelde poging- en budgetgrenzen.

Een blokkerende fout mag nooit door een willekeurige totaalscore worden gecompenseerd.

Registreer ook false positives en false negatives wanneer menselijke labels beschikbaar komen. Bouw een regressieset met positieve en negatieve voorbeelden.

Maak expliciet onderscheid tussen bewezen QA-functionaliteit en onbewezen trefzekerheid bij echte beelden.

10. Deterministische opmaak

Pas de bestaande PDF-engine aan de Master Production Standard aan.

* Klassieke serif.
* Donker chocoladebruine tekst.
* Linkeruitlijning.
* Warme ivoorzone.
* Consistente marges en regelafstanden.
* Stabiele lettergrootte per boek.
* Natuurlijk geïntegreerde illustratie.
* Veilige vouw- en snijzones.
* Afzonderlijk ontworpen kaft.
* Exacte manuscripttekst.

Verwijder automatische ongewenste terugval op bestaande binnenillustraties als kaft.

Maak onderscheid tussen:

1. Een volledige digitale review-PDF die vóór menselijke goedkeuring beschikbaar is.
2. Een definitief vrijgegeven boekbestand.
3. Een drukklaar bestand waarvoor bevestigde drukspecificaties vereist zijn.

Laat de gebruiker niet eerst drukmaten bevestigen om een digitaal boek te kunnen beoordelen.

11. Human Review in het bestaande Lab

Gebruik bestaande schermen waar mogelijk.

De gebruiker moet vanuit één productieoverzicht kunnen zien:

* Intake en personalisatie.
* Productiestatus.
* Gegenereerd manuscript.
* Volledig boek.
* Afzonderlijke illustraties en kaft.
* AI-bevindingen.
* Alle revisies.
* Kosten en verwerkingstijd.

Maak goedkeuring en gerichte afkeuring mogelijk.

Bij menselijke feedback moet de engine zelfstandig:

* De feedback structureren.
* De relevante stap opnieuw uitvoeren.
* Afhankelijke artefacten ongeldig maken indien noodzakelijk.
* Gerichte revisies uitvoeren.
* De kwaliteitscontrole herhalen.
* Het boek opnieuw samenstellen.
* Terugkeren naar AWAITING_HUMAN_REVIEW.

Een tekstuele wijziging die andere scènes beïnvloedt mag niet blind als een geïsoleerde beeldcorrectie worden behandeld.

Goedkeuring geldt uitsluitend voor de exacte beoordeelde versie van het boek. Een wijziging na goedkeuring vereist herbeoordeling van de getroffen versie.

12. Gecontroleerde systeemverbetering

Maak onderscheid tussen:

* Feedback op één persoonlijk boek.
* Feedback die mogelijk wijst op een algemene systeemtekortkoming.

De tweede categorie wordt opgeslagen als kandidaatverbetering.

Geen enkele menselijke opmerking mag zonder gecontroleerde tests automatisch globale prompts, productieregels, merkmasters of productiestandaarden wijzigen.

Versiebeheer, regressietests en expliciete vrijgave blijven verplicht voor algemene productieconfiguraties.

13. Integratiecontract

Maak een stabiele ingang voor bevestigde vragenlijstinzendingen, bruikbaar vanuit het Lab en later vanuit Shopify.

Ontwikkel alle noodzakelijke interne interfaces voor intake, jobstatus, review, revisie en output.

Implementeer en test het contract zonder afhankelijk te zijn van een live webshop.

Voer geen echte bestellingen, deployments, betalingen of drukorders uit.

14. Verplichte teststrategie

Bouw de volledige workflow eerst aantoonbaar werkend met mock-providers. Een mock-uitvoer moet altijd expliciet herkenbaar zijn als mock en mag nooit als echte illustratiekwaliteit worden gepresenteerd.

Gebruik minimaal Sophie, Noah, Emma, Lucas, Levi en Mila als fictieve testprofielen.

Test de volgende situaties:

* Volledig boek vanuit één vragenlijstinzending.
* Minimale versus uitgebreide personalisatie.
* Meerdere leeftijden en gezinssituaties.
* Onbekend babygeslacht.
* Wezenlijk ontbrekende of tegenstrijdige intakegegevens.
* Correcte verwerking van een gewijzigde intake.
* Onbekend of onbevestigd moment van bekendmaking van de baby.
* Redactionele afkeur en automatische revisie.
* Visuele afkeur en automatische revisie.
* Herhaalde providerfouten.
* Budgetoverschrijding.
* Procesonderbreking en hervatting.
* Dubbele inzending.
* Projectisolatie.
* Correcte afhankelijkheidsinvalidatie.
* Exacte transcriptie van manuscript naar PDF.
* Menselijke review en hernieuwde revisie.
* Blokkering van definitieve export zonder geldige goedkeuring.

Gebruik voor succesvolle end-to-end tests volledig bevestigde fictieve intakes. Gebruik de oorspronkelijke onopgeloste of tegenstrijdige profielen daarnaast als aparte blokkade- en verduidelijkingstests.

Draai ook de 335 bestaande tests en analyseer de eerder geparkeerde adversarial tests. Verlaag geen bestaande kwaliteitsstandaarden en verberg geen falende tests.

Voeg een reproduceerbare demonstratieopdracht toe waarmee de gebruiker vanuit één fictieve intake een complete mock-productie kan starten.

15. Definition of Done

Stop niet nadat alleen de datamodellen, interfaces of enkele mocks zijn gemaakt.

De implementatie is pas functioneel gereed wanneer:

* Een geldige fictieve vragenlijst rechtstreeks een productiejob start.
* Alle productiestappen automatisch en daadwerkelijk worden uitgevoerd via de bestaande backend.
* Een volledig manuscript, storyboard, referentiebibliotheek, kaft, illustraties en review-PDF ontstaan.
* De volledige productie automatisch eindigt in AWAITING_HUMAN_REVIEW.
* Fouten gecontroleerd worden afgehandeld.
* Feedback automatische revisie activeert.
* De workflow hervatbaar en versiegebonden is.
* De daadwerkelijke provideradapters geïmplementeerd en met gesimuleerde externe responses getest zijn.
* De gebruikersinterface de volledige productiestatus en reviewfunctionaliteit toont.
* De vereiste regressie- en end-to-end tests slagen.
* De volledige implementatie is gedocumenteerd.

Zodra de echte provideradapters zijn gebouwd, maar betaalde tests nog niet kunnen plaatsvinden, ga je door met alle overige werkzaamheden.

Voer geen betaalde API-calls uit zonder vooraf goedgekeurd budget. Vraag pas daarna om de noodzakelijke credentials, originele masterbestanden en financiële toestemming voor de echte acceptatieboeken.

Claim geen bewezen artistieke kwaliteit, productiekosten of drukgeschiktheid voordat daarvoor daadwerkelijke acceptatietests zijn uitgevoerd.

16. Eindrapportage

Lever na de implementatie:

* Overzicht van alle geïmplementeerde modules.
* Geactualiseerde requirements coverage matrix.
* Relevante commits en bestanden.
* Uitgevoerde tests en concrete resultaten.
* Demonstratie-instructies voor de autonome productieworkflow.
* Voorbeelden van productiejob, manuscript, illustratiemanifest en review-PDF.
* Resterende blockers en onzekerheden.
* Expliciet onderscheid tussen mock-verificatie en echte productieverificatie.
* Beknopte lijst van uitsluitend de handelingen die nog van de gebruiker worden vereist.

Werk zelfstandig totdat alle werkzaamheden die zonder aanvullende externe toegang, uitgaven of menselijke productbeslissingen mogelijk zijn, volledig afgerond en getest zijn.

Begin nu met de daadwerkelijke implementatie.

---

## Aanvullende randvoorwaarden van de eigenaar (18-12-2026, tijdens de uitvoering)

> Letterlijk overgenomen. Deze gelden naast de opdracht hierboven.

* Gebruik model-fallback uitsluitend bij technische onbeschikbaarheid of tijdelijke API-problemen, nooit om veiligheids- of privacybeperkingen te omzeilen.
* Registreer iedere modelwisseling, inclusief aanleiding en gebruikte modelversie.
* Laat de afzonderlijke agents elkaars implementaties onafhankelijk controleren voordat onderdelen worden geïntegreerd.
* Bewaak vooral de samenhang tussen modules en de volledige end-to-end productieketen.
* Rond alle onafhankelijke werkzaamheden af voordat je opnieuw om mijn input vraagt.
* Onderscheid voortdurend aantoonbaar werkende functionaliteit, gesimuleerde functionaliteit en nog onbewezen productkwaliteit.

De eigenaar hoeft geen nieuwe tussenliggende ontwerpvoorstellen goed te keuren.
