from __future__ import annotations

import json
import random
from collections import defaultdict

from common import DATA, LOG_DIR, MUTATED, read_jsonl


def scores(records: list[tuple[dict, bool]]) -> dict:
    records = [(claim, flagged) for claim, flagged, *meta in records if not (meta and meta[0])]
    tp = sum(flag and c["gold_flag"] for c, flag in records)
    fp = sum(flag and not c["gold_flag"] for c, flag in records)
    fn = sum(not flag and c["gold_flag"] for c, flag in records)
    tn = sum(not flag and not c["gold_flag"] for c, flag in records)
    return {"n": len(records), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "catch_rate": tp / (tp + fn) if tp + fn else None,
            "false_alarm_rate": fp / (fp + tn) if fp + tn else None,
            "precision": tp / (tp + fp) if tp + fp else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}


def cluster_bootstrap(records: list[tuple[dict, bool]], metric: str, seed: int, samples: int = 2000) -> list[float] | None:
    by_source = defaultdict(list)
    for claim, flagged, *meta in records:
        by_source[claim["source_id"]].append((claim, flagged, *meta))
    sources = list(by_source)
    if len(sources) < 2:
        return None
    rng = random.Random(seed)
    values = []
    for _ in range(samples):
        draw = [rng.choice(sources) for __ in sources]
        sample = [item for source in draw for item in by_source[source]]
        value = scores(sample).get(metric)
        if value is not None:
            values.append(value)
    if not values:
        return None
    values.sort()
    return [values[int(.025 * (len(values)-1))], values[int(.975 * (len(values)-1))]]


def evaluate(seed: int = 84, samples: int = 2000) -> dict:
    claims = {c["claim_id"]: c for c in read_jsonl(MUTATED)}
    verdicts = read_jsonl(LOG_DIR / "verdicts.jsonl")
    latest = {}
    for row in verdicts:
        latest[(row["claim_id"], row["verifier"], row["run"])] = row
    grouped = defaultdict(list)
    for (claim_id, verifier, run), verdict in latest.items():
        claim = claims.get(claim_id)
        if claim:
            grouped[(verifier, run)].append((claim, bool(verdict["flagged"]), bool(verdict.get("abstain", False))))
    report = {"n_claims": len(claims), "n_sources": len({c["source_id"] for c in claims.values()}), "metrics": {}, "by_mutation": {}, "consistency": {}, "cost": {}}
    for (verifier, run), records in sorted(grouped.items()):
        overall = scores(records)
        if verifier in ("V4", "V5"):
            overall["n_total"] = len(records)
            overall["abstained"] = sum(abstain for _, _, abstain in records)
            overall["coverage"] = (len(records) - overall["abstained"]) / len(records) if records else None
        overall["catch_rate_ci95_source_bootstrap"] = cluster_bootstrap(records, "catch_rate", seed + run, samples)
        overall["false_alarm_rate_ci95_source_bootstrap"] = cluster_bootstrap(records, "false_alarm_rate", seed + run, samples)
        report["metrics"][f"{verifier}_run_{run}"] = overall
        for mutation in sorted({claim["mutation"] for claim, _, _ in records}):
            subset = [(c, f, abstain) for c, f, abstain in records if c["mutation"] == mutation]
            mutation_scores = scores(subset)
            if verifier in ("V4", "V5"):
                mutation_scores["n_total"] = len(subset)
                mutation_scores["abstained"] = sum(abstain for _, _, abstain in subset)
                mutation_scores["coverage"] = (len(subset) - mutation_scores["abstained"]) / len(subset) if subset else None
            report["by_mutation"].setdefault(f"{verifier}_run_{run}", {})[mutation] = mutation_scores
    for verifier in ("V2", "V3"):
        runs = defaultdict(dict)
        for (cid, v, run), row in latest.items():
            if v == verifier:
                runs[cid][run] = bool(row["flagged"])
        agreements = [len(set(v.values())) == 1 for v in runs.values() if len(v) >= 2]
        report["consistency"][verifier] = {"claims_with_all_runs": len(agreements), "unanimous_agreement_rate": sum(agreements)/len(agreements) if agreements else None}
    api_calls = read_jsonl(LOG_DIR / "api_calls.jsonl")
    for stage in ("extract", "verify"):
        rows = [x for x in api_calls if x.get("stage") == stage]
        known = [x.get("cost_usd") for x in rows if isinstance(x.get("cost_usd"), (int, float))]
        report["cost"][stage] = {"calls": len(rows), "prompt_tokens": sum(x.get("prompt_tokens") or 0 for x in rows), "completion_tokens": sum(x.get("completion_tokens") or 0 for x in rows), "reported_cost_usd": sum(known) if known else None}
    result_path = DATA / "results.json"
    prior_result = json.loads(result_path.read_text()) if result_path.exists() else {}
    output = {"status": "observed_run_results", **report}
    for key in ("manual_audit", "v5_false_alarm_adjudication", "extended_inference_attempt"):
        if key in prior_result:
            output[key] = prior_result[key]
    result_path.write_text(json.dumps(output, indent=2) + "\n")
    try:
        import matplotlib.pyplot as plt
        metrics = report["by_mutation"]
        verifiers = [v for v in ("V1_run_1", "V2_run_1", "V3_run_1", "V4_run_1") if v in metrics]
        muts = [m for m in ("M1", "M2", "M3", "M4") if any(m in metrics[v] for v in verifiers)]
        if verifiers and muts:
            width = .8 / len(verifiers)
            fig, ax = plt.subplots(figsize=(9, 5))
            for i, verifier in enumerate(verifiers):
                vals = [metrics[verifier].get(m, {}).get("catch_rate") or 0 for m in muts]
                ax.bar([x + (i-(len(verifiers)-1)/2)*width for x in range(len(muts))], vals, width, label=verifier.rsplit("_run", 1)[0])
            ax.set_xticks(range(len(muts)), muts); ax.set_ylim(0, 1); ax.set_ylabel("Catch rate"); ax.legend(); fig.tight_layout()
            fig.savefig(DATA / "catch_rates.png", dpi=180, metadata={"Software": None}); plt.close(fig)
    except ImportError:
        pass
    print(json.dumps(report, indent=2))
    return report
