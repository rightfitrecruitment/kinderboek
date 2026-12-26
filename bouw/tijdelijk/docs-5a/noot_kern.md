- **Kern (V2-KERN).** Migratie 0007 is het volledige voorbeeld van §17.5. Strenger dan daar staat: `plate_key` staat altijd in
  hoofdletters; een sleutel houdt voorgoed de kamer, kijkhoek en stand van de eerste import (`living` + `room_whole` en
  `living_room` + `whole` geven dezelfde sleutel: wie het eerst komt, houdt hem); een trigger weigert elk besluit van de engine
  over het gezinsportret, ook afkeuren, en ook als hetzelfde bestand onder een andere sleutel staat. Een verplichte naam moet
  zichtbare tekens hebben, en `engine:` achter onzichtbare tekens telt ook als de engine; dat geldt nu ook voor merkmasters en
  referenties. `set_reference_status_in(conn, reference_id, status, *, decided_by, note="")` legt een besluit vast binnen de
  transactie van een stap.
