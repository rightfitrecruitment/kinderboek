# Geparkeerde stresstests (niet nagekeken)

Deze tests zijn automatisch geschreven om de kern met randgevallen te belasten. Ze zijn **niet
nagekeken** en horen niet bij de gewone testronde: `python -m pytest` slaat deze map over.

- Draaien: `python -m pytest tests/adversarial`
- Stand op 14 december 2026: 268 geslaagd, 80 verwacht mislukt (`xfail`), 0 mislukt, ruim een halve minuut.
- Een `xfail` met de reden "BUG: ..." is een **vermoeden**, geen vastgestelde fout. De 80 gevallen
  horen bij ongeveer 38 verschillende vermoedens. Het gaat vooral om uitzonderlijke invoer, zoals
  NUL-tekens in een naam, een 16-bits PNG of twee reservekopieen binnen dezelfde seconde.
- Wordt zo'n punt opgelost, dan meldt pytest dat de test onverwacht slaagt. Haal de markering dan weg.

Deze map kan zonder gevolgen worden verwijderd.
