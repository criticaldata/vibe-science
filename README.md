# Vibe Science: scripts and screening records for a scoping review

Everything behind the PRISMA-ScR flow of *The Rise of "Vibe Science": A Scoping Review of How AI Delegation May Erode Scientific Rigour in Healthcare Research* ([preprint on TechRxiv](https://doi.org/10.36227/techrxiv.175606229.90717623/v1)): the search and filtering scripts, the exact query strings, the model settings, every per-record screening output, the human reconciliation sheets, the validation audit and the reconciled metrics. PDFs are not in the repository (licences); the `data/` files hold bibliographic screening metadata only.

## Pipeline

| Step | Script | Input | Output |
|---|---|---|---|
| 1 | `scripts/part-1-get-titles-links-pubmed.py` | PubMed query inside the script (NCBI E-utilities) | `data/pubmed_624_raw.csv` (624 records, 6 Dec 2025) |
| 2 | `scripts/part-2-filtering.py` | `pubmed_624_raw.csv` | `data/pubmed_624_filtering_results.csv` (39 passed, 585 excluded) |
| 2b | audit of the 585 exclusions (`random_state=42`) | `pubmed_624_filtering_results.csv` | `data/pubmed_585_random100_audit.csv` (100 records, 3 false negatives) |
| 3 | `scripts/part3-chatgpt-review.py` | the 39 passed records | `data/pubmed_39_gpt51_reviewed.csv` (26 raw Include, 20 after the cap) |
| 4 | `scripts/reconcile-22sep.py` | GPT-5.1 output + two reviewer workbooks | `data/pubmed_39_human_reconciliation.xlsx` (39 records, 18 included) |
| 5 | Scopus web export (manual) | query below | `data/scopus_862_raw_export.csv` (862 records, 325 unique after deduplication) |
| 6 | GPT-5.5 Pass 1 (no standalone script) | 325 unique records | `data/scopus_327_gpt55_screened.xlsx` (28 included, 299 excluded rows, 297 unique) |
| 7 | human check of Pass 1 | the 28 Pass 1 records | `data/scopus_28_second_review.csv` (1 not retrieved, 12 included, 15 excluded) |
| 8 | Claude Pass 2 (interactive, no script) | the 297 unique GPT-5.5 exclusions | `data/scopus_299_claude_second_screen.xlsx` (25 flagged, 3 included) |
| 9 | counts reconciliation | all of the above | `data/reconciled_metrics_summary.json` |

## Data files

| File | Rows / sheets |
|---|---|
| `pubmed_624_raw.csv` | 624 rows, 7 columns |
| `pubmed_624_filtering_results.csv` | 624 rows, 12 columns (`included` True 39, False 585) |
| `pubmed_585_random100_audit.csv` | 100 rows, 9 columns |
| `pubmed_39_gpt51_reviewed.csv` | 39 rows, 16 columns |
| `pubmed_39_human_reconciliation.xlsx` | 2 sheets: `reconciliation` (39 records), `summary` |
| `scopus_862_raw_export.csv` | 862 rows, 15 semicolon-delimited columns |
| `scopus_327_gpt55_screened.xlsx` | 3 sheets: `Summary`, `Included_28`, `Excluded_299` |
| `scopus_28_second_review.csv` | 28 rows, 8 columns |
| `scopus_299_claude_second_screen.xlsx` | 6 sheets: `README`, `Full_text_26`, `Review_26`, `Medium_low_excludes`, `Duplicates`, `All_299` |
| `reconciled_metrics_summary.json` | PRISMA-ScR counts, agreement statistics, cap audit, 33-study characteristics |

## Databases and query strings

**PubMed**, searched 6 December 2025, `2023:2025[pdat]`, no filters. Query as submitted:

```text
("large language model*" OR "generative AI" OR "ChatGPT") AND ("research integrity" OR "reproducibility" OR "peer review" OR "scientific misconduct") AND ("biomedical" OR "health" OR "clinical research") AND (2023:2025[pdat])
```

Verbatim NCBI `QueryTranslation` (624 records):

```text
("large language model*"[All Fields] OR "generative AI"[All Fields] OR "ChatGPT"[All Fields]) AND ("research integrity"[All Fields] OR "reproducibility"[All Fields] OR "peer review"[All Fields] OR "scientific misconduct"[All Fields]) AND ("biomedical"[All Fields] OR "health"[All Fields] OR "clinical research"[All Fields]) AND 2023/01/01:2025/12/31[Date - Publication]
```

**Scopus**, searched 23 September 2026, publication years 2023 to 2025, no filters (default web-interface search; the field wrapper was not archived):

```text
("large language model*" OR "generative AI" OR "ChatGPT" OR "GPT 5" OR "LLM") AND ("research integrity" OR "reproducibility" OR "peer review" OR "scientific misconduct" OR "hallucination" OR "fabrication") AND ("biomedical" OR "health*" OR "clinical research" OR "medicine" OR "medical")
```

## Screening models and settings

| Pass | Model and settings | Notes |
|---|---|---|
| PubMed, title and abstract | OpenAI `gpt-5.1`, `temperature=0.3`, `max_completion_tokens=300`, JSON output | `MAX_PAPERS = 20` cap fired: 26 raw Include, 20 after the cap (6 trimmed). All 39 records were screened by humans, so the cap lost no study. |
| Scopus Pass 1 | OpenAI `gpt-5.5`, `temperature=0.3`, 23 Sep 2026 | Same structured prompt as the PubMed pass. |
| Scopus Pass 2 | Anthropic Claude, 2 Oct 2026, interactive, blind to GPT-5.5 rationales | Exemplar-anchored on Table S2 and the 30 studies included at that point. Checkpoint, API script and verbatim prompt were not archived; per-record verdicts and rationales are in the workbook. |

## Reconciled PRISMA-ScR counts

1,486 identified (624 PubMed + 862 Scopus) -> 537 duplicates (532 against PubMed/MEDLINE, 5 within Scopus) -> 949 screened -> 875 excluded at title and abstract (603 PubMed: 585 filter + 18 LLM/human; 272 Scopus) -> 74 sought (21 + 53) -> 7 not retrieved (0 PubMed; 7 Scopus: 1 Pass 1, Zhang 2025, + 6 Pass 2) -> 67 assessed (21 + 46) -> 34 excluded (3 PubMed + 31 Scopus) -> **33 included** (18 PubMed + 15 Scopus; 10 empirical studies, 6 reviews, 8 guidelines, protocols or frameworks, 9 commentaries or perspectives).

## How to run

```bash
pip install -r requirements.txt

# PubMed retrieval (live index, see note)
python scripts/part-1-get-titles-links-pubmed.py

# Deterministic filter: 624 -> 39 passed / 585 excluded
mkdir -p /tmp/filter && cp scripts/part-2-filtering.py /tmp/filter/
cp data/pubmed_624_raw.csv /tmp/filter/pubmed_llm_research_integrity_results.csv
python /tmp/filter/part-2-filtering.py      # writes filtering_results_full.csv next to the script

# GPT-5.1 pass (needs OPENAI_API_KEY in scripts/.env)
python scripts/part3-chatgpt-review.py
```

Step 2 reproduces `data/pubmed_624_filtering_results.csv` exactly. Live PubMed queries drift from the 6 December 2025 snapshot (re-indexing and `[pdat]` updates return more than 624 records), so keep `pubmed_624_raw.csv` as the citable state. LLM calls need `OPENAI_API_KEY`, are not bit-reproducible, and `part3-chatgpt-review.py` reads every row of its input, so reduce the input to the 39 rows with `included == True` first. `reconcile-22sep.py` documents how the reconciliation workbook was built; the reviewer workbooks it reads are not deposited.

## Known limitations and provenance

- No PDFs (licences); the records are titles, abstracts and screening decisions only.
- The PubMed and Scopus queries differ in 9 months of search window and in terms (Scopus adds `GPT 5`, `LLM`, `hallucination`, `fabrication`, `medicine`, `medical` and truncates `health*`), so the arms are not like for like.
- The random-100 audit of the 585 PubMed keyword exclusions found a strict false-negative rate of 3.0% (3/100; 95% Clopper-Pearson CI 0.62% to 8.52%).
- The Claude Pass 2 checkpoint, API script and verbatim prompt were not archived, and exemplar anchoring on the included studies may bias it towards similar records.
- Scopus Pass 1 and the GPT-5.5 prompt have no standalone script in this repository.

## Preprint and citation

See `CITATION.cff`.

- **Preprint (24 August 2025, earlier version):** Rose I, Celi LA, Corti C, Ellen J, Fiske A, Kebede M, Kwak GH, Lunde TM, Cajas Ordóñez S, Pucher G, Sadrolashrafi M, Sauer CM. The Rise of "Vibe Science": How AI Threatens Scientific Rigor. *TechRxiv*. 2025. https://doi.org/10.36227/techrxiv.175606229.90717623/v1
- **Scoping-review manuscript (2026):** Alberto IR, Cajas Ordóñez S, Celi LA, Corti C, Ellen J, Fiske A, Kebede M, Kwak HG, Lunde TM, Pucher G, Sadrolashrafi M, Sauer CM. The Rise of "Vibe Science": A Scoping Review of How AI Delegation May Erode Scientific Rigour in Healthcare Research.

## License

MIT License, see `LICENSE`. `data/` contains bibliographic screening metadata only, no full-text PDFs.
