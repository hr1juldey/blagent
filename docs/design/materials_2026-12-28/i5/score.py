"""I5 step 4: score the two models against the owner's labels.

RULES (fixed before looking at the numbers, so the scoring cannot chase a result):
- The crop's SUBSTRATE is measured region 0: see.measure() orders regions by coverage,
  so region 0 is the largest measured region and the intended substrate (question() asks
  for layers bottom first). The model's substance for the crop = the 'substance' of the
  answer item whose region == 0; if the model never answers region 0, the first item.
  A second view (majority vote over answered regions) is reported alongside.
- Fields the owner never labelled (finish, relief, pattern, cause, width_m, base_albedo,
  light) get NO number: they are reported as unlabelled/assumed, with the alternate
  source the room M card names for each.
- Cloud replies are parsed and validated with matlab.validate (the cloud path has no
  json_schema enforcement; its conformance is itself a measured number).
Outputs: agreement.json; a per-crop table on stdout.
"""
import json, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blagent_matlab as M
import crops

FIELD_ALTERNATES = {
    "width_m": "the camera solve (gridcam.py / room measure.py: f, the floor grid, "
               "the pixel row of the patch) -- never a model (STUDY verdict 7)",
    "finish": "unlabelled; alternate source: the two-light reflectance fit (I9) or stays assumed",
    "relief": "unlabelled; alternate source: the two-light fit (I9) or stays assumed",
    "pattern": "unlabelled; alternate source: the harness's operators as code (I11), "
               "never a model guess",
    "cause": "unlabelled; alternate source: placement in world metres (I8) and the "
             "harness's relations vocabulary",
    "base_albedo": "unlabelled; alternate source: the delight measurement (I3) + "
                   "two-light fit (I9), or stays assumed",
    "light": "unlabelled; alternate source: the scene light solve (two views / E2 delight)",
    "substance": "OWNER-LABELLED (13 of 20 crops; see crops.py for each quote)",
}


def load_answers():
    bonsai = {}
    for cid, rec in json.load(open(os.path.join(HERE, "bonsai.json"))).items():
        bonsai[cid] = rec.get("answer")
    cloud, cloud_errs = {}, {}
    raw = {}
    for f in ("cloud_raw.json", "cloud_raw2.json"):
        raw.update(json.load(open(os.path.join(HERE, f))))
    q = json.load(open(os.path.join(HERE, "questions.json")))
    for cid, text in raw.items():
        try:
            parsed = json.loads(text)
            errs = M.validate(parsed, q[cid]["schema"])
            if errs:
                cloud_errs[cid] = errs
                cloud[cid] = None
            else:
                cloud[cid] = parsed
        except Exception as e:
            cloud_errs[cid] = [f"parse: {e}"]
            cloud[cid] = None
    return bonsai, cloud, cloud_errs


def substrate(ans):
    if not ans or not ans.get("layers"):
        return None
    for l in ans["layers"]:
        if l.get("region") == 0:
            return l["substance"]
    return ans["layers"][0]["substance"]


def majority(ans):
    if not ans or not ans.get("layers"):
        return None
    c = Counter(l["substance"] for l in ans["layers"])
    top = c.most_common()
    if len(top) > 1 and top[0][1] == top[1][1]:
        return None                      # tie: no majority
    return top[0][0]


def main():
    bonsai, cloud, cloud_errs = load_answers()
    rows, agreement = [], {"per_field": {}}

    labelled = [c for c in crops.CROPS if c["substance"][0] is not None]
    for model_name, answers in (("local_bonsai", bonsai), ("cloud_zai_vision", cloud)):
        sub_ok = sub_n = maj_ok = maj_n = 0
        misses = []
        for c in labelled:
            gt = c["substance"][0]
            ans = answers.get(c["id"])
            s, m = substrate(ans), majority(ans)
            sub_n += 1
            if s == gt:
                sub_ok += 1
            else:
                misses.append(f"{c['id']}: {s} != {gt}")
            if m is not None:
                maj_n += 1
                maj_ok += (m == gt)
            rows.append((model_name, c["id"], gt, s, m))
        agreement["per_field"]["substance"] = agreement["per_field"].get(
            "substance", {}) if model_name != "local_bonsai" else {}
        agreement["per_field"].setdefault("substance", {})[model_name] = {
            "owner_labelled_crops": sub_n,
            "substrate_rule_agree": sub_ok,
            "substrate_rule_pct": round(100 * sub_ok / sub_n, 1),
            "majority_rule_agree": maj_ok,
            "majority_rule_n": maj_n,
            "majority_rule_pct": round(100 * maj_ok / maj_n, 1) if maj_n else None,
            "misses": misses,
            "rule": "substrate = the answer item with region==0 (largest measured "
                    "coverage); first item if region 0 is never answered",
        }

    # fields with no owner ground truth: stated, not scored
    for f in ("finish", "relief", "pattern", "cause", "width_m", "base_albedo", "light"):
        agreement["per_field"][f] = {
            "owner_labelled_crops": 0,
            "agreement": None,
            "status": "assumed -- no owner ground truth exists; no number is claimed",
            "alternate_source": FIELD_ALTERNATES[f],
        }

    # secondary numbers: validity and model-vs-model
    agreement["validity"] = {
        "local_bonsai": {
            "replies_valid_against_schema": sum(1 for v in bonsai.values() if v),
            "replies_total": len(bonsai),
            "note": "server-side json_schema enforcement; all first-attempt"},
        "cloud_zai_vision": {
            "replies_valid_against_schema": sum(1 for v in cloud.values() if v),
            "replies_total": len(cloud),
            "schema_conformance_by_prompt_only": True,
            "invalid": cloud_errs},
    }
    both = [c["id"] for c in crops.CROPS if bonsai.get(c["id"]) and cloud.get(c["id"])]
    mv = sum(1 for cid in both if substrate(bonsai[cid]) == substrate(cloud[cid]))
    agreement["model_vs_model_substance"] = {"agree": mv, "n": len(both),
                                             "pct": round(100 * mv / len(both), 1)}

    json.dump(agreement, open(os.path.join(HERE, "agreement.json"), "w"), indent=1)

    print("== substance, owner-labelled crops (13):")
    for m in ("local_bonsai", "cloud_zai_vision"):
        d = agreement["per_field"]["substance"][m]
        print(f"  {m:18s} substrate {d['substrate_rule_agree']}/{d['owner_labelled_crops']}"
              f" = {d['substrate_rule_pct']}%   majority {d['majority_rule_agree']}/"
              f"{d['majority_rule_n']} = {d['majority_rule_pct']}%")
        for x in d["misses"]:
            print(f"      MISS {x}")
    print("== validity:", json.dumps(agreement["validity"]["cloud_zai_vision"]["replies_valid_against_schema"]),
          "of", len(cloud), "cloud replies valid;", json.dumps(agreement["validity"]["local_bonsai"]["replies_valid_against_schema"]), "of", len(bonsai), "bonsai")
    print("== model-vs-model substance:", agreement["model_vs_model_substance"])
    print("\n== per-crop (model, crop, owner, bonsai_sub, cloud_sub):")
    b = {c["id"]: substrate(bonsai.get(c["id"])) for c in crops.CROPS}
    cl = {c["id"]: substrate(cloud.get(c["id"])) for c in crops.CROPS}
    for c in crops.CROPS:
        print(f"  {c['id']:20s} owner={str(c['substance'][0]):12s} bonsai={str(b[c['id']]):13s} cloud={str(cl[c['id']])}")


if __name__ == "__main__":
    main()
