"""De providerlaag: interfaces van taal-, beeld- en beoordelingsmodellen, mocks, prijzen en instellingen.

Importeert alleen de standaardbibliotheek en Pillow, nooit core, engine, orchestrator of lab (ontwerp §1.2).

| Module | Wat erin staat |
|---|---|
| ``types`` | vragen, antwoorden, ``ProviderError``, ``request_summary``/``request_hash``, het invoerblok van een mock |
| ``base`` | de interfaces ``TextProvider``, ``ImageProvider``, ``VisionProvider`` |
| ``mock`` | de mock-providers (gesimuleerd; nooit netwerk, nooit kosten) |
| ``painter`` | de mockschilder: herkenbare proefbeelden met "MOCK – geen echte illustratie" |
| ``faults`` | gescripte fouten voor de mock-modus |
| ``pricing`` | prijstabel, schattingen (bovengrenzen) en werkelijke kosten |
| ``settings`` | omgeving en ``.env``, de schakelaar voor betaalde aanroepen, de controle van sleutels |
| ``testing`` | ``no_network`` (slot op het netwerk) en ``ScriptedGateway`` (nep-gateway voor stap-tests) |

Echte adapters (``claude.py``, ``google_image.py``, ``classify.py``) komen later (pakket SV2) en zijn er nog niet.
Dit bestand importeert bewust niets, zodat ``import kinderboek.services.types`` licht blijft.
"""
