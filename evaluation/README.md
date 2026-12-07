# RocketBot Evaluation Harness

Benchmarks for **RocketBot**'s retrieval and answers. Results and conclusions are in [findings.md](../findings.md).

The answer evaluation (`run_eval.py`) uses the Python standard library.

## Question sets

| Set | File | Questions | Role |
| --- | --- | ---: | --- |
| Development | `RocketBot_Evaluation_Questions_20.csv`, `retrieval_gold.json`, `retrieval_cross_program.json` | 20 answer, 31 retrieval | Used while building and tuning RocketBot. Scores here are optimistic. |
| Validation | `heldout_questions.csv`, `split=validation` | 60 (50 answer + 10 refuse) | Compare methods and pick settings. |
| Test | `heldout_questions.csv`, `split=test` | 60 (50 answer + 10 refuse) | Run once on the final configuration and report as is. |

[build_heldout_set.py](build_heldout_set.py) builds the held-out CSV and documents how it was made. The system was frozen at commit `4e8e720` before the held-out questions were written. Target records were drawn at random with fixed seeds, skipping every record and course the development set uses. Each category was split in half at random.

The selection rule was fixed before any held-out answers were seen: keep the deployed configuration (hybrid retrieval, `openai/gpt-oss-20b`, catalog-field answers on) unless another configuration passes more than 2 more validation questions.

Held-out rows carry a `key_facts` column. Facts are separated by `|` and alternatives by `~`, and a fact that starts with `re:` is a regular expression. An answerable question passes when at least 60% of its facts appear in the answer. A refusal passes when the answer says the information isn't there, doesn't invent details, and mentions its key fact.

### Running the held-out evaluation

Start a local backend for a configuration. [serve_variant.py](serve_variant.py) switches off the per-IP limit and can turn off the catalog-field answers:

```bash
ROCKETBOT_RETRIEVAL=hybrid GROQ_MODEL=openai/gpt-oss-20b uv run --with-requirements backend/requirements.txt python -m evaluation.serve_variant --port 8012
```

Then score one split. The Groq free tier allows 8,000 tokens per minute per model, so keep a delay and let failed requests retry:

```bash
python evaluation/run_eval.py --csv evaluation/heldout_questions.csv --split validation \
  --endpoint http://127.0.0.1:8012/ask --delay 15 --retries 4 --retry-wait 45 --out-dir evaluation/runs/validation/hybrid-20b
```

Compare all retrieval methods on the development, validation and test sets with 95% bootstrap intervals:

```powershell
uv run --with-requirements backend/requirements.txt python -m evaluation.compare_retrieval
```

## Retrieval Comparison

Generate the catalog export and run the comparison from the repo root with the Cloudflare credentials in `backend/.env`:

```powershell
uv run python ingestion/normalize_catalog.py
uv run --with-requirements backend/requirements.txt python -m evaluation.run_retrieval_eval
```

Use an export that matches the Vectorize index. The comparison takes up to 25 results each from Vectorize cosine search and BM25 over the local export. BM25 skips common question words and gives titles extra weight. Hybrid combines both lists with reciprocal rank fusion and makes room for plans or degree requirements the question asks for. The comparison calls Cloudflare directly and skips the chatbot's exact-course lookup and answer generation.

The script averages Recall@K, Precision@K, and MRR@K at 1, 4, 10, and 25. It also shows precision as a percentage of the highest possible precision for that cutoff and set of labels. It uses the record IDs in `retrieval_gold.json` to score 15 questions. The four abstention questions and the source-navigation question stay in the answer evaluation.

Run with `--cross-program` to score 16 additional questions about courses, plans, and policies. These labels include cases where the answer needs both a course record and a plan for a specific program or concentration.

Each completed run gets its own timestamped folder under `evaluation/results/retrieval/`. Open `report.md` for the score table, the rank of each labeled record, and each method's first result. `results.json` keeps the full rankings and per-question scores. Use `--out-dir` to save the run history elsewhere.

## Contents

- `RocketBot_Evaluation_Questions_20.csv` — 20 benchmark questions across 20 advising categories (`16` answerable questions + `4` out-of-scope / missing-data abstention checks), each paired with a gold-standard expected answer, pass/fail rubric (`pass_if`), dataset evidence path, and official UToledo reference URLs.
- `run_eval.py` — CLI benchmark runner configured for RocketBot's FastAPI `POST /ask` endpoint (or `--dry-run` mock mode), scoring every response and writing JSON, CSV, and slide-ready Markdown reports.
- `README.md` — this usage guide.

## API Contract (`backend/main.py`)

By default, `run_eval.py` targets RocketBot's `POST /ask` endpoint using the exact request/response schema in `backend/main.py`:

- **Request:** `POST` JSON `{"question": "<str>"}`
- **Response:** `{"answer": "<str>", "sources": [{"title": "<str>", "url": "<str>", "catalog_year": "<str>"}]}`

Fallback parsing for common alternative field names (`response`/`reply`/`text`, `citations`/`references`/`documents`) is still supported when testing other endpoints.

