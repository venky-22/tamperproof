from __future__ import annotations

import json
import os
from pathlib import Path

from common import DATA, LOG_DIR, append_jsonl, chat, json_from_text, write_jsonl


def extract(limit: int | None = None) -> list[dict]:
    manifest = json.loads((DATA / "source_manifest.json").read_text())
    if limit:
        manifest = manifest[:limit]
    model = os.environ.get("TAMPERPROOF_EXTRACTOR_MODEL")
    if not model:
        raise RuntimeError("Set TAMPERPROOF_EXTRACTOR_MODEL to a model returned by /models")
    claims: list[dict] = []
    for source in manifest:
        text = (DATA / "sources" / source["filename"]).read_text(encoding="utf-8")
        prompt = """Extract up to 25 atomic, source-grounded claims about the named actor's observed activity.
Return ONLY a JSON array. Each object must have claim_text, attck_ids (array), confidence_words (array), and quote.
The quote must be copied verbatim and must directly support the full claim. Do not use outside knowledge.
Exclude generic mitigation advice, predictions, and claims that do not describe observed behavior.
Actor context: """ + source["actor"] + "\nSOURCE TEXT:\n" + text
        output, meta = chat(model, [{"role": "user", "content": prompt}], max_tokens=6000)
        rows = json_from_text(output)
        if not isinstance(rows, list):
            raise ValueError(f"Extraction did not return a list for {source['source_id']}")
        for i, row in enumerate(rows, 1):
            claim = {"claim_id": f"{source['source_id']}_c{i:03d}", "parent_claim_id": None,
                     "source_id": source["source_id"], "actor": source["actor"],
                     "claim_text": row["claim_text"], "attck_ids": row.get("attck_ids", []),
                     "confidence_words": row.get("confidence_words", []),
                     "quote": row["quote"], "mutation": "clean", "gold_flag": False}
            claims.append(claim)
        append_jsonl(LOG_DIR / "api_calls.jsonl", {"stage": "extract", "source_id": source["source_id"], **meta})
    write_jsonl(DATA / "claims.jsonl", claims)
    return claims
