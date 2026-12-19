# Lettertypen: Andika en EB Garamond

Een boek wordt gezet in één lettertypefamilie; welke, staat in de opmaak van het boek
(`font_family`). Beide families zijn vrij te gebruiken, mee te leveren en in PDF-bestanden in te
sluiten, ook commercieel (SIL Open Font License 1.1). De bestanden zijn **ongewijzigd** overgenomen.
Pas ze niet aan: de licentie stelt extra voorwaarden aan gewijzigde versies.

## Andika (de eerste boeken)

**Andika** van SIL International: een schreefloze letter die speciaal is ontworpen voor beginnende
lezers (duidelijke, eenvoudige lettervormen zoals kinderen ze leren schrijven). Bestaande boeken
blijven in Andika staan en zien er precies zo uit als altijd.

- Licentie: SIL Open Font License 1.1, zie `OFL.txt`.
- Bron: Google Fonts (familie "Andika", versie v27, opgehaald op 14-12-2026).
- Controlegetallen (SHA-256):
  - `Andika-Regular.ttf` `e794a92a4b70850ad694423d3e06ba90896eda53f06ccf6fafb6d34d538ea7d1`
  - `Andika-Bold.ttf` `04b4bea6d6d7bebf98f621c0869aa9009747787fc549159df1a9a3c0048d8d3f`
  - `Andika-Italic.ttf` `3cf683d4c0d4ab2eaa1eef06cd5692ba40b3a22321d302101f644c8d889e242f`

## EB Garamond (de Master)

**EB Garamond** van The EB Garamond Project Authors: een klassieke, goed leesbare schreefletter. Dit
is de letter van de Master (voorlopige keuze van de eigenaar; proefbasis 20 pt). De bestanden staan
in de map `eb_garamond/`.

- Licentie: SIL Open Font License 1.1, zie `eb_garamond/OFL.txt` (de licentietekst uit dezelfde bron,
  ongewijzigd; de copyrightregels daarin horen er volgens de licentie bij te blijven).
- Bron: `https://github.com/octaviopardo/EBGaramond12`, map `fonts/ttf` (de losse, statische
  TrueType-bestanden), stand `106a4a6d377987459ae5e68673a4570f13b957fb` van 27-03-2026, opgehaald op
  18-12-2026. In de bestanden zelf staat "Version 1.002" (cursief: "Version 1.001").
- Drie stijlen: gewoon, cursief en **halfvet (SemiBold)** als zwaarder gewicht voor titels. Vet (Bold)
  is voor een Garamond op titelgrootte te zwaar; halfvet is duidelijk een titel en blijft fijn.
- Controlegetallen (SHA-256):
  - `eb_garamond/EBGaramond-Regular.ttf` `2028dc06d3c130b4761693481436a32a8e35ed500bf58c25c53de004106125b8`
  - `eb_garamond/EBGaramond-Italic.ttf` `d4ad1d0a9390d26d6d3f176117a1d121441edb8c8632bfca52cfad084b9059cb`
  - `eb_garamond/EBGaramond-SemiBold.ttf` `ebf827a102983972abb2a1a3964afd5a7b79ca04f2ddd9e53917ce623cefdf2c`
  - `eb_garamond/OFL.txt` `058611bd968817d532cedeab6acaa055e882d365a88523df00e7917ad7a0f704`

Wat bij het toevoegen is gecontroleerd (en wat de tests blijven controleren):

- **insluiten mag**: in elk bestand staat `fsType = 0` (geen beperking op insluiten);
- **alle tekens voor Nederlands zijn er**, in alle drie de stijlen: letters met accent en trema (ook
  hoofdletters), de ij-ligatuur, enkele en dubbele aanhalingstekens (ook de lage), guillemets, het
  korte en het lange streepje, het beletselteken, het euroteken en de harde spatie;
- **kerning**: EB Garamond wordt gezet met de letterparen uit het lettertype zelf ("To", "Va" en
  "AV" sluiten aan; "f" en "i" krijgen lucht). `fonts.py` leest daarvoor de tabel uit het bestand; een
  test vergelijkt de uitkomst met een onafhankelijk zetprogramma (HarfBuzz, via Pillow). Ligaturen
  (één teken voor "fi" of "fl") worden níét gebruikt: in de PDF blijft elke letter een eigen teken, zodat
  de tekst precies de manuscripttekst blijft en doorzoekbaar is.

## Een ander lettertype gebruiken?

Zet de TTF-bestanden en de licentie in een eigen map hier, voeg de familie toe aan `FAMILIES` en `FACES`
in `kinderboek/engine/fonts.py` en aan `LAYOUT_FONT_FAMILIES` in `kinderboek/core/taxonomy.py`. Gebruik
alleen lettertypen waarvan de licentie insluiten in drukwerk toestaat, en laat de tests het controleren.
