# RocketBot

RocketBot is a Retrieval-Augmented Generation (RAG) chatbot designed to help University of Toledo students quickly find accurate information about courses, academic programs, university policies, campus resources, and other UToledo-related topics.

**Live app:** [rocketbot.zackhengartner.workers.dev](https://rocketbot.zackhengartner.workers.dev/)

Instead of relying directly on an Large Language Model (LLM) for hopefully having this kind of knowledge from its training, we utilize relevant public data that UToledo provides to give the LLM further context to allow for better responses.

## Project Goal

University information is spread across course catalogs, department webpages, policy documents, and other university resources. Finding an answer can require searching through several different pages or documents.

RocketBot aims to provide a single interface where students can ask Utoledo related questions such as:

- What are the prerequisites for EECS 3540?
- What courses are required for the Computer Science and Engineering degree?
- How many co-op rotations are required for engineering students?
- What are the requirements to graduate?
- How do I withdraw from a course?
- What academic resources are available to students?

The system retrieves relevant information from official Utoledo sources and uses it to generate a response with references to the original sources.

## How It Works

RocketBot uses Retrieval-Augmented Generation (RAG).

```text
University of Toledo Data
        │
        ▼
   Data Ingestion
        │
        ▼
 One Record per Item
        │
        ├────────────────────┐
        ▼                    ▼
    Embeddings        BM25 Keyword Index
        │                    │
        ▼                    │
   Vector Database           │
        │                    │       Student Question
        │                    │              │
        └──────────┬─────────┴──────────────┘
                   ▼
   Hybrid Search (vector + BM25, rank fusion)
                   │
                   ▼
           Top 4 Catalog Records
                                   │
                                   ▼
                           LLM + Retrieved Context
                                   │
                                   ▼
                           Answer + Sources
```

When a user asks a question:

1. FastAPI runs hybrid retrieval. It embeds the question and searches Vectorize, and it also searches a local BM25 keyword index over the same catalog export. It takes up to 25 results from each and combines the two rankings with reciprocal rank fusion. Course codes, programs and plans named in the question get priority. The top 4 records are kept.
2. If those records answer a course-offering or concurrent-enrollment question directly, the backend replies from the catalog fields. Otherwise Groq writes an answer using only the retrieved records.
3. If nothing relevant is found, RocketBot says so and doesn't call the model.
4. The frontend displays the answer and the original catalog links.

## Tech Stack

### Frontend

- React 19
- Vite 8
- Oxlint for linting

### Backend

- Python
- FastAPI

### RAG / AI

- Cloudflare Workers AI with `@cf/baai/bge-small-en-v1.5` for embeddings
- Groq with `openai/gpt-oss-20b` as the default answer model

### Database

- Cloudflare Vectorize for storing and searching catalog embeddings
- An in-process BM25 index built from `ingestion/catalog.jsonl` for keyword search

### Data Collection

- UToledo catalog CSV and Excel workbooks
- Python with pandas and openpyxl for ingestion and JSONL export

### Deployment

- Frontend on Cloudflare: [rocketbot.zackhengartner.workers.dev](https://rocketbot.zackhengartner.workers.dev/)
- FastAPI backend on Render, running hybrid retrieval with `openai/gpt-oss-20b`

## Data Sources

The index covers the 2026–2027 UToledo catalog. It holds **1,041 records**:

| Category | Records |
| --- | ---: |
| Courses (25 subjects) | 837 |
| Degree requirements (21 majors) | 112 |
| Plans of study | 48 |
| Academic policy sections | 44 |

The source spreadsheets are in [ingestion/](ingestion/). Each record keeps its catalog URL and year, so answers can link to the original source.

Possible future sources include co-op information, student services, financial aid, and parking and transportation pages.

## Project Structure

```text
RAG_PROJECT/
│
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── .oxlintrc.json
│   ├── public/
│   └── src/
│       ├── assets/
│       │   └── toledo.png
│       ├── main.jsx
│       ├── App.jsx
│       └── index.css
│
├── backend/
│   ├── main.py                  # FastAPI app and POST /ask
│   ├── rate_limit.py            # per-IP limit on /ask
│   ├── requirements.txt
│   ├── .env.example
│   ├── rag/
│   │   ├── retrieval.py         # semantic and hybrid retrieval
│   │   └── keyword.py           # BM25 index and rank fusion
│   └── services/
│       ├── cloudflare_client.py # Workers AI embeddings and Vectorize
│       └── groq_client.py       # answer generation
│
├── ingestion/                   # source spreadsheets, catalog export, indexing
│
├── evaluation/
│   ├── run_eval.py              # answer evaluation (development, validation, test)
│   ├── build_heldout_set.py     # builds the 120 held-out questions
│   ├── compare_retrieval.py     # six retrieval methods on all three sets
│   ├── serve_variant.py         # local backend for evaluation runs
│   └── runs/                    # saved runs: development/, validation/, test/, retrieval/
│
├── findings.md                  # retrieval and answer evaluation results
└── README.md
```

## Getting Started

### Frontend

The React + Vite frontend in `frontend/` sends questions to the FastAPI backend.

Requires Node.js 20.19+ or 22.12+.

```bash
cd frontend
npm install
npm run dev
```

Available scripts:

- `npm run dev` - start the Vite dev server with hot module reloading
- `npm run build` - build for production into `frontend/dist/`
- `npm run preview` - serve the production build locally
- `npm run lint` - lint the code with Oxlint

### Backend

Copy `backend/.env.example` to `backend/.env` and fill in your Cloudflare account ID, Cloudflare API token, and Groq API key. Start the backend from the repo root with `uv`. [Example settings](backend/.env.example)

```bash
uv run --with-requirements backend/requirements.txt python -m uvicorn backend.main:app --reload
```

`/ask` allows five questions per minute per IP on a single backend instance.

### Enable hybrid retrieval

Run the ingestion and normalization steps under [Catalog Index](#catalog-index) to generate `ingestion/catalog.jsonl`, then set `ROCKETBOT_RETRIEVAL=hybrid` and restart the backend. Use the same catalog export that was uploaded to Vectorize. Set `ROCKETBOT_RETRIEVAL=semantic` to switch back.

On Render, use the repo root and this build command to generate the local keyword catalog before enabling hybrid.

```bash
pip install -r backend/requirements.txt -r ingestion/requirements.txt && (cd ingestion && python ingest.py) && python ingestion/normalize_catalog.py
```

### Catalog Index

Run these commands in PowerShell from the repo root to set up a new index or update the catalog.

```powershell
Push-Location ingestion
uv run --with-requirements requirements.txt python ingest.py
Pop-Location
uv run python ingestion/normalize_catalog.py
uv run --with-requirements backend/requirements.txt python -m ingestion.index_catalog --create-index
```

## Retrieval

Each course, degree requirement, plan of study, and policy section is stored as one record rather than split into fixed-size chunks. Each record holds the text and its metadata.

Example:

```json
{
    "id": "2026-2027:course:eecs-3540",
    "content": "Course information...",
    "title": "EECS 3540",
    "category": "course",
    "course_code": "EECS 3540",
    "url": "https://...",
    "catalog_year": "2026-2027"
}
```

Vector search uses cosine similarity. BM25 matches keywords and gives titles extra weight. Hybrid retrieval combines the two rankings.

We also tested a cross-encoder reranker, smaller plan-of-study chunks, and Top-K values of 1, 4, 10 and 25. Reranking and smaller chunks both lowered recall, so the defaults stay hybrid, one record per item, and K=4. [findings.md](findings.md) has the details.

## Evaluation

RocketBot was tuned on a small development set, so we also wrote 120 new questions after freezing the system. They are split into a 60-question validation set for choosing settings and a 60-question test set that was run once. Full results are in [findings.md](findings.md).

**Retrieval.** Six methods were scored on all three sets. Hybrid retrieval led semantic search by 30 points of Recall@4 on development questions, but only by 4 points on validation (92.0% vs. 88.0%) and 3 points on test (82.7% vs. 79.3%). Those smaller gaps aren't statistically clear. Part of the development gain was overfitting, and a reranker and smaller plan chunks we had dropped tie hybrid on new questions.

**Answers.** Each question is sent to `POST /ask`. An automatic grader checks it for key facts, a citation and a correct abstention when the catalog can't answer, and every miss is then checked against the catalog. After review, the live configuration (hybrid + `gpt-oss-20b`) passed 56 of 60 validation questions and 55 of 60 test questions. The test set was run once, and the strict auto-grader scored it 51 of 60. `gpt-oss-120b` passed 57 of 60 on validation, within the pre-registered margin, so the live app keeps the smaller model. It abstained correctly on all 10 out-of-scope test questions, and 3 of the 120 held-out answers stated something untrue.

[evaluation/README.md](evaluation/README.md) explains how to reproduce both evaluations.

## Disclaimer

RocketBot is a student project and is not an official University of Toledo service.

Although the system retrieves information from official university sources, generated responses may contain errors or outdated information. Users should verify important academic, financial, or university policy information using the linked official University of Toledo sources.

## Team

Developed as a student project for the University of Toledo.

**Team Members**

- Zackery Hengartner
- Michael Larson
- Nicole Bertoni
- Livia Shrestha

## 📄 License

This project is intended for educational and academic use.
