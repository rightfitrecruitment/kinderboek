"""Fouten die de kern bewust meldt.

De boodschappen zijn Nederlandstalig en bedoeld om direct aan de gebruiker te tonen.
Elke interface (nu het Lab, later een webshop of API) kan deze fouten opvangen en
zelf bepalen hoe ze worden weergegeven.
"""

from __future__ import annotations


class KinderboekError(Exception):
    """Basis voor alle fouten die de kern bewust meldt."""


class NotFoundError(KinderboekError):
    """Het gevraagde gegeven bestaat niet (of niet meer)."""


class ValidationError(KinderboekError):
    """De invoer is ongeldig; er is niets opgeslagen."""


class ConflictError(KinderboekError):
    """Iemand anders was eerder; er is niets opgeslagen.

    Bijvoorbeeld: de reservering (lease) van een productie is van een andere runner, of de stand
    veranderde intussen (een uitvoering die een ander al heeft afgerond). Opnieuw proberen met
    dezelfde gegevens helpt niet; eerst de nieuwe stand lezen.
    """
