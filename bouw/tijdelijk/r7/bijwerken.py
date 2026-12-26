"""Werkt de aanwijzingen van ronde 7 bij naar het ontwerp van 26-12-2026 (één keer draaien, met --schrijf)."""
import sys
from pathlib import Path

HIER = Path(__file__).parent
SCHRIJF = "--schrijf" in sys.argv
teksten, fouten = {}, []


def r(naam, oud, nieuw):
    pad = HIER / naam
    tekst = teksten.setdefault(naam, pad.read_text(encoding="utf-8"))
    n = tekst.count(oud)
    if n != 1:
        fouten.append(f"PAST NIET ({n}x) {naam}: {oud[:100]!r}")
        return
    teksten[naam] = tekst.replace(oud, nieuw)


r("algemeen.txt", "P. A screen, a command or an adapter never contains a rule that already exists in core or engine: it calls it. A copy of such a rule is a finding.",
  "P. A screen, a command or an adapter never contains a rule that already exists in core or engine: it calls it. A copy of such a rule is a finding.\n"
  "Q. There are three brand masters since Standaard V2: VIS-S02 (style, a whole room), VIS-S03 (style, closer) and VIS-L02 (layout). VIS-S01 and VIS-L01 are history and are never shown as something that is still needed.")

r("SV2.txt", "14. Prices: never invent a price. A missing or unverified price stays what it is (the gateway asks a human for a ceiling). You make no new pricing standard: the lead does that with sources.",
  "14. Prices: never invent a price. A missing or unverified price stays what it is (the gateway asks a human for a ceiling). You make no new pricing standard: the lead does that with sources. pricing@0.2 has no confirmed price for a picture of OpenAI. As long as the real cost of an answer cannot be calculated, the gateway keeps the ceiling as the cost and marks the call as possibly paid; that is safe but not exact. So your report says per service: which numbers of the answer (which tokens, which kind) and which prices are needed to calculate the real cost, where in the installed package you found that, and the exact form the lead can put into the next pricing standard. Record all of those numbers in usage already now.")

r("PROEF.txt", "It chooses nothing: the owner chooses, with docs/STANDAARD-V2.md part 2 and 4 beside it.",
  "It chooses nothing: the owner chooses, with docs/STANDAARD-V2.md part 2 and 4 beside it. The sequence of a proof picture is 1 plus the number of proof pictures this trial already has: the same command after an interruption costs nothing twice, and only --opnieuw makes a really new picture.")

r("LAB.txt", '"Er klopt iets niet" with a required reason and a choice of what (the portrait or one or more examples).',
  '"Er klopt iets niet" with a required reason and a choice of what: one or more examples, or the portrait; at the portrait also what kind of thing is wrong (answers.about, §18.8): how it is drawn (image), the clothes (clothes: the page says that every plate will wear the new clothes), or somebody looks different from the questionnaire (looks: the page says that this needs a corrected questionnaire and leads there, no button that will be refused).')
r("LAB.txt", "9. Kamers en voorbeelden (masters.py): the two brand masters VIS-S02 and VIS-L02 and the 13 room plates of rooms@0.1.",
  "9. Kamers en voorbeelden (masters.py): the three brand masters VIS-S02 (style, a whole room), VIS-S03 (style, closer) and VIS-L02 (layout), and the 13 room plates of rooms@0.1.")
r("LAB.txt", "a decision that is not possible is not shown.",
  "a decision that is not possible is not shown. 'Opnieuw proberen' has a field for what should be different: free words for the text (note), an easier pose or another place for a plate (brief_change); the page says what will be made again and roughly how many pictures that is.")

r("T14.txt", "Run the scenarios with the illustrator on the smallest size that passes, and exactly ONE book at 4K with the sharpness check.",
  "Run the scenarios with the illustrator on the smallest size that passes, and exactly ONE book at 4K with the sharpness check. That one is also the book that goes on after the review to approval and 'released': the check before printing refuses pictures that are too small for 'released', also of a mock production (§18.15).")
r("T14.txt", "A repeat without a change makes zero calls.",
  "A repeat without a change makes zero calls. The same comment given twice, and a 'retry' after three refused attempts, give really new pictures or a really new text (new keys in the ledger); a 'retry' after a scripted network failure pays for nothing that was already paid.")

M = "maak.py"
r(M, "`::test_portrait_approve_and_refuse_with_reason`,", "`::test_portrait_approve_and_refuse_with_reason`, `::test_portrait_clothes_and_looks_go_their_own_way`,")
r(M, "`test_scenarios_review.py::test_counts_after_each_kind_of_comment[...]`, `::test_repeat_without_change_makes_no_call`;",
  "`test_scenarios_review.py::test_counts_after_each_kind_of_comment[...]`, `::test_repeat_without_change_makes_no_call`, `::test_same_comment_twice_gives_new_work`, `::test_released_at_print_size`;")

print(len(teksten), "bestanden,", len(fouten), "fout")
print("\n".join(fouten))
if SCHRIJF and not fouten:
    for naam, tekst in teksten.items():
        (HIER / naam).write_text(tekst, encoding="utf-8")
    print("geschreven")
