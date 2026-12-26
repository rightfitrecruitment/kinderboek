### {DATUM_KORT} — ronde 5a gebouwd, gecontroleerd en samengevoegd

- **Vier pakketten tegelijk**, elk in een eigen werkkopie en daarna door een onafhankelijke controleur nagekeken:
  - V2-STD (`{COMMIT_STD}`): vragenlijst 1.2 met 49 velden en 12 plaatjeslijsten, stijlprofiel, prijzen, en de zes
    testgezinnen in versie 1.2. {RONDES_STD};
  - V2-KERN (`{COMMIT_KERN}`): migratie 0007 en `core/rooms.py` voor de kamerplaten, de nieuwe masters, en het gezinsportret
    dat alleen een mens een status geeft. {RONDES_KERN};
  - V2-BEELD (`{COMMIT_BEELD}`): `rooms@0.1` (5 kamers, 11 kamerplaten, 2 avondversies en papier), de keuze van de kijkhoek,
    het schildervlak en het terugplakken. {RONDES_BEELD};
  - V2-OPM (`{COMMIT_OPM}`): de boekvorm Standaard V2, het scherm ervoor, het voorbeeldboek en "geen oordeel is stop".
    {RONDES_OPM}.
- **Samengevoegd** in {COMMIT_INTEGRATIE}. Daarbij voerde de lead nog drie wijzigingen door die tijdens de bouw nodig
  bleken (`bouw/rondes/r5a/lead_wijzigingen.py`): een schildervlak voor de slapende baby in het bedje, het uiterlijk van
  iedereen in het boek is een verplichte vraag, en een derde master (VIS-S03, de stijl van dichterbij).
- **Gemeten na het samenvoegen**, op Linux met Python 3.13.18:
  - de volledige suite: {N_TOTAAL} geslaagd ({N_NIEUW} nieuw);
  - de geparkeerde stresstests: {PARK_OK} geslaagd, {PARK_X} verwacht-falend, 0 mislukt. De ene stresstest die op een
    nieuwere SQLite misging, is door V2-KERN hersteld;
  - `python -m kinderboek.demo_v2` en `demo_book` werken; alle bladzijden van het nieuwe voorbeeldboek zijn bekeken.
{SAMENHANG}
- **Ontwerp voor ronde 5, 6 en 7.** Hoofdstuk 18 van het ontwerp zegt hoe elke stap verandert door Standaard V2. De
  pakketkaarten en aanwijzingen van die ronden zijn erop herschreven en door tweede lezers nagekeken.
- **Keuzes van de lead die de eigenaar kan terugdraaien** staan in ontwerp §18.17. In de standaarden staan de voorstellen
  als voorstel gemarkeerd: de keuzelijsten met plaatjes, de tekst van het colofon en de plekken in de kamers.
- **Niet gedaan:** geen echte koppeling, geen echte kamerplaat, geen betaalde aanroep. Alle beelden zijn proefbeelden.
{MODELWISSEL}
