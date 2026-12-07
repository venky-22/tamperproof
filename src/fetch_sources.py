from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from common import DATA


def fetch() -> int:
    from pypdf import PdfReader  # imported here so other stages run without pypdf

    manifest = json.loads((DATA / "source_manifest.json").read_text())
    source_dir = DATA / "sources"
    source_dir.mkdir(parents=True, exist_ok=True)
    completed = 0
    for item in manifest:
        dest = source_dir / item["filename"]
        if dest.exists() and dest.stat().st_size > 1000:
            completed += 1
            continue
        req = urllib.request.Request(item["url"], headers={"User-Agent": "TAMPERPROOF-research/0.1"})
        with urllib.request.urlopen(req, timeout=60) as response:
            pdf = response.read()
        tmp = dest.with_suffix(".pdf")
        tmp.write_bytes(pdf)
        reader = PdfReader(str(tmp))
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
        dest.write_text(text, encoding="utf-8")
        item["retrieved_at"] = datetime.now(timezone.utc).isoformat()
        item["sha256"] = __import__("hashlib").sha256(pdf).hexdigest()
        item["page_count"] = len(reader.pages)
        tmp.unlink(missing_ok=True)
        completed += 1
    (DATA / "source_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return completed


if __name__ == "__main__":
    print(f"Fetched/existing sources: {fetch()}")
