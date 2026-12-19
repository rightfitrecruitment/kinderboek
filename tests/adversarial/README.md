# Geparkeerde stresstests

Deze tests zijn automatisch geschreven om de kern met randgevallen te belasten. Ze horen niet bij de
gewone testronde: `python -m pytest` slaat deze map over. Bewaren (zie CLAUDE.md).

- Draaien: `python -m pytest tests/adversarial`
- Stand op 19 december 2026, na de analyse van ronde 2 en de onafhankelijke controle daarvan: 284
  geslaagd, 80 verwacht mislukt (`xfail`), 0 mislukt, ongeveer anderhalve minuut. Elke test is uitgezocht
  in `docs/ADVERSARIAL-ANALYSE.md`.
- Er zijn twee soorten `xfail`:
  - reden **"BUG: ..."** (65 gevallen): een echt gebrek dat nog bestaat. Nagelopen met `--runxfail`: elk
    van deze tests faalt nog precies om de reden die erbij staat. Ze staan onder "Nog open" in de analyse.
  - reden **"VERWACHTING ACHTERHAALD (514ce39): ..."** (15 gevallen): de test verwacht iets wat een bewuste
    regel uit ronde 1 verbiedt. De test zelf is niet veranderd. De reden noemt de regel en de test die
    dezelfde bewering nu doet langs een route die de regel wel toestaat.
- Wordt een "BUG"-punt opgelost, dan meldt pytest dat de test onverwacht slaagt (XPASS; dat telt als
  mislukt). Kijk dan of de test echt het opgeloste gedrag test, haal de markering weg en werk de analyse bij.
- Een markering "VERWACHTING ACHTERHAALD" gaat alleen weg als de regel zelf verandert. Dat beslist de
  eigenaar.
- Een test wordt nooit verwijderd of afgezwakt om de suite groen te krijgen.
