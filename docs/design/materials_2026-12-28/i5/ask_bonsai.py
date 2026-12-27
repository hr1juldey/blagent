"""I5 step 2: run the 20 sheets through the LOCAL vision model (bonsai2.5-27b on
127.0.0.1:8188, the harness's own server) on see.question()'s fields, with the
server's json_schema response_format path VERIFIED once, end to end:

  check A (positive): one request WITH response_format json_schema -> the reply parses
      as JSON and validates against see.question()'s schema (matlab.validate, the same
      checker see.run() feeds errors back through).
  check B (negative control): the SAME prompt and image WITHOUT response_format -> the
      reply is free text, proving the constraint comes from the schema path, not the prompt.

Then every crop: up to 3 attempts (validator errors appended, as see.run() does),
temperature 0, the sheet as base64 image. Output: bonsai.json (raw replies kept verbatim).
Skips crops already done, so the run is resumable.
"""
import base64, json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, PARENT)
sys.path.insert(0, HERE)

import blagent_matlab as M

URL = "http://127.0.0.1:8188/v1/chat/completions"
MODEL = "bonsai2.5-27b"
OUT = os.path.join(HERE, "bonsai.json")


def post(body, timeout=240):
    req = urllib.request.Request(URL, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def strip_fence(text):
    t = text.strip()
    if t.startswith("```"):
        t = t.split("```")[1]
        if t.startswith("json"):
            t = t[4:]
    return t.strip()


def ask(prompt, image_path, schema, use_schema=True):
    b64 = base64.b64encode(open(image_path, "rb").read()).decode()
    body = {"model": MODEL, "temperature": 0, "max_tokens": 2500,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}}]}]}
    if use_schema:
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "layers", "schema": schema}}
    r = post(body)
    content = r["choices"][0]["message"]["content"]
    usage = r.get("usage", {})
    return content, usage


def json_schema_check():
    """the once-only end-to-end verification of the server's json_schema path."""
    q = json.load(open(os.path.join(HERE, "questions.json")))
    cid = "red_sari"
    prompt, schema = q[cid]["prompt"], q[cid]["schema"]
    img = os.path.join(HERE, "sheets", cid + ".png")
    out = {}
    t = time.time()
    content, usage = ask(prompt, img, schema, use_schema=True)
    out["A_with_schema"] = {"seconds": round(time.time() - t, 1),
                            "usage": usage, "raw_content": content}
    try:
        parsed = json.loads(strip_fence(content))
        errs = M.validate(parsed, schema)
        out["A_with_schema"]["parses"] = True
        out["A_with_schema"]["validate_errors"] = errs
    except Exception as e:
        out["A_with_schema"]["parses"] = False
        out["A_with_schema"]["parse_error"] = str(e)
    t = time.time()
    content2, usage2 = ask(prompt, img, schema, use_schema=False)
    out["B_without_schema"] = {"seconds": round(time.time() - t, 1),
                               "usage": usage2, "raw_content": content2[:800]}
    try:
        json.loads(strip_fence(content2))
        out["B_without_schema"]["parses_as_json"] = True
    except Exception:
        out["B_without_schema"]["parses_as_json"] = False
    out["verdict"] = {
        "schema_path_enforces_json": out["A_with_schema"]["parses"]
                                     and not out["A_with_schema"]["validate_errors"],
        "free_text_without_the_flag": not out["B_without_schema"]["parses_as_json"],
    }
    json.dump(out, open(os.path.join(HERE, "json_schema_check.json"), "w"), indent=1)
    print("json_schema check:", out["verdict"])
    return out


def main():
    if not os.path.exists(os.path.join(HERE, "json_schema_check.json")):
        json_schema_check()
    q = json.load(open(os.path.join(HERE, "questions.json")))
    done = json.load(open(OUT)) if os.path.exists(OUT) else {}
    for cid in q:
        if cid in done and done[cid].get("answer") is not None:
            continue
        prompt, schema = q[cid]["prompt"], q[cid]["schema"]
        img = os.path.join(HERE, "sheets", cid + ".png")
        rec = {"attempts": [], "answer": None, "validate_errors_final": None}
        p = prompt
        for attempt in range(3):                    # see.run(): errors fed back, twice
            t = time.time()
            try:
                content, usage = ask(p, img, schema, use_schema=True)
                parsed = json.loads(strip_fence(content))
                errs = M.validate(parsed, schema)
            except Exception as e:
                content, usage, parsed, errs = None, {}, None, [f"request/parse: {e}"]
            rec["attempts"].append({"attempt": attempt + 1,
                                    "seconds": round(time.time() - t, 1),
                                    "usage": usage, "raw_content": content,
                                    "validate_errors": errs})
            print(f"{cid:20s} try{attempt+1} {time.time()-t:5.1f}s "
                  f"errs={errs[:2] if errs else 'OK'}")
            if parsed is not None and not errs:
                rec["answer"] = parsed
                rec["validate_errors_final"] = []
                break
            p = prompt + " Fix these errors: " + "; ".join(
                (errs or ["no valid JSON"])[:5])
        else:
            rec["validate_errors_final"] = errs or ["no valid JSON"]
        done[cid] = rec
        json.dump(done, open(OUT, "w"), indent=1)   # resumable: save every crop
    ok = sum(1 for r in done.values() if r.get("answer"))
    print(f"bonsai: {ok}/{len(done)} crops answered valid against the schema")


if __name__ == "__main__":
    main()
