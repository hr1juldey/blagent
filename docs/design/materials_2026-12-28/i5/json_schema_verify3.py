"""I5: redo check B honestly -- the earlier B reply was saved truncated at 800 chars by the
harness, so its 'unparsable' verdict was an artifact of the truncation, not the model.
Re-asks the same prompt+image WITHOUT response_format, saves the FULL reply, validates it
against the schema. Expected: parses as JSON but violates the schema (wrong shape/enums).
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blagent_matlab as M
from ask_bonsai import ask, strip_fence

OUT = os.path.join(HERE, "json_schema_check.json")
d = json.load(open(OUT))
q = json.load(open(os.path.join(HERE, "questions.json")))["red_sari"]
img = os.path.join(HERE, "sheets", "red_sari.png")

content, usage = ask(q["prompt"], img, q["schema"], use_schema=False)
d["B_without_schema"] = {"usage": usage, "raw_content": content,
                         "note": "re-asked in full (the first B was truncated at 800 chars "
                                 "by the harness; its unparsable verdict was an artifact)"}
try:
    parsed = json.loads(strip_fence(content))
    errs = M.validate(parsed, q["schema"])
    d["B_without_schema"]["parses_as_json"] = True
    d["B_without_schema"]["validate_errors"] = errs
except Exception as e:
    d["B_without_schema"]["parses_as_json"] = False
    d["B_without_schema"]["validate_errors"] = [f"unparsable: {e}"]

d["verdict"]["free_text_shape_without_the_flag"] = bool(
    d["B_without_schema"]["validate_errors"])
json.dump(d, open(OUT, "w"), indent=1)
print("parses:", d["B_without_schema"]["parses_as_json"])
print("validate errors:", d["B_without_schema"]["validate_errors"][:5])
print("verdict:", d["verdict"])
