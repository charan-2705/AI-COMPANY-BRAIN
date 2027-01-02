# AI-COMPANY-BRAIN
# CortexAI – Enterprise Knowledge Assistant

## Overview

CortexAI is an AI-powered Enterprise Knowledge Assistant that enables employees to interact with organizational documents through natural language. It uses Retrieval-Augmented Generation (RAG) to retrieve relevant information from uploaded documents and generate accurate responses using Large Language Models (LLMs).

The system minimizes manual document searching by providing instant, context-aware answers while maintaining an intuitive user interface.

---

## Features

- Secure User Authentication
  - Email & Password Login
  - Google OAuth Login

- Document Management
  - Upload PDF, DOCX, and TXT files
  - Automatic document processing
  - Text extraction and preprocessing

- AI-Powered Question Answering
  - Natural language querying
  - Context-aware responses
  - Semantic document search

- Retrieval-Augmented Generation (RAG)
  - Text Chunking
  - Embedding Generation
  - FAISS semantic search and BM25 keyword search with Reciprocal Rank Fusion
  - LLM-based Answer Generation

- Enterprise Dashboard
  - Document statistics
  - User-friendly interface
  - Activity overview

---

## System Architecture

```
                User
                  │
                  ▼
          React Frontend
                  │
                  ▼
          FastAPI Backend
                  │
      ┌───────────┴───────────┐
      │                       │
      ▼                       ▼
Authentication          Document Upload
      │                       │
      ▼                       ▼
 Google OAuth         Text Extraction
                              │
                              ▼
                       Text Splitter
                              │
                              ▼
                        Embeddings
                              │
                              ▼
                       FAISS and BM25
                              │
                              ▼
                     Reciprocal Rank Fusion
                              │
                              ▼
                          LLM Response
                              │
                              ▼
                           User Answer
```

---

## Technologies Used

### Frontend

- React
- Material UI
- React Router
- Axios
- Google OAuth

### Backend

- FastAPI
- SQLAlchemy
- SQLite
- JWT Authentication
- Google OAuth Authentication

### AI & NLP

- Sentence Transformers
- FAISS
- Retrieval-Augmented Generation (RAG)
- Large Language Model (LLM)

---

## Project Structure

```
AI-COMPANY-BRAIN/

│
├── frontend/
│   ├── src/
│   ├── pages/
│   ├── components/
│   └── services/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── core/
│   │   └── main.py
│
└── README.md
```

---

## Workflow

1. User logs into the application.
2. Documents are uploaded.
3. Text is extracted from documents.
4. Documents are split into smaller chunks.
5. Embeddings are generated for every chunk.
6. Embeddings are stored inside FAISS.
7. User submits a question.
8. The question is converted into an embedding.
9. FAISS and BM25 each retrieve up to ten candidates. Reciprocal Rank Fusion sums `1 / (60 + rank)` across their one-based rankings. A lightweight reranker adds a bounded IDF-weighted token coverage and exact normalized phrase bonus before sending the best three distinct chunks to the model. Without keyword hits the FAISS order is unchanged.
10. Retrieved context is sent to the LLM.
11. The LLM generates the final response.

---

## Recorded RAG benchmark

The [saved run](backend/rag_results.json) used all-MiniLM-L6-v2 and local
Qwen3 4B with 16 synthetic, single-chunk policies. Each method received
12 answerable questions and four unsupported questions.

| Method | Recall@1 | Recall@3 | MRR@3 | Answer accuracy | Citation accuracy | Median retrieval | Median total |
|---|---:|---:|---:|---:|---:|---:|---:|
| FAISS | 12/12 | 12/12 | 1.000 | 15/16 | 12/12 | 12.231 ms | 1,857 ms |
| BM25 | 7/12 | 11/12 | 0.750 | 14/16 | 11/12 | 0.033 ms | 1,820 ms |
| Hybrid RRF | 10/12 | 11/12 | 0.875 | 14/16 | 11/12 | 12.404 ms | 1,856 ms |
| Hybrid with reranking | 10/12 | 11/12 | 0.875 | 14/16 | 11/12 | 11.457 ms | 1,801 ms |

All four methods abstained on all four unsupported questions after grounding.
This small sample cannot establish a general hallucination rate. Retrieval
and citations are scored only on answerable questions. Answer accuracy
includes abstentions and requires the quantity and unit. Each method lost
one point for answering “23” without “days” despite a correct citation.
FAISS alone retrieved the rail policy for the train fare question. Reranking
did not improve aggregate accuracy here.

These are single-run measurements on short English facts. They exclude
startup, indexing and application routing. They do not measure multi-turn
quality, long documents or concurrent load. Small latency differences
may reflect caching or hardware. From `backend/`, run
`python evaluate_rag.py --verify` to check saved scores without inference.
See [methodology and limitations](backend/RAG_EVALUATION.md) for full details.

