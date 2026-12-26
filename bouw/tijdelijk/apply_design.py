"""Zet §17, §4.12 en de verwijzingen in het ontwerp, en de tabel in tests/test_interfaces.py."""
from pathlib import Path

S = Path("/tmp/claude-0/s/145802736819/scratchpad")
D = Path("docs/ONTWERP-PRODUCTIE-ENGINE.md")
text = D.read_text(encoding="utf-8")


def swap(old: str, new: str, count: int = 1) -> None:
    global text
    assert text.count(old) == count, (text.count(old), old[:90])
    text = text.replace(old, new)


# kop: de standaard gaat voor
swap("> afwijkingen staan aan het eind van §16 (ronde 3, over bijlage A) en aan het eind van §15 (ronde 4).\n",
     "> afwijkingen staan aan het eind van §16 (ronde 3, over bijlage A) en aan het eind van §15 (ronde 4).\n"
     "> **Standaard V2 (26-12-2026):** `docs/STANDAARD-V2.md` gaat vóór dit ontwerp. Wat daardoor verandert, staat in §17;\n"
     "> zegt een ouder deel hieronder iets anders, dan geldt §17.\n")
swap("| Proef van het schema | §16 |\n", "| Proef van het schema | §16 |\n| Standaard V2: wat er vervalt en wat nu geldt | §17 |\n")
swap("Een bouwer leest: §0, §1, de regels van zijn pakket in §9.3,",
     "Een bouwer leest: §0, §1, §17, de regels van zijn pakket in §9.3,")

# §1.1 en §1.2: de nieuwe modules
swap("`improvements.py`, `intake.py`, `references.py`, `qa.py`, `decisions.py`; migratie `NNNN_production_engine.sql` |",
     "`improvements.py`, `intake.py`, `references.py`, `qa.py`, `decisions.py`, `rooms.py` (§17); migratie `NNNN_production_engine.sql` |")
swap("`testing.py`, `classify.py`, `claude.py`, `google_image.py` | interfaces van providers",
     "`testing.py`, `classify.py`, `claude.py`, `google_image.py`, `openai_image.py` (§17) | interfaces van providers")
swap("`bookflow.py`, `bookreview.py`, `feedback.py` | productielogica per stap",
     "`bookflow.py`, `bookreview.py`, `feedback.py`, `rooms.py` en `plates.py` (§17) | productielogica per stap")
swap("lazy `anthropic`, `google.genai`, `httpx2` (alleen in `claude.py`, `google_image.py`, `classify.py`)",
     "lazy `anthropic`, `google.genai`, `openai`, `httpx2` (alleen in `claude.py`, `google_image.py`, `openai_image.py`, `classify.py`)")

# §2.1: de nieuwe tabel
swap("| `project_references` | referenties van één project met rol en versie |",
     "| `room_plates` (migratie 0007, §17.5) | goedgekeurde kamerplaten voor alle boeken (globaal), versies | `(plate_key, version_no)`; één `released` per plaat | status en de velden van vrijgeven/intrekken |\n"
     "| `project_references` | referenties van één project met rol en versie |")

# §4.5: de derde adapter van SV2
swap("# classify.py: de indeling van spec 04 §5.9\n"
     "def classify_anthropic_error(exc: BaseException) -> ProviderError\n"
     "def classify_google_error(exc: BaseException) -> ProviderError\n"
     "def anthropic_outcome(message: Any) -> tuple[str, str, str]      # (outcome, stop_reason, stop_detail)\n"
     "def google_outcome(response: Any) -> tuple[str, str, str]\n",
     "class OpenAIImageProvider:       # name \"openai\", endpoint \"images.edit\" (met basisbeeld) of \"images.generate\" (§17.6)\n"
     "    def __init__(self, *, model: str, prices: PriceTable, env: Mapping[str, str],\n"
     "                 timeout_seconds: float = 300.0, client: Any | None = None) -> None\n"
     "# classify.py: de indeling van spec 04 §5.9\n"
     "def classify_anthropic_error(exc: BaseException) -> ProviderError\n"
     "def classify_google_error(exc: BaseException) -> ProviderError\n"
     "def classify_openai_error(exc: BaseException) -> ProviderError\n"
     "def anthropic_outcome(message: Any) -> tuple[str, str, str]      # (outcome, stop_reason, stop_detail)\n"
     "def google_outcome(response: Any) -> tuple[str, str, str]\n"
     "def openai_outcome(response: Any) -> tuple[str, str, str]\n")
swap("`services/claude.py`, `google_image.py`, `classify.py` (SV2): de echte adapters volgens spec 04 §5-§6,",
     "`services/claude.py`, `google_image.py`, `openai_image.py`, `classify.py` (SV2): de echte adapters volgens spec 04 §5-§6,")
swap("storyboard en vision: `anthropic`; illustrator: `google`. Het algoritme",
     "storyboard en vision: `anthropic`; illustrator: `google` of `openai` (§17.6). Het algoritme")

# §4.12 vóór §5
h412 = (S / "h412.md").read_text(encoding="utf-8")
swap("\n## 5. De 17 stappen: pijplijn, documenten en tabellen\n",
     "\n" + h412.rstrip("\n") + "\n\n## 5. De 17 stappen: pijplijn, documenten en tabellen\n")

