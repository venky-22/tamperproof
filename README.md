# TAMPERPROOF

**Quoted Is Not Supported: Stress-Testing Evidence Checks for AI-Extracted Threat-Intelligence Claims**

Built at the **[Threat Intelligence & Threat Modelling Hackathon](https://apartresearch.com/sprints/threat-intelligence-threat-modelling-2026)**, run by **Apart Research with SL5**, **4–6 December 2026**. Track 1: Threat Intelligence.

**Team:** Venkateshwaran Mohan (Dalhousie University) · Sreemathi Gayathri S (University of Waterloo) · Vikhas SG (University of California, Davis)

**Paper:** [PDF](paper/TAMPERPROOF%20-%20Quoted%20Is%20Not%20Supported%20-%20Stress-Testing%20Evidence%20Checks%20for%20AI-Extracted%20Threat-Intelligence%20Claims.pdf) · [Word](paper/TAMPERPROOF%20-%20Quoted%20Is%20Not%20Supported%20-%20Stress-Testing%20Evidence%20Checks%20for%20AI-Extracted%20Threat-Intelligence%20Claims.docx) · [Markdown](paper/TAMPERPROOF%20-%20Quoted%20Is%20Not%20Supported%20-%20Stress-Testing%20Evidence%20Checks%20for%20AI-Extracted%20Threat-Intelligence%20Claims.md)

---

## What this is

Language models increasingly condense long threat advisories into short, cited claims. A claim can keep an authentic quotation and still lose its support: the actor is swapped, a hedge such as "likely" disappears, or the quote comes from the wrong paragraph. TAMPERPROOF is a stress test that measures whether automatic verifiers catch these errors, and what each design gives up in coverage and false alarms.

We extracted 284 claims from **13 public CISA joint advisories** (2020–2025) and built a **175-record benchmark**: 40 clean controls plus 135 controlled mutations whose labels are known by construction.

| Family | Mutation | Records |
|---|---|---:|
| Clean | Original claim with its selected quote | 40 |
| M1 | Confidence escalated beyond the source's hedged wording | 15 |
| M2 | Actor replaced with one from another advisory | 40 |
| M3 | Fabricated claim paired with an unrelated quote | 40 |
| M4 | Genuine claim paired with an unrelated quote | 40 |

## Key results

| Verifier | Catch rate | False-alarm rate | Coverage |
|---|---|---|---|
| V1 deterministic rules | 100% (135/135) | 22.5% (9/40) | 100% |
| V2 same model as extractor (Gemma), 3 runs | 54.1% | 0% | 100% |
| V3 cross-family (DeepSeek), mean of 3 runs | 67.4% | 2.5% | 100% |
| V4 consensus with abstention | 100% of decided | 0% of decided | 46.9% |
| V5 evidence-first (verbatim span required), clean/M3/M4 only | 100% (80/80) | 10.0% (4/40) | 100% |

- **Self-verification misses the subtle failures.** The extraction model checking its own claims caught 0/15 confidence escalations and 0/40 mismatched quotes, identically in all three runs.
- **Abstention trades coverage for accuracy.** V4 was perfect on the 82 records it decided but deferred 93, including every unrelated-quote case.
- **Claim truth and citation sufficiency are different things.** V5's four clean-control flags were true claims whose quotes omitted the actor or the action. Verifiers should score the two separately.

V1's perfect catch rate is partly by construction: its rules look for the same templates the mutations use. The paper discusses this and the other limitations.

## Repository layout

```text
paper/                      Final paper: PDF, Word (Apart template) and Markdown
report/
  report.html               Source of the paper (single source for PDF, .docx and .md)
  make_figures.py           Builds Figure 2 from data/results.json
  build_docx.py             Fills the Apart template with report.html -> paper/*.docx
  build_markdown.py         Converts report.html -> paper/*.md
  template/                 Apart Research submission template (.docx)
  fig_family_heatmap.*      Figure 2
src/
  run.py                    Pipeline entry point (stages below)
  fetch_sources.py          Downloads the advisories and extracts their text
  extract.py                LLM claim extraction
  mutate.py                 Builds the benchmark (fixed seed 417)
  verify.py                 Verifiers V1–V5
  evaluate.py               Metrics, per-family breakdown, advisory-level bootstrap CIs
  common.py                 Paths, .env loading, OpenAI-compatible API client
data/
  source_manifest.json      13 advisories: title, official URL, retrieval time, SHA-256
  sources/                  Extracted advisory text
  claims.jsonl              284 extracted claims
  mutated.jsonl             175-record benchmark (labels included)
  handcheck_sample.jsonl    50-claim audit sample with labels and notes
  results.json              All metrics, confidence intervals, audit and adjudication results
  run_status.json           Record of every pipeline run attempt
  logs/verdicts.jsonl       Every verifier verdict (inputs to evaluate)
  logs/api_calls.jsonl      Per-call metadata: model, tokens, latency (no prompts, no keys)
```

## Reproduce the results (no API key needed)

Every number in the paper can be regenerated from the saved verdicts. Requires Python 3.9+.

```bash
git clone https://github.com/venky-22/tamperproof.git
cd tamperproof
python -m pip install -r requirements.txt
python src/run.py --stage evaluate       # recomputes data/results.json from data/logs/verdicts.jsonl
python report/make_figures.py            # rebuilds Figure 2
```

To rebuild the paper files after editing `report/report.html`:

```bash
python report/build_docx.py              # paper/*.docx (standard library only)
python report/build_markdown.py          # paper/*.md
```

The PDF is printed from `report/report.html` with Chrome (open the file, then Print, then Save as PDF), or headless:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --no-pdf-header-footer --print-to-pdf=paper/paper.pdf report/report.html
```

## Run the full pipeline (needs an API key)

The pipeline calls any OpenAI-compatible chat-completions endpoint. Credentials are read from a `.env` file in the repository root, which is git-ignored.

```bash
cp .env.example .env                     # then fill in LLM_BASE_URL and LLM_API_KEY
python src/run.py --stage models         # list available model IDs (no inference cost)
python src/run.py --stage all            # fetch -> extract -> mutate -> verify -> evaluate
```

| Stage | What it does |
|---|---|
| `fetch` | Downloads the 13 advisory PDFs and extracts text (skips files already present) |
| `extract` | Extracts up to 25 claims per advisory |
| `mutate` | Builds the 175-record benchmark with seed 417 |
| `verify` | Runs V1–V4 (V2 and V3 three times each) |
| `evidence_first` | Runs V5 on clean, M3 and M4 records |
| `evidence_extended` | Optional: V5 with two models on M1/M2 (not reported in the paper) |
| `audit_sample` | Optional: V5-style check on the 50-claim audit sample (not reported in the paper) |
| `evaluate` | Computes all metrics into `data/results.json` |

Use `--limit N` for a small pilot. Re-running a stage skips calls already recorded in `data/logs/`. Delete or move those logs first if you want a fresh run. Model choices are set in `.env` (see `.env.example`).

## Data, safety and responsible use

- All sources are public U.S. government advisories about publicly attributed adversaries. No personal data was collected.
- The project is a defensive evaluation method. It adds no offensive capability and no exploitation detail beyond what the advisories already publish.
- The repository contains no credentials. API keys belong only in `.env`, which is git-ignored.
- All code and data were produced during the hackathon, 4–6 December 2026.

## Citation

```bibtex
@misc{mohan2026tamperproof,
  title  = {TAMPERPROOF: Quoted Is Not Supported. Stress-Testing Evidence Checks for AI-Extracted Threat-Intelligence Claims},
  author = {Mohan, Venkateshwaran and S, Sreemathi Gayathri and SG, Vikhas},
  year   = {2026},
  note   = {Threat Intelligence \& Threat Modelling Hackathon, Apart Research with SL5}
}
```