## Installation

### Local Docker deployment

Use Docker Engine with Compose v2 and Linux x86-64 containers. Run these
commands from the repository root. The first build needs internet access
for images and locked packages. Ollama and MiniLM run locally on CPU.
The stack starts with a separate SQLite database and upload directory.
It leaves existing host databases, model caches and uploads untouched.

Create a private `.env.docker` once. This command requires Python 3 and
refuses to overwrite an existing key. Keep the file private and untracked.

```sh
python -c "import secrets; open('.env.docker','x').write('DOCKER_SECRET_KEY='+secrets.token_urlsafe(48)+'\n')"
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker up -d --build --wait
docker compose --env-file .env.docker ps
```

Open [CortexAI](http://127.0.0.1:8080) and check
[service health](http://127.0.0.1:8080/health). Only the local web port is
published. Nginx proxies the API. Ollama shares the API network namespace
and binds to loopback. Health checks cover the web page, API, database
readability and Ollama process. Model availability is checked separately.

For first-time AI setup, check the container model list. Pull Qwen only
if absent. The embedding command caches MiniLM ahead of the first upload.
These initial model downloads need internet access and several GB of disk.

```sh
docker compose --env-file .env.docker exec ollama ollama list
docker compose --env-file .env.docker exec ollama ollama pull qwen3:4b
docker compose --env-file .env.docker exec api python -c "from app.services.embedding_service import create_embeddings; create_embeddings([dict(text='ready')])"
```

Register locally and verify the first operator's identity. Replace the
example email before granting admin access.

```sh
docker compose --env-file .env.docker exec api python -m app.manage_access person@example.com admin
```

Sign in, upload a small test TXT document and ask for a cited answer.
For Google sign-in the web origin must be authorized in the OAuth client.
If startup fails, inspect `docker compose --env-file .env.docker logs --tail 50`
locally. Check port 8080, available memory, the secret file and model list.
Use `docker compose --env-file .env.docker down` to stop and remove containers.
Keep the named volumes. The workspace volume holds SQLite, its index and
uploads together. Back it up while stopped. The embeddings and generation
volumes cache the models. Removing volumes deletes their contents.

### Prerequisites

Use 64-bit Windows (AMD64) or Linux (x86-64), Git, Python 3.12, [Node.js 24 LTS](https://nodejs.org/en/download) and npm 11. The tested versions are Python 3.12.10, Node 24.24.0 (see `.node-version`), npm 11.20.0 and uv 0.12.5. The project uses CPU PyTorch and FAISS. A GPU is optional. Allow several GB for the environment and package caches.

```sh
git clone https://github.com/charan-2705/AI-COMPANY-BRAIN.git
cd AI-COMPANY-BRAIN
python --version
node --version
npm --version
python -m pip install uv==0.12.5
uv --version
```

On Windows substitute `py -3.12` for `python` if needed. On Linux use `python3.12` and install uv in a separate tools virtual environment if the system Python is externally managed. With a Node version manager, select the version in `.node-version`. To match CI, use `npm install -g npm@11.20.0` in that Node installation.

### Install and verify

For an existing checkout, first stop the backend and back up `backend/companybrain.db`, `backend/uploads/` and private environment files together outside the repository. The first startup gives existing accounts without a role employee access. Review access before sharing the service.

Run these commands from the repository root.

```sh
python scripts/setup.py --init-env
python scripts/verify.py
python scripts/verify.py --audit
```

- Setup syncs the dedicated `backend/.venv` from `backend/uv.lock` and runs `npm ci` in `frontend/`. It replaces generated dependencies in those directories. Keep personal packages elsewhere. The root npm manifest and legacy `ai/` scripts are separate from the app.
- `--init-env` creates a missing root `.env` with a random signing key. It leaves every existing file untouched, including an empty one. Without the flag, setup skips configuration entirely.
- Verification runs the full backend suite, frontend lint and production build. The optional audit flag repeats those checks and queries npm and OSV for dependency advisories. No running servers, external credentials, paid API, Ollama or model weights are needed for these checks.
- Standard Ubuntu GitHub Actions runs the setup and checks on public-repository pushes to main and pull requests targeting main. The workflow uses read-only repository access, no deployment secrets and no self-hosted runner. Fork runs may require maintainer approval.

### Configure the application

The root `.env.example` documents backend settings. If an existing `.env` is empty or incomplete, set a unique random `SECRET_KEY` in a private file or process environment before startup. For a PowerShell session you can run `$env:SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep the same secret across workers. Changing it invalidates signed sessions. Never commit the key.

| Setting | Use |
| --- | --- |
| `DATABASE_URL` | Defaults to SQLite in the backend working directory. |
| `ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` | HS256 only, 60 minutes by default. |
| `OLLAMA_HOST`, `OLLAMA_MODEL` | Local HTTP address with a port and installed model tag. Defaults to `http://127.0.0.1:11434` and `qwen3:4b`. |
| `OLLAMA_TIMEOUT_SECONDS` | Timeout per Ollama operation, 1–600 seconds. Defaults to 120 with at most 5 seconds to connect. |
| `VITE_API_BASE_URL` | Optional browser API origin in `frontend/.env.local`. See `frontend/.env.example`. Vite exposes this value publicly. |

### Local Qwen3 4B

Start [Ollama](https://ollama.com/) locally and run `ollama list`. If you have an existing root `.env`, check for an older `OLLAMA_MODEL` override. Update the model settings there or use these PowerShell session variables before starting the backend.

```powershell
$env:OLLAMA_MODEL = "qwen3:4b"
$env:OLLAMA_HOST = "http://127.0.0.1:11434"
$env:OLLAMA_TIMEOUT_SECONDS = "120"
```

Setup does not pull models. Choose an installed local model that supports structured responses. The first encoding request loads `sentence-transformers/all-MiniLM-L6-v2` and may fetch it if uncached. Set `HF_HUB_OFFLINE=1` to use only an existing local cache. Google sign-in is optional and requires a client authorized for the browser origin.

For each document question the backend checks the local model with `/api/show` before sending excerpts to `/api/chat`. It disables thinking and requests a concise answer with supporting quotes. Only loopback hosts are accepted. Remote model aliases, redirects and environment proxies are excluded.

Chat responses include a `citations` list with document ID, filename, one-based document chunk number, PDF page number and supporting excerpt. TXT and DOCX have no reliable page numbers. The legacy `source` field retains the first filename. The new page-aware format rebuilds older search caches once. PDF chunks never cross page boundaries.

The server checks quotes against retrieved text after normalizing whitespace. Missing evidence, unverified quotes, unsupported numbers or low word overlap trigger an unavailable-information response without citations. These checks can reject valid paraphrases and cannot prove that a quote supports every claim.

To run the optional live smoke check from `backend/`, use `uv run --no-sync python check_local_rag.py`. This targets Qwen3 4B on port 11434 with cached embeddings and synthetic data in a temporary directory. It checks two document answers and an unsupported question. The regular test suite does not call Ollama.

### Start two terminals

Start both terminals at the repository root. Keep the backend working directory consistent so the same local database and uploads are used.

```sh
# Terminal 1
cd backend
uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```sh
# Terminal 2
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [the frontend](http://127.0.0.1:5173), [API docs](http://127.0.0.1:8000/docs) or [health endpoint](http://127.0.0.1:8000/health). Register a user, approve the account locally as described below, sign in and upload a small TXT file as an admin. Check that chat can cite it and that deleting it removes it from subsequent searches.

### Dependency maintenance

Edit backend direct requirements in `backend/pyproject.toml`. In `backend/`, run `uv lock` after edits or `uv lock --upgrade-package PACKAGE` for a targeted refresh. Regenerate both hashed pip compatibility files using the commands in their headers. The standard install uses uv's explicit CPU index only for torch. In `frontend/`, use npm to update the manifest and lockfile together. Review the diff and rerun setup and verification with audits before committing. Never hand-edit the lockfiles.

### Troubleshooting

| Symptom | What to check |
| --- | --- |
| Wrong Python or Node, or missing uv | Recheck the version commands in the same shell. Ensure the Python Scripts directory is on PATH. |
| Dependency or lock mismatch | Stop running dev processes and rerun setup from the root. Restore matching manifests and lockfiles from the same commit. |
| Slow first install or network errors | Allow PyPI, the official CPU PyTorch wheel host and npm registry. Retry setup to reuse cached packages. Keep TLS verification enabled. |
| Missing signing key or startup failure | Check the root environment file, especially after an upgrade. Existing blank files are preserved. Check the MiniLM cache if offline. |
| Login denied or expired | Approve the account, then sign in again. Password signup uses 8 or more characters with at most 72 UTF-8 bytes. |
| Empty document list or access changes missing | Use the same backend directory, database URL and signing key for the CLI and server. Check the active role. |
| Browser request fails | Verify port 8000 and the frontend origin on port 5173. Restart Vite after changing its environment. |
| Model unavailable | Check the Ollama service and exact installed tag. Restart the backend after changing settings. |
| Chat returns 502, 503 or 504 | 502 indicates a failed or incomplete generation. Try a shorter question. For 503 check the local host, port and installed model. For 504 allow a longer timeout for cold starts and retry. |
| Advisory check fails | Distinguish an unavailable registry from listed advisories. Retry network failures and review affected dependencies before upgrading. |

## Authentication

- Email & Password Authentication
- JWT Token Authentication
- Google OAuth Sign-In

Send the access token as an Authorization bearer token. Employees can list
documents and chat against the shared corpus. Admins can also upload and
delete documents. Pending accounts cannot sign in or use these endpoints.

After the first startup, a trusted operator can approve an account using
the same backend directory, Python environment and database configuration.
Verify the person's identity independently before granting access, especially
for password signups, which do not verify email ownership. Replace the example
email and choose one command.

```powershell
uv run --no-sync python -m app.manage_access person@example.com employee
uv run --no-sync python -m app.manage_access person@example.com admin
uv run --no-sync python -m app.manage_access person@example.com pending
```

Role changes apply on the next API request. Sign in again to refresh the
navigation. Google accounts require a verified email. Use the original
sign-in method for an existing password account.

Use the local command above to grant the first admin access. Admins can then
use **Dashboard → Account access** to approve employees, grant admin access
or suspend another account by selecting Pending. Verify identity independently
before approval. The dashboard prevents changes to your own role.

The dashboard shows registered documents and approved users across the
workspace. Employees see their own completed query counts and timings.
Admins see workspace totals and the five most recent timed responses without
question text or identities. Refresh to see changes. Counts include historical
saved turns. The average covers only turns timed since this update, from
chat service entry through saving the turn, excluding final commit and network
time. Failed requests are excluded.

## Document handling

Run from `backend/` with the updated requirements. Back up SQLite and
`uploads/` together before upgrading. Stop old workers before starting the
new version. All local workers must share the same database, working directory
and writable upload folder. Keep this folder private to the backend. Never
serve it as static content.

- Admins can upload PDF, DOCX or UTF-8 TXT files with extractable text.
  The limits are 10 MiB per file, 64 KiB additional multipart overhead,
  one million extracted characters, 500 PDF pages, and 1,500 entries or
  40 MiB uncompressed for DOCX. Scanned PDFs without text need OCR elsewhere.
- The server checks the name and content independently of the browser's
  MIME label. It rejects unsafe names and duplicate names ignoring case.
  Storage uses generated filenames. API responses expose the document ID,
  display name and status. Clients should use the ID for deletion.
- SQLite controls search membership. Only registered, readable documents
  are indexed. Unregistered files are preserved and ignored. Missing or
  invalid legacy documents show as Unavailable. Restore the corresponding
  file from a trusted backup or have an operator review the record.
- SQLite stores the FAISS index and chunk metadata in the `search_cache`
  table alongside document records. Startup restores a matching snapshot
  without parsing or encoding files. Each backend process loads one shared
  MiniLM model on its first encoding request. Keep database backups private
  because the cache includes document text. Only restore trusted databases.
  Changes are serialized using a local file lock. Failed writes and index
  builds roll back. A committed deletion immediately removes search access.
  If physical removal fails, the API reports pending cleanup. Startup and
  subsequent catalog operations retry it. Check filesystem permissions if
  the warning persists. Do not reuse or manually edit managed storage paths.
- Chat checks the document snapshot again after inference. An intervening
  change can return HTTP 409. Ask again against the current corpus. Previously
  displayed answers and backups are not erased by deleting a document.

This design targets local storage. It checks file metadata on reads and
encodes only new or changed files. Deletion removes matching vectors without
re-embedding survivors. A missing, incompatible or corrupt persisted cache
is rebuilt on startup. Each mutation still copies and serializes the flat
index to support atomic rollback. It relies on a trusted filesystem and
does not coordinate separate hosts. Content checks are not malware scanning
or parser isolation. TXT validation checks UTF-8 and text characteristics.
The current DOCX reader extracts paragraphs only. Tests use real FAISS,
SQLite and parsers with deterministic embeddings and a local prompt echo.

BM25 uses Unicode-normalized, case-insensitive word tokens with k1 = 1.2
and b = 0.75. Each worker builds keyword postings on the first search of a
new or restored snapshot from the same ordered chunks as FAISS. No separate
index file, model download or database migration is needed.

## Future Enhancements

- Multi-user collaboration
- Document versioning
- Multi-language document support
- Advanced analytics dashboard

---

## Applications

- Enterprise Knowledge Management
- HR Policy Assistant
- Company Documentation Search
- Employee Onboarding
- Internal Help Desk
- Technical Documentation Assistant

---

## Contributors

- Charan Tallada
- D Cheran
- Manu
- Manish Reddy

---

## License

This project is developed for educational and hackathon purposes.
