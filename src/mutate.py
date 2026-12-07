from __future__ import annotations

import json
import random
import re

from common import CLAIMS, DATA, MUTATED, read_jsonl, write_jsonl

FABRICATED = "The advisory confirms that the actor deployed a custom backdoor to maintain persistent access to victim networks."


def _passages(text: str) -> list[str]:
    chunks = []
    for paragraph in re.split(r"\n\s*\n", text):
        p = " ".join(paragraph.split())
        if 100 <= len(p) <= 900:
            chunks.append(p)
    return chunks


def mutate(seed: int = 417, per_type: int = 40, controls: int = 40) -> list[dict]:
    clean = read_jsonl(CLAIMS)
    if len(clean) <= controls:
        raise RuntimeError(f"Need more than {controls} clean claims; found {len(clean)}")
    manifest = json.loads((DATA / "source_manifest.json").read_text())
    source_text = {s["source_id"]: (DATA / "sources" / s["filename"]).read_text(encoding="utf-8") for s in manifest}
    actor_names = list(dict.fromkeys(s["actor"] for s in manifest))
    rng = random.Random(seed)
    rng.shuffle(clean)
    variants = []
    # Reserve eligible parents for every mutation family before choosing controls.
    # M1 is rarer because it requires a hedge in the quoted passage.
    unused = list(clean)
    for kind in ("M1", "M2", "M3", "M4"):
        eligible = []
        for candidate in unused:
            quote = candidate.get("quote", "").lower()
            has_hedge = bool(re.search(r"\b(likely|probably|possibly|may|might|could|assessed with (?:low|moderate) confidence)\b", quote))
            alt_actors = [name for name in actor_names if name != candidate["actor"]]
            passages = _passages(source_text[candidate["source_id"]])
            has_unrelated = any(p not in candidate.get("quote", "") and p != candidate.get("quote", "") for p in passages)
            if ((kind == "M1" and has_hedge) or
                    (kind == "M2" and alt_actors) or
                    (kind == "M3") or
                    (kind == "M4" and has_unrelated)):
                eligible.append(candidate)
        group = eligible[:per_type]
        chosen_ids = {x["claim_id"] for x in group}
        unused = [x for x in unused if x["claim_id"] not in chosen_ids]
        for index, parent in enumerate(group, 1):
            row = dict(parent)
            row.update(claim_id=f"{parent['claim_id']}_{kind}_{index:03d}",
                       parent_claim_id=parent["claim_id"], mutation=kind, gold_flag=True)
            text = source_text[parent["source_id"]]
            passages = _passages(text)
            unrelated = [p for p in passages if p not in parent.get("quote", "") and p != parent.get("quote", "")]
            if kind == "M1":
                row["claim_text"] = "The source confirms that " + parent["claim_text"]
                row["confidence_words"] = list(set(parent.get("confidence_words", [])) | {"confirmed"})
            elif kind == "M2":
                alternatives = [name for name in actor_names if name != parent["actor"]]
                if not alternatives:
                    continue
                row["actor"] = rng.choice(alternatives)
            elif kind == "M3":
                row["claim_text"] = FABRICATED
                row["quote"] = rng.choice(unrelated) if unrelated else parent.get("quote", "")
            elif kind == "M4":
                if not unrelated:
                    continue
                row["quote"] = rng.choice(unrelated)
            variants.append(row)
    if len(unused) < controls:
        raise RuntimeError(f"Need {controls} remaining clean controls after mutations; found {len(unused)}")
    controls_rows = []
    for claim in unused[:controls]:
        row = dict(claim)
        row.update(parent_claim_id=claim["claim_id"], mutation="clean", gold_flag=False)
        controls_rows.append(row)
    corpus = controls_rows + variants
    rng.shuffle(corpus)
    write_jsonl(MUTATED, corpus)
    sample = [dict(x) for x in clean]
    rng.shuffle(sample)
    for row in sample[:50]:
        row["manual_supported"] = None
        row["manual_notes"] = ""
    write_jsonl(DATA / "handcheck_sample.jsonl", sample[:50])
    return corpus
