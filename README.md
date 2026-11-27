# ResearchFlow AI
## RAG assistant over arXiv papers

<div align="center">
  <h3>A production research assistant over academic papers</h3>
  <p>Fetch papers, understand their content, and answer questions with retrieval-augmented generation</p>
  <p>Keyword search first, then vectors, then an agent that can refuse, rewrite, and grade what it retrieved</p>
</div>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12+-blue.svg" alt="Python Version">
  <img src="https://img.shields.io/badge/FastAPI-0.115+-green.svg" alt="FastAPI">
  <img src="https://img.shields.io/badge/OpenSearch-2.19-orange.svg" alt="OpenSearch">
  <img src="https://img.shields.io/badge/Docker-Compose-blue.svg" alt="Docker">
  <img src="https://img.shields.io/badge/Status-Production-brightgreen.svg" alt="Status">
</p>

<p align="center">
  <img src="static/rag_architecture.gif" alt="ResearchFlow AI architecture" width="700">
</p>

## 📖 About

**ResearchFlow AI** is a production-style RAG system over arXiv CS.AI papers. It does not jump straight to embeddings. It builds search the way a real product does:

1. Store full papers in PostgreSQL after parsing the PDF.
2. Index chunks in OpenSearch with BM25 so keyword queries actually work.
3. Add Jina embeddings and Reciprocal Rank Fusion so semantic and keyword hits share one ranking.
4. Answer with a local Ollama model, streaming if you want it.
5. Optionally run a LangGraph agent that checks the question, grades chunks, rewrites a bad query, and can say “this is out of scope.”

> **Why this order:** companies that ship RAG treat keyword search as the foundation and vectors as an enhancement. Skipping BM25 is how you get pretty demos that fail on titles, author names, and exact terms.

You get a FastAPI backend, a Gradio chat UI, optional Telegram, Redis caching, and Langfuse traces.

### **What is included**

- Docker infrastructure: FastAPI, PostgreSQL, OpenSearch, Ollama, Redis, optional Airflow and Langfuse
- Automated ingest: arXiv API → PDF download → Docling parse → Postgres → chunk + embed → OpenSearch
- BM25 keyword search with filters and scoring
- Section-aware chunking and hybrid search (BM25 + vectors + RRF)
- RAG answers with a local LLM, streaming, and a Gradio interface
- Redis cache and Langfuse tracing
- Agentic RAG with LangGraph and a Telegram bot

---

## 🏗️ System architecture

### Agentic RAG and Telegram

<div align="center">
  <img src="static/telegram_and_agentic_ai.png" alt="Agentic RAG and Telegram" width="800">
  <p><em>Telegram and the HTTP API share the same LangGraph agent: guardrail → retrieve → grade → rewrite → generate</em></p>
</div>

### LangGraph workflow

<div align="center">
  <img src="static/langgraph-mermaid.png" alt="LangGraph agentic RAG flow" width="800">
  <p><em>Decision nodes, document grading, query rewrite, and fallback when retrieval is weak</em></p>
</div>

**What the agent adds on top of plain RAG**

- **Guardrails** — off-topic questions are rejected instead of hallucinated
- **Document grading** — retrieved chunks are scored for relevance
- **Query rewriting** — a weak first retrieval can be retried with a better query
- **Adaptive retrieval** — more than one retrieve pass when needed
- **Transparency** — reasoning steps are returned so you can see why it answered that way
- **Mobile access** — the Telegram bot uses the same graph as `/api/v1/ask-agentic`

---

## 🚀 Quick start

### **Prerequisites**

