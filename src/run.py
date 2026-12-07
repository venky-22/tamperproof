from __future__ import annotations

import argparse
import sys
import urllib.error
from extract import extract
from fetch_sources import fetch
from mutate import mutate
from verify import verify, verify_evidence_first, verify_evidence_first_extended, verify_audit_sample
from evaluate import evaluate
from common import list_models


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=["models", "fetch", "extract", "mutate", "verify", "evidence_first", "evidence_extended", "audit_sample", "evaluate", "all"], default="all")
    p.add_argument("--limit", type=int)
    p.add_argument("--runs", type=int, default=3)
    args = p.parse_args()
    stages = ["models", "fetch", "extract", "mutate", "verify", "evaluate"] if args.stage == "all" else [args.stage]
    try:
        for stage in stages:
            if stage == "models":
                for model in list_models(): print(model.get("id", model.get("name", "unknown")))
            elif stage == "fetch": fetch()
            elif stage == "extract": extract(args.limit)
            elif stage == "mutate": mutate()
            elif stage == "verify": verify(args.runs, args.limit)
            elif stage == "evidence_first": verify_evidence_first()
            elif stage == "evidence_extended": verify_evidence_first_extended()
            elif stage == "audit_sample": verify_audit_sample()
            elif stage == "evaluate": evaluate()
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", None)
        if getattr(reason, "errno", None) == 8 or "Name or service not known" in str(reason):
            print("Network/DNS unavailable: could not reach the public source or model API host.", file=sys.stderr)
        else:
            print(f"Network request failed ({type(exc).__name__}).", file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
