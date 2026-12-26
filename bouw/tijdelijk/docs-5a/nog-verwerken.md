# Nog te verwerken (na de lezers en de integratie)
- SV2 (r7): sleutel, base_url, organization en project altijd uitdrukkelijk meegeven aan de OpenAI-client (OPENAI_ORG_ID / OPENAI_PROJECT_ID in de omgeving zouden anders stil gelden); masker omzetten naar wat de dienst wil; de kamerplaat als eerste beeld; zelf bijsnijden naar 2:1; de beeldgrens (nu 14) is voor OpenAI niet nagekeken.
- Docs: spec 04 §2.3 (2:1), ontwerp §8.3 en §8.5 (paint_on_base, paint_outside_mask), §6.7 (sleutelpatroon van OpenAI), commentaar bij IMAGE_SIZES in §4.5 (bouwverslag V2-BEELD).
- KERN2 (r7): herstelt een gewone beeldimport (core/images.py) een bestand dat ook van een master of kamerplaat is, dan krijgt die master of plaat geen logregel file.repaired; en de engine kan het gezinsportret nog opbergen (archiveren), terwijl alleen een mens erover beslist (bouwverslag V2-KERN).
- MOCK-<plate_key> moet binnen 64 tekens passen: plate_key hooguit 59 tekens voor een proefkamer (E-REF?).
