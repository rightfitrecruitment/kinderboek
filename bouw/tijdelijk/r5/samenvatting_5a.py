"""Vult een stand-concept in en schrijft de stand. Gebruik: python3 -I samenvatting_5a.py <repo> <waarden.json> [concept uit]"""
import json, re, sys
from pathlib import Path
REPO=Path(sys.argv[1]); W=json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
S={
"<SAMENVATTING V2-STD>": "questionnaire 1.2 as intake_contract@1.2 (49 fields, 9 of them only on a card, 12 picture lists, 19 questions, 6 screens; which fields are required and what is the minimum for a story is IN the contract), style_profile@0.1 (the literal style block, paper, colours, font; which sentence belongs to which picture and light), pricing@0.2 (OpenAI added, unconfirmed). standards.choice_label and standards.image_words turn a choice into the Dutch label or the fixed English words and refuse everything unknown; StandardSet.get returns a copy of its own. profiles.load_profile(name, variant=\"confirmed\", *, contract_version=\"1.2\") and all_profiles: six families in 1.2 (confirmed and original), the 1.1 files untouched.",
"<SAMENVATTING V2-KERN>": "migration 0007 (schema version 7) and core/rooms.py: Backend.rooms.import_plate/release_plate/retire_plate/get_plate/plates/released_plate/released_plates/plate_bytes, room_plate_key(room, view, light=\"day\"); only a human imports, releases or retires; one released version per key; 2:1 is required for release; a proof room or a mock is never a room plate. Three masters VIS-S02 (style, whole room), VIS-S03 (style, closer), VIS-L02 (layout). core/references.py: FAMILY_PORTRAIT_KEY = \"FAMILY-PORTRAIT\" (role character, stays candidate until a human decides, service and database), set_reference_status_in(conn, reference_id, status, *, decided_by, note=\"\"). A V2 layout can only point to the portrait and scenes of its own project.",
"<SAMENVATTING V2-BEELD>": "rooms@0.1 (5 rooms, 11 viewpoints, 2 evening versions, plain paper) and reference_roles@0.2; engine/rooms.py: room_views, choose_views(wishes, rooms, *, available=None) -> ViewPlan(choices, problems), view_problems, box_problem, RoomZone.fits (\"baby\" for the cot); engine/plates.py: plate_size, base_image, paper_plate, build_mask, paste_back -> PasteReport(png, sha256, width, height, changed_outside, model_changed_outside, painted_size), count_changed_outside, proof_plate; ImageRequest with base_image and mask, 2:1 everywhere, the mock painter paints on a base; provider \"openai\" allowed for the illustrator (no adapter yet), KEY_ENVS[\"openai\"].",
"<SAMENVATTING V2-OPM>": "the book form Standaard V2 beside the older ones: taxonomy.V2_* values, engine.v2_layout(...), change_format, measure_story/StoryMeasure, first_sentence, v2_fixed_sizes; 24 fixed pages with 8 plates, family portrait, 'Zoek mee', 'Samen praten', colophon; page_plan@0.2; ENGINE_VERSION 6; checks v2_scene_count, portrait_missing, search_incomplete, plate_ratio, text_zone_not_empty and others in engine/checks.py. NO JUDGEMENT IS A STOP: core.books.review_findings blocks release and print when the newest verdict of a printed picture is missing, 'Aanpassen' or 'Afgekeurd' (also for older books); a review book is always possible. tests/engine_helpers.make_v2_book(backend, project, ...), python -m kinderboek.demo_v2.",
}
A=[a for a in sys.argv[3:] if not a.startswith("--")]
BRON=Path(A[0]) if A else REPO/"bouw/rondes/r5/stand-concept.txt"; UIT=Path(A[1]) if A else REPO/"bouw/rondes/r5/stand.txt"
t=BRON.read_text(encoding="utf-8")
for k,v in {**S, **{f"<{k}>":v for k,v in W.items()}}.items():
    n=t.count(k); t=t.replace(k,str(v)); print(("%dx"%n), k)
rest=[r for r in re.findall(r"<[A-Z][A-Z0-9 _-]{2,}>", t) if r not in ("<ID>",)]
print("nog open:", rest)
if "--schrijf" in sys.argv and not rest:
    UIT.write_text(t,encoding="utf-8"); print("geschreven", UIT)