# §9.1 en §9.2: ronde 5a
swap("- Ronde 4: C1, C2, CTX, SV1, ST, L2\n- Ronde 5: EF,",
     "- Ronde 4: C1, C2, CTX, SV1, ST, L2\n- Ronde 5a (Standaard V2, §17.2): V2-STD, V2-KERN, V2-BEELD, V2-OPM\n- Ronde 5: EF,")
swap("- Alleen S0 voegt een migratie toe. Latere pakketten voegen alleen Python en JSON toe.",
     "- Alleen S0 voegt een migratie toe (en V2-KERN in ronde 5a: 0007). Latere pakketten voegen alleen Python en JSON toe.")
swap("Eén eigenaar per ronde per gedeeld bestand (— = niemand mag het die ronde wijzigen):\n",
     "Eén eigenaar per ronde per gedeeld bestand (— = niemand mag het die ronde wijzigen). Ronde 5a staat niet in deze\n"
     "tabel: zie §17.2 en de kaarten in `bouw/rondes/r5a/`.\n")

# §12: verwijzingen
swap("| O-5 | Modellen per rol |", "| O-5 (zie §17.6) | Modellen per rol |")
swap("| O-24 | Beeldverhouding van de illustraties |", "| O-24 (vervallen: 2:1, §17.6) | Beeldverhouding van de illustraties |")
swap("| O-26 | Menselijke goedkeuring van het storyboard", "| O-26 (het gezinsportret wacht wél op een mens, §17.5) | Menselijke goedkeuring van het storyboard")

# §17 vóór bijlage A
h17 = (S / "h17.md").read_text(encoding="utf-8")
swap("\n## Bijlage A. De migratie `NNNN_production_engine.sql` (pakket S0)\n",
     "\n" + h17.rstrip("\n") + "\n\n## Bijlage A. De migratie `NNNN_production_engine.sql` (pakket S0)\n")
D.write_text(text, encoding="utf-8", newline="\n")

# tests/test_interfaces.py
T = Path("tests/test_interfaces.py")
text = T.read_text(encoding="utf-8")
swap('    "C1": "4", "C2": "4", "CTX": "4", "SV1": "4", "ST": "4", "L2": "4",\n',
     '    "C1": "4", "C2": "4", "CTX": "4", "SV1": "4", "ST": "4", "L2": "4",\n'
     '    "V2-STD": "5a", "V2-KERN": "5a", "V2-BEELD": "5a", "V2-OPM": "5a",\n')
swap('    Entry("SV2", "services.google_image", "GoogleImageProvider"),\n'
     '    Entry("SV2", "services.classify", "classify_anthropic_error classify_google_error anthropic_outcome "\n'
     '          "google_outcome"),\n',
     '    Entry("SV2", "services.google_image", "GoogleImageProvider"),\n'
     '    Entry("SV2", "services.openai_image", "OpenAIImageProvider"),\n'
     '    Entry("SV2", "services.classify", "classify_anthropic_error classify_google_error classify_openai_error "\n'
     '          "anthropic_outcome google_outcome openai_outcome"),\n')
swap('          "decide cancel_job resume_job"),\n)\n',
     '          "decide cancel_job resume_job"),\n'
     '    # §4.12 (Standaard V2)\n'
     '    Entry("V2-STD", "engine.standards", "choice_label image_words"),\n'
     '    Entry("V2-STD", "profiles", "CONTRACT_VERSIONS"),\n'
     '    Entry("V2-KERN", "core.rooms", "room_plate_key RoomPlate RoomPlateService"),\n'
     '    Entry("V2-KERN", "core.references", "FAMILY_PORTRAIT_KEY"),\n'
     '    Entry("V2-KERN", "core.backend", "Backend*"),\n'
     '    Entry("V2-BEELD", "services.painter", "paint_on_base"),\n'
     '    Entry("V2-BEELD", "engine.rooms", "RoomZone RoomView ViewWish ViewChoice ViewPlan room_views choose_views "\n'
     '          "view_problems"),\n'
     '    Entry("V2-BEELD", "engine.plates", "plate_size base_image paper_plate proof_plate build_mask PasteReport "\n'
     '          "paste_back count_changed_outside"),\n'
     '    Entry("V2-OPM", "core.taxonomy", "BOOK_FORMATS EMPHASIS_KINDS V2_TEMPLATE V2_PAPER_COLOR V2_TEXT_COLOR "\n'
     '          "V2_FONT_FAMILY V2_FONT_SIZES V2_LINE_SPACING V2_PARAGRAPH_GAP_MM V2_TEXT_ZONE V2_QUIET_ZONE_RIGHT "\n'
     '          "V2_FOLD_ZONE V2_EDGE_MARGIN_MM V2_PLATE_RATIO V2_SCENE_COUNT V2_PAGE_COUNT V2_SEARCH_COUNT "\n'
     '          "V2_BOOK_LAYOUT"),\n'
     '    Entry("V2-OPM", "engine.layout+engine", "StoryMeasure v2_layout first_sentence measure_story"),\n)\n')
T.write_text(text, encoding="utf-8", newline="\n")
print("klaar")
