# Website AI Chatbot

A full-stack RAG (Retrieval-Augmented Generation) application. Give it a public website URL: it crawls the site, indexes the content in Supabase, and then answers questions using only evidence from that website, with links to the source pages.

- **Detailed guide:** [docs/PROJECT_DETAILS.md](./docs/PROJECT_DETAILS.md) — every important module, where it lives, how it works, design decisions, and interview questions.
- **Architecture diagram:** [docs/architecture.pdf](./docs/architecture.pdf)

## What it does

- Crawls permitted same-domain pages, following `robots.txt` and `sitemap.xml`, and refuses private or internal network addresses.
- Falls back to a headless Chromium (Playwright) render for JavaScript-only pages.
- Extracts, cleans, chunks, and embeds page content locally with Sentence Transformers (no embedding API cost).
- Stores websites, pages, chunks, and chat history in Supabase Postgres with `pgvector` and full-text search.
- Uses hybrid retrieval: semantic vector search plus keyword search, merged with Reciprocal Rank Fusion (RRF).
- Generates grounded answers with numbered source links. If the website has no relevant evidence, the answer is clearly labelled as general AI guidance.
- Re-crawling skips unchanged pages (content hash) and removes pages that disappeared from the site.
- Keeps chat history per website. Deleting a website deletes its pages, chunks, and messages through database cascades.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, Axios |
| Backend | FastAPI, Python, Pydantic, Requests, BeautifulSoup + lxml, Playwright |
| Embeddings | Sentence Transformers `multi-qa-MiniLM-L6-dot-v1` (384 dimensions, runs on CPU) |
| Database | Supabase Postgres, `pgvector` (HNSW index), PostgreSQL full-text search (GIN index) |
| LLM | Any OpenAI-compatible API (OpenAI, OpenRouter, …) or Google Gemini |
| Tests | pytest |

## Architecture

```text
INGESTION (background task)
URL → robots.txt + sitemap → BFS crawler → extract (BeautifulSoup / Playwright fallback)
    → clean & de-duplicate → chunk (~800 words, 100 overlap) → embed (384-d) → Supabase

QUESTION ANSWERING (POST /api/chat)
Question → embed ─┬─ vector search  (pgvector cosine)  ─┐
                  └─ keyword search (Postgres FTS)     ─┴→ RRF merge → top 10
       → relevant?  yes → build context (≤ 8,000 chars) → LLM (grounded prompt) → answer + sources
                    no  → LLM (general prompt, labelled "not verified")
       → save to chat history
```

See [docs/architecture.pdf](./docs/architecture.pdf) for the full diagram.

## Prerequisites

- Python 3.12 or newer
- Node.js 20 or newer
- A Supabase project
- An API key for an OpenAI-compatible provider or Gemini

## 1. Set up Supabase

Create a Supabase project, open its SQL Editor, and run these migration files in order:

1. [`202609100001_website_ai_chatbot.sql`](./supabase/migrations/202609100001_website_ai_chatbot.sql) — tables, indexes, search functions
2. [`20260911100548_website_chat_history.sql`](./supabase/migrations/20260911100548_website_chat_history.sql) — chat history

The backend requires the project URL and a **server-only service-role key**. Never put this key in the frontend or commit it to Git.

## 2. Configure the backend

```powershell
cd backend
Copy-Item .env.example .env
```

Edit `backend/.env`:

```env
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_KEY=YOUR_SERVER_ONLY_SERVICE_ROLE_KEY

# OpenAI-compatible provider example
LLM_PROVIDER=openai
OPENAI_API_KEY=YOUR_PROVIDER_API_KEY
OPENAI_BASE_URL=https://openrouter.ai/api/v1
OPENAI_MODEL=openai/gpt-4o-mini
```

For Gemini instead, set `LLM_PROVIDER=gemini` and configure `GEMINI_API_KEY` and `GEMINI_MODEL`.

### Main settings