- **Docker Desktop** with Compose (on this machine the engine lives on `E:\`)
- **Python 3.12+**
- **UV** ([install guide](https://docs.astral.sh/uv/getting-started/installation/))
- **8GB+ RAM** and **20GB+ free disk**
- A free **Jina API key** if you want hybrid search and indexing (BM25-only can run without it)

### **First-time setup (step by step)**

```bash
# 1. Copy environment defaults
cp .env.example .env
# Edit .env: set JINA_API_KEY for hybrid search.
# Langfuse keys and TELEGRAM__BOT_TOKEN are optional.

# 2. Install Python tools for tests and Gradio (optional on the host)
uv sync

# 3. Start the core stack (skip Airflow on first boot — that image is slow)
docker compose up --build -d api postgres opensearch opensearch-dashboards redis ollama

# 4. Wait until docker compose ps shows those services healthy
#    First boot can take a few minutes while OpenSearch and the API start.

# 5. Health check (use 127.0.0.1 on Windows, not localhost)
curl http://127.0.0.1:8000/api/v1/health
```

Day-to-day start/stop is documented in `how_to_run`. Do **not** pass `--build` every time; only rebuild after Dockerfile or dependency changes.

### **Pull the local LLM (once)**

```bash
docker exec rag-ollama ollama pull llama3.2:1b
```

Repeat only if you delete the `ollama_data` volume.

### **Ingest papers**

Search stays empty until documents are indexed. The one-shot path (no Airflow):

```bash
docker cp scripts/ingest_papers.py rag-api:/tmp/ingest_papers.py
docker exec rag-api python /tmp/ingest_papers.py 1
```

The script fetches from arXiv, parses with Docling, writes Postgres, then indexes chunks. It commits **per paper**, so stopping mid-batch does not throw everything away. Do not run this at the same time as the Airflow ingest DAG.

### **Open the UIs**

| Service | URL | What it is for |
|---------|-----|----------------|
| **API docs** | http://127.0.0.1:8000/docs | Try health, search, ask, agentic ask |
| **Health** | http://127.0.0.1:8000/api/v1/health | Confirms API + OpenSearch |
| **Gradio chat** | http://127.0.0.1:7861 | Question answering UI |
| **Langfuse** | http://127.0.0.1:3000 | Traces (if you started that service) |
| **Airflow** | http://127.0.0.1:8080 | Scheduled ingest (optional) |
| **OpenSearch Dashboards** | http://127.0.0.1:5601 | Inspect the index |

On Windows, prefer `127.0.0.1`. `localhost` can hit IPv6 (`::1`) and reset the connection.

Start Gradio from the host (point it at the API, or run the sidecar described in `how_to_run`):

```bash
uv run python gradio_launcher.py
```

Airflow username/password (only after that container has initialized): `airflow/simple_auth_manager_passwords.json.generated`

---

## 📚 Infrastructure

The Compose file is the whole backend: API, database, search, LLM, cache.

### **What this layer does**

- FastAPI with health checks and `/docs`
- PostgreSQL 16 for paper metadata and parsed text
- OpenSearch 2.19 plus Dashboards
- Ollama for a local model (no cloud LLM required)
- Redis for answer caching
- Optional Airflow for a daily arXiv job
- Optional Langfuse for traces

### **Architecture**

<p align="center">
  <img src="static/infra_setup.png" alt="Infrastructure setup" width="800">
</p>

**Ports**

| Component | Port | Notes |
|-----------|------|--------|
| FastAPI | 8000 | One Uvicorn worker in Compose |
| PostgreSQL | 5432 | Database name `rag_db` |
| OpenSearch | 9200 | Index `arxiv-papers-chunks` for hybrid search |
| OpenSearch Dashboards | 5601 | |
| Ollama | 11434 | |
| Redis | 6379 | |
| Airflow | 8080 | Optional |
| Gradio | 7861 | Sidecar / launcher, not in the core `up` set |
| Langfuse | 3000 | Optional |

Container names stay `rag-api`, `rag-ollama`, and so on so existing Docker volumes keep working.

---

## 📚 Data ingestion

Turn an arXiv listing into searchable chunks.

### **Pipeline (in order)**

1. **Fetch metadata** from the arXiv Atom API (`cs.AI` by default), with rate limits and retries.
2. **Download the PDF** into a cache directory so the same paper is not fetched twice.
3. **Parse** with Docling (tables on, OCR off by default, page and file-size caps). Parsing is CPU-bound; the API runs it in a thread so the event loop does not stall.
4. **Store** title, authors, abstract, and parsed body in PostgreSQL.
5. **Chunk** by section with overlap (`CHUNKING__CHUNK_SIZE`, `CHUNKING__OVERLAP_SIZE`).
6. **Embed** each chunk with Jina (needs `JINA_API_KEY`).
7. **Index** into OpenSearch so BM25 and k-NN share one document.

<p align="center">
  <img src="static/data_ingestion_flow.png" alt="Data ingestion architecture" width="800">
</p>

**Code you will touch**

- `scripts/ingest_papers.py` — one-shot ingest from the API container
- `src/services/` — arXiv client, PDF parser, metadata fetcher, indexer
- `airflow/dags/arxiv_paper_ingestion.py` — same pipeline on a schedule (optional)

**Airflow DAG steps** (if you enable it): environment check → fetch yesterday’s papers → parse PDFs → retry failures → store in Postgres → index OpenSearch → daily report. Keep Airflow **off** while `ingest_papers.py` is running.

---

## 📚 Keyword search

OpenSearch BM25 is the baseline. Hybrid search still uses this index.

### **What this layer does**

- Index mappings sized for academic text
- BM25 ranking (term frequency, inverse document frequency, field length)
- Filters and query DSL for category, date, and similar constraints
- A single search service used by keyword, vector, and hybrid modes

<p align="center">
  <img src="static/opensearch_flow.png" alt="OpenSearch flow" width="800">
</p>

**Where it lives**

- `src/services/opensearch/` — client, mappings, query building
- `src/routers/hybrid_search.py` — `POST /api/v1/hybrid-search/` (mode selects BM25, vector, or both)

If health shows `0` documents, ingest has not finished or was interrupted before the first paper committed.

---

## 📚 Chunking and hybrid search

Keyword search is precise on names and jargon. Vectors catch paraphrases. Reciprocal Rank Fusion merges both lists.

### **What this layer does**

- Section-based chunks with overlap so a heading is not split from its first paragraph
- Jina embeddings (1024-d cosine space in `.env.example`)
- RRF so neither BM25 nor k-NN fully dominates
- One HTTP endpoint, several `search_type` / hybrid flags

<p align="center">
  <img src="static/hybrid_opensearch.png" alt="Hybrid search architecture" width="800">
</p>

**Where it lives**

- `src/services/indexing/text_chunker.py`
- `src/services/embeddings/`
- `src/routers/hybrid_search.py`

Without `JINA_API_KEY`, indexing cannot write vectors; BM25-only search can still work on whatever text is in the index.

---

## 📚 RAG with a local LLM

Search returns chunks. The model writes an answer grounded in those chunks.

### **What this layer does**

- Retrieve (BM25 or hybrid) then prompt Ollama
- Short academic-paper system prompt (`src/services/ollama/prompts/rag_system.txt`)
- Standard JSON answers and SSE streaming
- Gradio UI with the same API

<p align="center">
  <img src="static/complete_rag.png" alt="Complete RAG system" width="900">
</p>

**Where it lives**

- `src/routers/ask.py` — `POST /api/v1/ask` and `POST /api/v1/stream`
- `src/services/ollama/`
- `src/gradio_app.py` and `gradio_launcher.py` (port **7861**)

**Try it**

```bash
uv run python gradio_launcher.py
# Open http://127.0.0.1:7861
```

The model must already be pulled (`llama3.2:1b` by default). First token can take a while on CPU.

---

## 📚 Monitoring and caching

Repeated questions should not hit the LLM every time. Failures should be visible.

### **What this layer does**

- Langfuse traces around retrieve → embed → generate
- Redis exact-match cache with TTL (`REDIS__TTL_HOURS`)
- Cache miss still returns a correct answer; a down Redis does not take the API with it

<p align="center">
  <img src="static/monitoring_and_caching.png" alt="Monitoring and caching" width="900">
</p>

**Where it lives**

- `src/services/langfuse/`
- `src/services/cache/`
- `src/routers/ask.py` (tracing + cache on the ask path)
- `compose.yml` (Redis; Langfuse is extra Compose services)

Langfuse keys in `.env` are optional. Leave them unset if you are not running that stack.

---

## 📚 Agentic RAG and Telegram

Plain RAG always retrieves then generates. The agent can stop, retry, or rewrite.

### **What this layer does**

- LangGraph state machine: guardrail, retrieve, grade, rewrite, generate
- Domain check so random chat does not get a fake paper citation
- Semantic grading of chunks before they enter the prompt
- Query rewrite when grades are poor
- Telegram commands and chat on the same graph

<p align="center">
  <img src="static/telegram_and_agentic_ai.png" alt="Agentic RAG and Telegram" width="900">
</p>

**Where it lives**

- `src/services/agents/nodes/` — guardrail, retrieve, grade, rewrite, generate
- `src/services/agents/agentic_rag.py` — graph wiring
- `src/routers/agentic_ask.py` — `POST /api/v1/ask-agentic`, `POST /api/v1/feedback`
- `src/services/telegram/` — bot (needs `TELEGRAM__BOT_TOKEN` and `TELEGRAM__ENABLED=true`)

If the token is missing, the API still starts; the bot is skipped.

---

## ⚙️ Configuration

```bash
cp .env.example .env
```

**You usually need to set**

| Variable | Required? | Why |
|----------|-----------|-----|
| `JINA_API_KEY` | For hybrid index + hybrid retrieve | Embeddings |
| `TELEGRAM__BOT_TOKEN` | Only if you want the bot | Telegram |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` | No | Tracing UI |
| `OLLAMA_MODEL` | Has a default | `llama3.2:1b` |

Everything else (Postgres URL, OpenSearch host, chunk sizes, arXiv rate limits) has working defaults for Compose. Full list: `.env.example`.

**Names that are intentionally not renamed** (so old volumes still attach): Docker services `rag-*`, Postgres `rag_db`, OpenSearch `arxiv-papers` / `arxiv-papers-chunks`.

---

## 🔧 Reference

### **Technology stack**

| Service | Purpose |
|---------|---------|
| **FastAPI** | REST API and OpenAPI docs |
| **PostgreSQL 16** | Paper metadata and parsed content |
| **OpenSearch 2.19** | BM25 + vector index |
| **Apache Airflow** | Optional scheduled ingest |
| **Jina AI** | Embeddings |
| **Ollama** | Local LLM |
| **Redis** | Answer cache |
| **Langfuse** | Optional traces |
| **Gradio** | Chat UI |
| **Telegram** | Optional mobile UI |

Host tools: UV, Ruff, MyPy, Pytest, Docker Compose.

### **Project structure**

```
researchflow-ai/
├── src/                      # Application
│   ├── routers/              # health, hybrid-search, ask, stream, agentic
│   ├── services/             # opensearch, ollama, embeddings, agents, cache, telegram
│   ├── models/               # SQLAlchemy
│   ├── schemas/              # Pydantic
│   └── config.py
├── scripts/                  # ingest_papers.py
├── airflow/                  # optional DAG
├── tests/
├── static/                   # architecture diagrams
├── compose.yml
├── how_to_run                # daily start/stop
└── .env.example
```

### **API**

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/health` | GET | Service + index health |
| `/api/v1/hybrid-search/` | POST | BM25, vector, or hybrid (RRF) |
| `/api/v1/ask` | POST | RAG answer |
| `/api/v1/stream` | POST | Streaming RAG |
| `/api/v1/ask-agentic` | POST | Agentic RAG |
| `/api/v1/feedback` | POST | Agentic feedback |

Interactive explorer: http://127.0.0.1:8000/docs

### **Makefile**

```bash
make help
make start          # docker compose up --build -d
make health
make test
make stop
```

| Command | Description |
|---------|-------------|
| `make start` | Start all Compose services (includes a rebuild) |
| `make stop` | Stop containers, keep volumes |
| `make restart` | Restart |
| `make status` | `docker compose ps` |
| `make logs` | Follow logs |
| `make health` | Curl API / OpenSearch / Airflow / Ollama |
| `make setup` | `uv sync` |
| `make format` / `make lint` | Ruff / MyPy |
| `make test` / `make test-cov` | Pytest |
| `make clean` | `docker compose down -v` **and** prune — wipes data |

For everyday use prefer the commands in `how_to_run` (no `--build`, no Airflow).

```bash
docker compose up -d api postgres opensearch opensearch-dashboards redis ollama
docker compose ps
docker compose logs -f
docker compose down
uv run pytest
```

---

## 🛠️ Troubleshooting

**Services not healthy?** Wait 2–3 minutes. Check `docker compose logs api` and `docker compose logs opensearch`. OpenSearch needs enough heap; Compose already raises it above the default 512MB.

**`ERR_CONNECTION_RESET` on Windows?** Use `http://127.0.0.1:8000` (and `:7861`). `localhost` can resolve to IPv6.

**Port already allocated?** Stop whatever is bound to 8000, 8080, 5432, 9200, 5601, 7861, 3000, 11434.

**Health shows 0 documents?** Ingest has not completed a paper yet. Watch the ingest log; Docling on a long PDF can take several minutes. Confirm `JINA_API_KEY` if you expect hybrid fields.

**`No module named 'src'` when running ingest?** The script must run with `/app` on `PYTHONPATH` (the API image already has that). Copy the script into the container; do not expect a host path to be mounted unless Compose says so.

**API workers dying / OOM?** Compose runs the API with **one** Uvicorn worker. Do not raise that on a laptop.

**Airflow image taking forever?** Skip it. Use `scripts/ingest_papers.py`. Never run both at once.

**Full reset** (deletes papers and the index):

```bash
docker compose down --volumes
docker compose up --build -d api postgres opensearch opensearch-dashboards redis ollama
```

---

## 💰 What it costs to run locally

- **Core path:** $0 — Docker, Ollama, OpenSearch, Postgres, Redis on your machine
- **Jina embeddings:** free-tier key is enough to start
- **Langfuse / Telegram:** optional; local Langfuse if you start those containers

---

## 📄 License

MIT. See [LICENSE](LICENSE).
