"""Pure rules: (event or words) -> intent. Never guesses."""
import re
DEICTIC = {"this", "that", "it", "here", "ye", "yeh", "isko", "isse", "yahan"}

def resolve(words, attention, selection):
    if DEICTIC & set(words):
        return [attention] if attention else selection
    return selection or ([attention] if attention else [])

def from_commit(ev):
    if ev["by"] != "hand":
        return []
    return [{"action": "record_placement", "target": c["name"], "matrix": c["to"]}
            if c["k"] == "moved" else {"action": "asset_gate", "target": c["name"]}
            for c in ev["changes"] if c["k"] in ("moved", "added")]

def from_speech(text, attention, selection, lexicon, objects):
    """lexicon: {phrase: {"param","dir","kinds"}}; objects: {name: kind}."""
    words = re.findall(r"[a-z]+", text.lower())
    if words[:1] in (["stop"], ["ruko"]):
        return {"action": "stop"}
    padded = f" {' '.join(words)} "
    hits = [p for p in lexicon if f" {p} " in padded]
    targets = resolve(words, attention, selection)
    if not hits:
        return {"action": "escalate", "reason": "unknown_words", "text": text, "targets": targets}
    if len(targets) != 1:
        return {"action": "ask", "reason": "which_object", "text": text, "targets": targets}
    entry = lexicon[max(hits, key=len)]
    if objects.get(targets[0]) not in entry["kinds"]:
        return {"action": "ask", "reason": "param_not_on_object", "text": text, "targets": targets}
    nums = re.findall(r"\d+(?:\.\d+)?", text)
    return {"action": "set_param", "target": targets[0], "param": entry["param"],
            "dir": entry["dir"], "value": float(nums[0]) if nums else None, "permit": targets}
