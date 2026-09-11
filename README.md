# Website AI Chatbot

A full-stack RAG application that crawls a public website, stores its content in Supabase, and answers questions using evidence from that website.

## What it does

- Crawls permitted same-domain pages, following robots.txt and sitemap guidance.
- Extracts, cleans, chunks, and embeds page content.
- Stores websites, pages, chunks, and chat history in Supabase with pgvector and full-text search.
- Uses hybrid retrieval: semantic vector search plus keyword search, merged with Reciprocal Rank Fusion.
- Generates grounded answers with source links. If the indexed website has no relevant evidence, it clearly labels the response as general AI guidance.
- Keeps chat history per website. Deleting a website also deletes its pages, chunks, and messages through database cascades.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | FastAPI, Python, Sentence Transformers, BeautifulSoup, Playwright |
| Database | Supabase Postgres, pgvector, PostgreSQL full-text search |
| AI providers | OpenAI-compatible APIs or Gemini |

## Architecture

```text
Website URL → crawler → cleaner/chunker → embeddings → Supabase

Question → vector search + keyword search → reciprocal-rank fusion
         → bounded website context → LLM → answer, sources, chat history
```

## Prerequisites

- Python 3.12 or newer
- Node.js 20 or newer
- A Supabase project
- An API key for an OpenAI-compatible provider or Gemini

## 1. Set up Supabase

Create a Supabase project, open its SQL Editor, and run these migration files in order:

1. [`202609100001_website_ai_chatbot.sql`](./supabase/migrations/202609100001_website_ai_chatbot.sql)
2. [`20260911100548_website_chat_history.sql`](./supabase/migrations/20260911100548_website_chat_history.sql)

The backend requires the project URL and a **server-only service-role key**. Never put this key in the frontend or commit it to Git.

## 2. Configure the backend

In PowerShell:

```powershell
cd backend
Copy-Item .env.example .env
```

Edit `backend/.env` and add your credentials:

```env
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_KEY=YOUR_SERVER_ONLY_SERVICE_ROLE_KEY

# OpenAI-compatible provider example
LLM_PROVIDER=openai
OPENAI_API_KEY=YOUR_PROVIDER_API_KEY
OPENAI_BASE_URL=https://openrouter.ai/api/v1
OPENAI_MODEL=openai/gpt-4o-mini
```

For Gemini instead, set `LLM_PROVIDER=gemini` and configure `GEMINI_API_KEY` and `GEMINI_MODEL`. Do not configure a provider key in browser-side variables.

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

The API starts at `http://127.0.0.1:8000`. Confirm it is running:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

### Frontend

Open a second PowerShell terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`.

## How to use it

1. Enter a public website URL and select **Submit**.
2. Wait until its status is **Completed**.
3. Select the website from **History**.
4. Ask a question. The answer includes the website sources used.
5. Use **Delete website** to permanently remove that website, its crawled pages, chunks, and chat history.

## API endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `POST` | `/api/websites/ingest` | Queue a website for ingestion |
| `GET` | `/api/websites` | List processed websites |
| `GET` | `/api/websites/{id}` | Get a website status |
| `GET` | `/api/websites/{id}/messages` | Get its chat history |
| `DELETE` | `/api/websites/{id}` | Delete the website and related data |
| `POST` | `/api/chat` | Ask a question about a selected website |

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

# Frontend production build
cd ..\frontend
npm run build
```

## Project structure

```text
backend/                 FastAPI application, crawler, retrieval, and AI integration
frontend/                React user interface
supabase/migrations/     Database schema and chat-history migrations
```

## Deployment notes

- Set `CORS_ORIGINS` to the production frontend URL and `ALLOWED_HOSTS` to the API hostname.
- Build the frontend with `VITE_API_BASE_URL` pointing to the deployed API URL.
- Run Uvicorn without `--reload` in production behind HTTPS.
- The included background task model is suitable for one backend instance. Use a durable queue before horizontally scaling ingestion.
- Add authentication, rate limiting, and egress controls before making public crawling or AI generation available.

## Security

- Keep `.env` files out of Git. The repository includes only safe `.env.example` templates.
- Use the Supabase service-role key only on the backend.
- Rotate any API key that was shared in chat, logs, screenshots, or a commit history.
- Respect each target website's terms of use and robots policy.