## Running Against the Local FastAPI Backend

Start the backend from the repo root:

```bash
uv run --with-requirements backend/requirements.txt python -m uvicorn backend.main:app --reload
```

Then run the full 20-question benchmark (defaults to `http://127.0.0.1:8000/ask`):

```bash
python3 evaluation/run_eval.py
```

## Running Against the Hosted Render Backend

Pass the hosted Render URL via `--endpoint`:

```bash
python3 evaluation/run_eval.py --endpoint https://<your-render-url>/ask
```

Or configure it via environment variable:

```bash
export ROCKETBOT_API_URL="https://<your-render-url>/ask"
python3 evaluation/run_eval.py
```

For a quick 5-question smoke test against the live backend:

```bash
python3 evaluation/run_eval.py --endpoint https://<your-render-url>/ask --limit 5
```

## Offline Pipeline Verification (Dry Run — No Live Server Needed)

Verify the full scoring and report-generation pipeline locally using deterministic mock responses (`16` passing + `4` intentional failing examples across common RAG failure modes):

```bash
python3 evaluation/run_eval.py --dry-run
```

Dry-run outputs are explicitly labeled **`DRY RUN`** in stdout, `eval_results.json`, `eval_results.csv`, and `eval_summary.md` so mock verification runs are never confused with live benchmark scores.

To write dry-run outputs to a temporary folder and keep the repo working tree clean:

```bash
python3 evaluation/run_eval.py --dry-run --out-dir /tmp/rocketbot-dryrun
```

## CLI Options

Override endpoint fields, headers, timeouts, or output location with CLI flags:

```bash
python3 evaluation/run_eval.py \
  --endpoint https://<your-render-url>/ask \
  --timeout 45 \
  --delay 0.5 \
  --out-dir evaluation/results
```

| Flag | Default | Description |
| --- | --- | --- |
| `--endpoint` | `$ROCKETBOT_API_URL` or `http://127.0.0.1:8000/ask` | RocketBot `POST /ask` endpoint URL |
| `--method` | `POST` | HTTP method (`POST` JSON body or `GET` query parameter) |
| `--question-field` | `question` | Request JSON key (supports dot-paths) or `GET` query param |
| `--answer-field` | `answer` | Response JSON path for model answer text |
| `--sources-field` | `sources` | Response JSON path for returned sources/citations (`title`, `url`, `catalog_year`, etc.) |
| `-H`, `--header` | *(none)* | Extra HTTP header (`Key: Value`), repeatable |
| `--timeout` | `30` | Per-request timeout in seconds |
| `--delay` | `0` | Optional pause (seconds) between live requests |
| `--limit` | *(all 20)* | Run only the first `N` questions for a quick smoke test |
| `--split` | *(all rows)* | Only score rows with `split=validation` or `split=test` |
| `--retries` | `0` | Retry a question after a 429, 5xx or connection error |
| `--retry-wait` | `30` | Seconds to wait before each retry |
| `--rescore` | *(none)* | Path to an earlier `eval_results.json`. Grades its saved answers again with the current scorer and makes no API calls |
| `--min-fact-recall` | `0.60` | Minimum key-fact recall required to pass an answerable row |
| `--out-dir` | `evaluation/results` | Output directory for generated reports |
| `--dry-run` | `false` | Test pipeline end-to-end with deterministic mock responses |

## Output Artifacts

Each run generates three files in `--out-dir`:

1. **`eval_results.json`** — full structured run metadata, overall & grouped aggregates, and per-question diagnostics (matched/missing facts, returned sources, latency, error status).
2. **`eval_results.csv`** — flat tabular per-question results for spreadsheets or slide charts.
3. **`eval_summary.md`** — slide-ready Markdown report with:
   - Overall metrics table
   - Breakdown by `expected_behavior` (`answer` vs `abstain`)
   - Breakdown by `category`
   - Failed-question diagnostics with `pass_if` rubric and missing key facts

## Metrics Reported for the Final Presentation & Demo

- **Overall Pass Rate:** Percentage of all 20 questions passing every applicable check (fact recall, polarity, citation presence, and abstention accuracy).
- **Key-Fact Recall:** Fraction of verifiable ground-truth facts extracted from each expected answer (course codes like `EECS 4760`, minimum grades like `C-`/`D-`, credit totals/ranges, term ordinals, and official resource names) present in RocketBot's answer.
- **Citation Presence & Official Reference Match:** Whether RocketBot returns at least one source/URL (structured `sources` or inline URL), and whether it matches the question's official UToledo reference URL or source file.
- **Out-of-Scope Abstention Accuracy (`4` abstain rows):** Whether RocketBot accurately declines to invent missing room/time schedules (`RB-07`), blank catalog terms (`RB-08`), transfer equivalencies (`RB-19`), or semester withdrawal deadlines (`RB-20`) without hallucinating specifics, while also tracking **False Abstention Rate** on the `16` answerable questions.
- **Response Latency:** End-to-end HTTP latency reported as **mean**, **p50 (median)**, and **p95** in milliseconds.