| Variable | Default | Meaning |
| --- | --- | --- |
| `MAX_PAGES` | 500 | Maximum pages crawled per website |
| `MAX_DEPTH` | 3 | Maximum link depth from the start URL |
| `CRAWL_DELAY_SECONDS` | 0.3 | Politeness delay between requests |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | 800 / 100 | Chunk length and overlap, in words |
| `VECTOR_TOP_K` / `KEYWORD_TOP_K` | 20 / 20 | Candidates from each search |
| `RERANK_TOP_K` | 10 | Candidates kept for the answer context |
| `RRF_K` | 60 | Reciprocal Rank Fusion constant |
| `RELEVANCE_THRESHOLD` | 0.0 | Minimum top score before using website evidence |
| `LLM_TIMEOUT_SECONDS` | 45 | Timeout for the AI provider |
| `CORS_ORIGINS` / `ALLOWED_HOSTS` | localhost | Frontend origins and API host names allowed |

## 3. Run locally

### Backend

```powershell
cd backend
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m uvicorn app.main:app --reload
```

The API starts at `http://127.0.0.1:8000`. Check it:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

If PowerShell blocks `Activate.ps1`, run the venv's Python directly: `.\venv\Scripts\python.exe -m uvicorn app.main:app --reload`.

### Frontend

In a second terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`.

## How to use it

1. Enter a public website URL and select **Add website**.
2. Watch the status in the **Websites** list: Queued → Crawling → Indexing → Ready.
3. Select the website.
4. Ask a question. The answer lists the website pages it used as numbered sources.
5. Use **Delete website** to permanently remove the website, its pages, chunks, and chat history.

## API endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `POST` | `/api/websites/ingest` | Queue a website for ingestion (returns `202`) |
| `GET` | `/api/websites` | List websites |
| `GET` | `/api/websites/{id}` | Get a website and its indexing status |
| `GET` | `/api/websites/{id}/messages` | Get its chat history |
| `DELETE` | `/api/websites/{id}` | Delete the website and related data |
| `POST` | `/api/chat` | Ask a question about a website |

Interactive API docs are available at `http://127.0.0.1:8000/docs` while the backend runs.

Example chat request:

```json
{
  "website_id": "YOUR_WEBSITE_UUID",
  "question": "What services does this company offer?"
}
```

## Testing and build

```powershell
# Backend tests
cd backend
.\venv\Scripts\python -m pytest -q

# Frontend type-check and production build
cd ..\frontend
npm run build
```

## Project structure

```text
backend/
  app/main.py            FastAPI app, CORS and trusted-host middleware, routers
  app/api/routes/        HTTP endpoints: ingest, websites, chat, health
  app/services/          Crawler, extraction, cleaning, chunking, embeddings, search, LLM
  app/repositories/      Supabase data access (websites, pages, chunks, chat messages)
  app/schemas/           Pydantic request and response models
  app/core/              Settings (.env) and logging
  app/utils/             URL normalisation, hashing, text helpers
  tests/                 pytest suite
frontend/
  src/pages/HomePage.tsx State, polling, and API calls
  src/components/        WebsitePanel (sidebar) and ChatWindow (chat)
  src/api/               Axios API client
supabase/migrations/     Database schema, search functions, chat history
docs/                    Detailed guide and architecture diagram
```

## Deployment notes

- Set `CORS_ORIGINS` to the production frontend URL and `ALLOWED_HOSTS` to the API hostname.
- Build the frontend with `VITE_API_BASE_URL` pointing to the deployed API URL.
- Run Uvicorn without `--reload` in production, behind HTTPS.
- Ingestion uses FastAPI background tasks, which suits one backend instance. Use a durable queue (Celery, RQ, or a Postgres job table) before scaling out.
- Add authentication, rate limiting, and egress controls before exposing public crawling or AI generation.

## Security

- Keep `.env` files out of Git. The repository includes only `.env.example` templates.
- Use the Supabase service-role key only on the backend. Row Level Security is enabled and the search functions are executable only by `service_role`.
- The crawler resolves every host and refuses private, loopback, and reserved IP addresses (SSRF protection), and caps page size.
- Rotate any API key that was shared in chat, logs, screenshots, or commit history.
- Respect each target website's terms of use and robots policy.
