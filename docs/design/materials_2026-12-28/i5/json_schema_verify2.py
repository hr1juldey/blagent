"""I5: strengthen the json_schema verification. B (no flag) returned JSON of the model's
own shape -- so the decisive checks are: does B VALIDATE against the schema (it must not),
and does the server's decoder truly constrain the tokens (check C: a forced-choice enum
the prompt never mentions; only grammar-constrained decoding can guarantee it).
Appends checks B2 and C to json_schema_check.json.
"""
import base64, json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, PARENT)
sys.path.insert(0, HERE)
import blagent_matlab as M
from ask_bonsai import ask, strip_fence

OUT = os.path.join(HERE, "json_schema_check.json")
d = json.load(open(OUT))

# B2: validate the no-flag reply against the schema -- it must FAIL validation.
b_raw = d["B_without_schema"]["raw_content"]
try:
    b_parsed = json.loads(strip_fence(b_raw))
    d["B_without_schema"]["validate_errors"] = M.validate(b_parsed, d["schema"]
                                                          if "schema" in d else
                                                          json.load(open(os.path.join(HERE, "questions.json")))["red_sari"]["schema"])
except Exception as e:
    d["B_without_schema"]["validate_errors"] = [f"unparsable: {e}"]

# C: forced-choice grammar test. The schema allows exactly one substance value the prompt
# never mentions; a constrained decoder can emit nothing else.
q = json.load(open(os.path.join(HERE, "questions.json")))["red_sari"]
schema = json.loads(json.dumps(q["schema"]))
schema["properties"]["layers"]["items"]["properties"]["substance"] = {"enum": ["forced_choice_only"]}
img = os.path.join(HERE, "sheets", "red_sari.png")
t = time.time()
content, usage = ask(q["prompt"], img, schema, use_schema=True)
parsed = json.loads(strip_fence(content))
subs = [l.get("substance") for l in parsed.get("layers", [])]
d["C_forced_choice"] = {"seconds": round(time.time() - t, 1), "raw_content": content,
                        "substances_returned": subs,
                        "decoder_constrained": bool(subs) and all(s == "forced_choice_only" for s in subs)}
d["verdict"] = {
    "schema_path_enforces_json": d["A_with_schema"]["parses"]
                                 and not d["A_with_schema"]["validate_errors"],
    "free_text_shape_without_the_flag": bool(d["B_without_schema"].get("validate_errors")),
    "decoder_grammar_constrained": d["C_forced_choice"]["decoder_constrained"],
}
json.dump(d, open(OUT, "w"), indent=1)
print(json.dumps(d["verdict"], indent=1))
print("B validate errors:", d["B_without_schema"]["validate_errors"][:3])
