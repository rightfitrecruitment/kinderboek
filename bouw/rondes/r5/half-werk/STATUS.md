# Half werk van ronde 5 (ongecontroleerd)

Gemaakt op 25-12-2026 in de cloudsessie, direct nadat de zes lopende pakketten waren gestopt voor de verhuizing
naar de pc. Elke patch bevat alles wat in de werkkopie van dat pakket anders was dan `588988c`: gewijzigde,
nieuwe en (als die er waren) al gecommitte bestanden. Niets hiervan is onafhankelijk gecontroleerd of samengevoegd.

Het werk is van 20-12-2026, tussen ongeveer 08:30 en 09:00 UTC, toen de weeklimiet alle zes bouwers midden in hun
werk stopte. Alleen bij E-VQA veranderde de hervatte bouwer op 25-12 nog `visualqa.py` en `tests/test_visualqa.py`,
tot ook hij werd gestopt. Elk bestand kan dus half af zijn.
Toepassen in een verse werkkopie: `git apply <patch>` (zie `bouw/hulp/maak_werkkopie.sh`).

## EF (werkkopie wt/r5-ef)

Geen commits op de pakkettak: alles is ongecommit werk van de bouwer.

```text
 src/kinderboek/core/ledger.py      | 1147 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 src/kinderboek/core/production.py  |   37 +++-
 src/kinderboek/engine/context.py   |   37 +++-
 src/kinderboek/engine/providers.py |  248 +++++++++++++++++++++++
 src/kinderboek/services/pricing.py |   31 ++-
 src/kinderboek/services/testing.py |   74 ++++++-
 src/kinderboek/services/types.py   |  287 ++++++++++++++++++++++++++-
 7 files changed, 1835 insertions(+), 26 deletions(-)
```

## E-IN (werkkopie wt/r5-e-in)

Geen commits op de pakkettak: alles is ongecommit werk van de bouwer.

```text
 src/kinderboek/engine/intake.py                                     | 1198 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 src/kinderboek/engine/standards/data/intake_rules@1.1.json          |  956 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 src/kinderboek/engine/standards/data/personalization_rules@0.2.json |  517 ++++++++++++++++++++++++++++++++
 3 files changed, 2671 insertions(+)
```

## E-STORY1 (werkkopie wt/r5-e-story1)

Geen commits op de pakkettak: alles is ongecommit werk van de bouwer.

```text
 src/kinderboek/engine/editorial.py                            | 1736 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 src/kinderboek/engine/standards/data/counting_rule@1.0.json   |   30 ++
 src/kinderboek/engine/standards/data/editorial@1.0.json       |  216 ++++++++++
 src/kinderboek/engine/standards/data/length_profiles@0.1.json |   38 ++
 src/kinderboek/engine/standards/data/manuscript_form@1.0.json |   82 ++++
 5 files changed, 2102 insertions(+)
```

## E-VQA (werkkopie wt/r5-e-vqa)

Geen commits op de pakkettak: alles is ongecommit werk van de bouwer.

```text
 src/kinderboek/engine/standards/data/cover_checks@0.1.json  |  276 +++++++++++++++
 src/kinderboek/engine/standards/data/visual_checks@1.1.json |  438 +++++++++++++++++++++++
 src/kinderboek/engine/visualqa.py                           | 1537 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_visualqa.py                                      | 1147 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 4 files changed, 3398 insertions(+)
```

## E-VIS1 (werkkopie wt/r5-e-vis1)

Geen commits op de pakkettak: alles is ongecommit werk van de bouwer.

```text
 src/kinderboek/engine/promptcompiler.py                        | 1604 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 src/kinderboek/engine/standards/data/cover_prompt@0.1.json     |   82 ++++
 src/kinderboek/engine/standards/data/prompt_template@1.1.json  |  207 ++++++++++
 src/kinderboek/engine/standards/data/reference_prompt@0.1.json |   68 ++++
 src/kinderboek/engine/standards/data/storyboard@0.1.json       |  173 +++++++++
 5 files changed, 2134 insertions(+)
```

## O1 (werkkopie wt/r5-o1)

Geen commits op de pakkettak: alles is ongecommit werk van de bouwer.

```text
 src/kinderboek/core/decisions.py      |  922 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 src/kinderboek/orchestrator/api.py    |  651 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 src/kinderboek/orchestrator/runner.py | 1057 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/orchestrator_fakes.py           |  415 +++++++++++++++++++++++++++++++++++++++++
 4 files changed, 3045 insertions(+)
```
