"""Genummerde SQL-migraties. Zie ``kinderboek.core.db`` voor hoe ze worden toegepast.

Regels:

- Bestandsnaam: ``NNNN_korte_omschrijving.sql``, doorlopend genummerd vanaf 0001.
- Een migratie die ooit op echte data is toegepast, wordt **nooit meer gewijzigd**.
  Een schemawijziging is altijd een nieuw bestand.
- Elk statement eindigt met een puntkomma aan het einde van een regel.
- Gebruik alleen ``--``-commentaar.
"""
