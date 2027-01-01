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
  - FAISS Vector Search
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
                      FAISS Vector Store
                              │
                              ▼
                       Similarity Search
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
9. FAISS retrieves the most relevant document chunks.
10. Retrieved context is sent to the LLM.
11. The LLM generates the final response.

---

## Installation

### Clone Repository

```bash
git clone <repository-url>
```

### Backend

Run these commands in PowerShell. Back up the SQLite database and uploads
before the first upgrade. On startup, existing accounts without a role
become employees. New password and Google registrations start pending.

```powershell
cd backend

python -m venv venv

.\venv\Scripts\Activate.ps1

pip install -r requirements.txt

# Generate a session-only key for local development if no key is configured.
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
uvicorn app.main:app --reload
```

For a persistent setup, configure SECRET_KEY in a private environment or
ignored .env file using .env.example as a guide and skip the session-only
assignment. Keep the key private and use the same one across workers.
Changing the key invalidates sessions. The app requires HS256 and rejects
missing, short and placeholder keys. Existing sessions need a fresh login.

### Frontend

```bash
cd frontend

npm install

npm run dev
```

---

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
python -m app.manage_access person@example.com employee
python -m app.manage_access person@example.com admin
python -m app.manage_access person@example.com pending
```

Role changes apply on the next API request. Sign in again to refresh the
navigation. Google accounts require a verified email. Use the original
sign-in method for an existing password account.

Run the offline access tests from backend with the virtual environment active.

```powershell
python -m pip install -r requirements-test.txt
python -m pytest tests -q
```

---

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
- Startup creates the cleanup table and rebuilds the in-memory FAISS index.
  Changes are serialized using a local file lock. Failed writes and index
  builds roll back. A committed deletion immediately removes search access.
  If physical removal fails, the API reports pending cleanup. Startup and
  subsequent catalog operations retry it. Check filesystem permissions if
  the warning persists. Do not reuse or manually edit managed storage paths.
- Chat checks the document snapshot again after inference. An intervening
  change can return HTTP 409. Ask again against the current corpus. Previously
  displayed answers and backups are not erased by deleting a document.

This design targets local storage. It rebuilds the full index on changes
and checks file metadata on reads. It relies on a trusted filesystem and
does not coordinate separate hosts. Content checks are not malware scanning
or parser isolation. TXT validation checks UTF-8 and text characteristics.
The current DOCX reader extracts paragraphs only. Tests use real FAISS,
SQLite and parsers with deterministic embeddings and a local prompt echo.

## Future Enhancements

- Multi-user collaboration
- Document versioning
- Multi-language document support
- Hybrid Search (Keyword + Semantic Search)
- Local LLM support (Offline Deployment)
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
