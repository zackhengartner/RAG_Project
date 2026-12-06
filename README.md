# RocketBot

RocketBot is a Retrieval-Augmented Generation (RAG) chatbot designed to help University of Toledo students quickly find accurate information about courses, academic programs, university policies, campus resources, and other UToledo-related topics.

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
  Text Chunking
        │
        ▼
    Embeddings
        │
        ▼
   Vector Database
        │
        │
        ├──────────────────────────┐
        │                          │
        │                   Student Question
        │                          │
        │                          ▼
        │                    Query Embedding
        │                          │
        └──────────────► Vector Similarity Search
                                   │
                                   ▼
                           Relevant Documents
                                   │
                                   ▼
                           LLM + Retrieved Context
                                   │
                                   ▼
                           Answer + Sources
```

When a user asks a question:

1. FastAPI looks up explicit EECS course codes directly. For other questions, it embeds the question and searches Vectorize for matching catalog records.
2. Groq uses the question and the retrieved text to write an answer.
3. The frontend displays the answer and the original catalog links.

## Tech Stack

### Frontend

- React 19
- Vite 8
- Oxlint for linting
- Tailwind CSS (planned - not installed yet)

### Backend

- Python
- FastAPI

### RAG / AI

- Cloudflare Workers AI with `@cf/baai/bge-small-en-v1.5` for embeddings
- Groq with `openai/gpt-oss-20b` as the default answer model

### Database

- Cloudflare Vectorize for storing and searching catalog embeddings

### Data Collection

- UToledo catalog CSV and Excel workbooks
- Python with pandas and openpyxl for ingestion and JSONL export

### Planned Deployment

- Cloudflare - frontend
- Render - FastAPI backend

## Data Sources

The current index covers 55 selected EECS courses, CSE degree requirements, and the CSE sample plan from the 2026–2027 UToledo catalog.

Planned data sources include:

- UToledo Undergraduate Course Catalog
- Course descriptions and prerequisites
- Degree and program requirements
- College of Engineering information
- Academic policies
- Co-op information
- Student services and resources
- Financial aid information
- Parking and transportation information
- University webpages and publicly available documents

Each stored document chunk contains metadata identifying its original source so that generated answers can provide citations.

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
|       ├──assets
        │  └── toledo.png
│       ├── main.jsx
│       ├── App.jsx
│       └── index.css
│
├── backend/
│   ├── main.py
│   ├── api/
│   └── rag/
│
├── ingestion/
│
├── evaluation/
│
└── README.md
```

The project structure may change as development progresses.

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

Documents are divided into smaller chunks before being converted into vector embeddings.

Each chunk contains both the text and associated metadata.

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

Vector search uses cosine similarity to find relevant catalog records.

The [retrieval evaluation](evaluation/README.md#retrieval-comparison) compares dense vector search, BM25 keyword search, and hybrid retrieval. Future experiments may compare:

- Cross-encoder reranking
- Different chunk sizes
- Different Top-K retrieval values

## Evaluation

RocketBot will be evaluated using a collection of UToledo-specific questions with known relevant sources.

The retrieval evaluation reports:

- Recall@K
- Precision@K
- Mean Reciprocal Rank (MRR)

Generated responses may also be evaluated for:

- Answer correctness
- Faithfulness to retrieved context
- Citation correctness
- Relevance

This allows different RAG configurations to be compared quantitatively instead of evaluating the system only through example conversations.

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
