from pathlib import Path
p = Path(__file__).parent / "stand-concept.txt"
t = p.read_text(encoding="utf-8")
def r(a, b):
    global t
    n = t.count(a); assert n == 1, (n, a[:90]); t = t.replace(a, b)
r("Point P of the general notes says how.", "Point R of the general notes says how.")
r("""and the signatures of design §4.8-§4.9 for this round.""", """the room for answers (max_tokens 16000 in TextRequest, RoleConfig and VISION_OUTPUT_TOKENS: the thinking of a real model counts in it), StepContext.sequence_base() with CONTENT_REFUSALS in engine/context.py (design §6.3 point 1, general note T), and the signatures of design §4.8-§4.9 for this round.""")
r("""the six 'original' families -> needs_input with their questions, in readable Dutch;""", """the six 'original' families -> needs_input with their questions, in readable Dutch; a confirmed family with one required answer taken away -> exactly one question about it;""")
p.write_text(t, encoding="utf-8")
print("ok")
