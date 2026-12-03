# Website AI Chatbot — Detailed Project Guide

This document explains how the project works from end to end: every important module, where it is located, what it does, and why it was built that way. The last sections are an interview preparation kit.

Architecture diagram: [architecture.pdf](./architecture.pdf)

---

## Contents

1. [The project in one minute](#1-the-project-in-one-minute)
2. [Key concepts](#2-key-concepts)
3. [High-level architecture](#3-high-level-architecture)
4. [Flow 1 — Ingesting a website](#4-flow-1--ingesting-a-website)
5. [Flow 2 — Answering a question](#5-flow-2--answering-a-question)
6. [Backend modules in detail](#6-backend-modules-in-detail)
7. [Database design](#7-database-design)
8. [Frontend modules in detail](#8-frontend-modules-in-detail)
9. [Configuration](#9-configuration)
10. [Error handling](#10-error-handling)
11. [Security](#11-security)
12. [Testing](#12-testing)
13. [Design decisions and trade-offs](#13-design-decisions-and-trade-offs)
14. [Known limitations and next improvements](#14-known-limitations-and-next-improvements)
15. [Interview preparation](#15-interview-preparation)

---

## 1. The project in one minute

**Problem:** General chatbots don't know what is on a specific company's website, and when asked they often invent answers.

**Solution:** A chatbot that first *reads* a website and then answers questions **only from that website's content**, showing the exact pages it used. If the website has nothing relevant, it says so and labels the reply as general guidance instead of pretending.

**How, in one sentence:** It crawls the site, splits the text into chunks, turns each chunk into a vector (embedding), stores everything in Postgres, and at question time finds the most relevant chunks with hybrid search (vector + keyword) and gives only those chunks to an LLM to write the answer. This pattern is called **RAG — Retrieval-Augmented Generation**.

**Elevator pitch for an interview:**

> "I built a full-stack RAG application. A user enters any public website URL; a FastAPI backend crawls it politely — respecting robots.txt, using the sitemap, blocking private IPs — extracts and cleans the content, chunks it, embeds it locally with Sentence Transformers, and stores it in Supabase with pgvector. When a user asks a question, I run vector search and Postgres full-text search in parallel and merge them with Reciprocal Rank Fusion, build a bounded context, and ask the LLM to answer only from that context with source links. If there's no evidence, the answer is clearly marked as unverified general guidance. The frontend is React + TypeScript with live indexing status and per-website chat history."

---

## 2. Key concepts

| Term | Meaning in this project |
| --- | --- |
| **RAG** | Retrieval-Augmented Generation. Retrieve relevant text first, then let the LLM generate an answer from it. Reduces hallucination and lets the model use private or fresh data without retraining. |
| **Crawling** | Visiting pages of a website by following links, like a search engine bot. |
| **Chunk** | A small piece of a page (about 800 words here). Search works on chunks, not whole pages, so the LLM gets only the relevant part. |
| **Chunk overlap** | Consecutive chunks share ~100 words so a sentence cut at a boundary is still found with its context. |
| **Embedding** | A list of numbers (a 384-dimensional vector) that represents the *meaning* of a text. Similar meanings → nearby vectors. |
| **Vector search** | Finding the chunks whose embeddings are closest to the question's embedding (cosine similarity). Good for meaning and synonyms. |
| **Keyword search / full-text search (FTS)** | Postgres `tsvector` / `tsquery` matching of words (with stemming). Good for exact names, codes, prices. |
| **Hybrid search** | Running both searches and combining the results. |
| **RRF** | Reciprocal Rank Fusion. Merges ranked lists: each result scores `1 / (k + rank)` in each list, scores are summed. Needs no score normalisation. |
| **pgvector** | Postgres extension that stores vectors and searches them, here with an **HNSW** index (approximate nearest neighbour, fast). |
| **Grounding** | Forcing the LLM to answer only from supplied evidence. |
| **SSRF** | Server-Side Request Forgery: tricking a server into fetching internal URLs. The crawler blocks this. |

---

## 3. High-level architecture

```text
┌──────────────────────┐   HTTP/JSON (Axios)   ┌───────────────────────────────────────────┐
│  React + TypeScript  │ ────────────────────► │  FastAPI backend (Python)                  │
│  Vite, Tailwind      │ ◄──────────────────── │                                            │
│  - WebsitePanel      │                       │  api/routes  → services → repositories     │
│  - ChatWindow        │                       │                                            │
│  - polls status 2.5s │                       │  Ingestion (background task)               │
└──────────────────────┘                       │  crawler → extractor → cleaner → chunker   │
                                               │  → embedding_service → Supabase            │
                                               │                                            │
                                               │  Chat                                      │
                                               │  embed → vector + keyword search → RRF     │
                                               │  → context_builder → llm_service           │
                                               └───────┬──────────────────┬─────────────────┘
                                                       │                  │
                                    supabase-py (REST) │                  │ HTTPS
                                                       ▼                  ▼
                                  ┌──────────────────────────┐   ┌────────────────────────┐
                                  │ Supabase Postgres        │   │ LLM provider           │
                                  │ websites, pages, chunks, │   │ OpenAI-compatible API  │
                                  │ chat_messages            │   │ or Google Gemini       │
                                  │ pgvector HNSW + FTS GIN  │   └────────────────────────┘
                                  └──────────────────────────┘
          External websites ◄── crawler (requests + Playwright fallback), robots.txt, sitemap.xml
```

**Layered backend** (each layer only calls the one below it):

| Layer | Folder | Responsibility |
| --- | --- | --- |
| Routes | `backend/app/api/routes/` | HTTP: validate input, call services, map errors to status codes |
| Services | `backend/app/services/` | Business logic: crawling, cleaning, chunking, embedding, search, LLM |
| Repositories | `backend/app/repositories/` | Database access only (Supabase queries and RPC calls) |
| Schemas | `backend/app/schemas/` | Pydantic models for requests and responses |
| Core / Utils | `backend/app/core/`, `backend/app/utils/` | Settings, logging, URL / text / hashing helpers |

This separation (the **repository pattern**) keeps SQL out of business logic and makes services easy to test with fakes.

---

## 4. Flow 1 — Ingesting a website

Triggered by **`POST /api/websites/ingest`** with `{ "url": "https://example.com" }`.

1. **Route** — `backend/app/api/routes/ingest.py`
   - Pydantic (`AnyHttpUrl`) validates the URL.
   - `normalize_url` canonicalises it (lowercase host, no fragment, no tracking params, no trailing slash).
   - `WebsiteRepository.create_or_get` inserts a `websites` row, or resets an existing one to `pending` / `Queued`.
   - The real work is scheduled with FastAPI `BackgroundTasks`, and the API returns **202 Accepted** immediately with the `website_id`. The browser never waits for the crawl.

2. **Orchestrator** — `backend/app/services/ingestion_service.py` → `IngestionService.ingest(website_id)`
   - Sets status `crawling` → runs the crawler.
   - Sets status `processing` → for each crawled page:
     1. `ContentExtractor.extract(html)` → title + sections. If nothing is extracted (JavaScript-rendered page), `RenderService` renders it in headless Chromium and tries again.
     2. `ContentCleaner.clean` → removes duplicated sentences and tiny fragments.
     3. SHA-256 hash of the content. **If the page exists with the same hash, it is skipped** (incremental re-crawl — no re-embedding cost).
     4. `PageRepository.save` (upsert on `website_id + normalized_url`).
     5. `ChunkingService.chunk` → chunk drafts.
     6. `EmbeddingService.embed_documents` → one 384-d vector per chunk (batched).
     7. `ChunkRepository.replace_for_page` → delete old chunks of that page, insert new ones.
   - After the loop, pages that were **not** seen in this crawl are deleted (the site removed them). This only happens if the crawl indexed something, so a temporary outage never wipes a working index.
   - Counts pages and chunks (with a small retry), sets status `completed`.
   - Any exception → status `failed` with the error message (shown in the UI).

3. **Frontend** polls `GET /api/websites/{id}` every 2.5 s while the status is not `completed` or `failed`, and shows Queued → Crawling → Indexing → Ready.

---

## 5. Flow 2 — Answering a question

Triggered by **`POST /api/chat`** with `{ "website_id": "<uuid>", "question": "..." }`. Implemented in `backend/app/api/routes/chat.py`.

1. **Validate** — `website_id` must be a UUID (else 422), question 3–2000 chars. The website must exist (else 404).
2. **Embed the question** — `get_embedding_service().embed_query(question)`. Runs in a thread (`asyncio.to_thread`) because the model is CPU-bound and would block the event loop.
3. **Two searches in parallel** with `asyncio.gather`:
   - `VectorSearchService.search` → SQL function `match_chunks_vector` (pgvector cosine distance, top 20).
   - `KeywordSearchService.search` → SQL function `match_chunks_keyword` (`websearch_to_tsquery` + `ts_rank_cd`, top 20). If the full question returns too few hits, it retries with individual meaningful words (stop-words removed).
4. **Merge** — `HybridSearchService.merge` applies RRF (`k = 60`), keeps the top 20.
5. **Rerank step** — `RerankerService.rerank` keeps the top 10 (currently it keeps the RRF order; it is the extension point for a cross-encoder).
6. **Relevance gate** — `RelevanceService.is_relevant`: is there a candidate whose score ≥ `RELEVANCE_THRESHOLD`?
   - **Yes** → `ContextBuilder.build` makes a context of up to 8,000 characters, each block labelled with title, heading and URL, and returns the matching `Source` list. `LLMService.answer_from_context` asks the LLM with a strict grounding prompt (temperature 0). If the model answers "I couldn't find that information on this website", it retries once with a more direct evidence prompt.
   - **No, or still not found** → `LLMService.answer_general` with a general-guidance prompt that forbids inventing company-specific facts. The answer is prefixed with **"General AI guidance (not verified against the website):"** and has no sources.
7. **Save** both messages with `ChatHistoryRepository.save_exchange`.
8. **Return** `{ answer, sources, retrieval: { candidates_count, reranked_count, top_score } }`.

---

## 6. Backend modules in detail

All paths are relative to `backend/app/`.

### 6.1 Entry point and configuration

| Module | Location | What it does |
| --- | --- | --- |
| App | `main.py` | Creates the FastAPI app, adds `CORSMiddleware` (only allowed frontend origins) and `TrustedHostMiddleware` (only allowed Host headers), registers the four routers, configures logging at startup (`lifespan`). |
| Settings | `core/config.py` | `Settings` class built on `pydantic-settings`: reads `backend/.env`, gives every option a typed default and validation bounds (for example `max_pages` between 1 and 1000). `get_settings()` is cached with `lru_cache`, so `.env` is read once. |
| Logging | `core/logging.py` | `logging.basicConfig` with timestamp, level and logger name. |
| DB client | `database/supabase_client.py` | `get_supabase()` creates one cached Supabase client from `SUPABASE_URL` and `SUPABASE_KEY`, and raises a clear error if they are missing. |

### 6.2 API routes (`api/routes/`)

| Route file | Endpoints | Notes |
| --- | --- | --- |
| `health.py` | `GET /health` | Liveness check. |
| `ingest.py` | `POST /api/websites/ingest` | Returns 202 and schedules `IngestionService.ingest` in the background. Detects a missing schema (`PGRST205`) and tells the user which migration to run. |
| `websites.py` | `GET /api/websites`, `GET/DELETE /api/websites/{id}`, `GET /api/websites/{id}/messages` | Path IDs are typed `UUID`, so bad IDs fail with 422 before touching the database. Database errors become 503 with a helpful message. |
| `chat.py` | `POST /api/chat` | The whole question-answering pipeline (section 5). `RuntimeError` from services (missing key, quota, timeout) → 503 with the message. Anything else → 502 and a logged stack trace. |

### 6.3 Ingestion services (`services/`)

#### `crawler.py` — `WebsiteCrawler`
- **Start:** normalises the start URL, checks it is public, loads `robots.txt` (`RobotsService`) and `sitemap.xml` (`SitemapService`).
- **Queue:** breadth-first search (`collections.deque`). The start page is depth 0; sitemap URLs enter at depth 1, sorted so URLs in the same section as the start URL come first.
- **Limits:** stops at `MAX_PAGES`; follows links only while `depth < MAX_DEPTH`; skips visited URLs and URLs disallowed by robots.txt; waits `CRAWL_DELAY_SECONDS` between pages.
- **Same-domain only:** `_normalise_internal_url` accepts a link only if its host equals the site's host (ignoring `www.`) and it is not a binary file (`.pdf`, `.jpg`, `.zip`, …).
- **Fetching (`_fetch`):**
  - `_assert_public` resolves the hostname and **rejects private, loopback, link-local and reserved IPs** (SSRF protection), on every request, including redirects.
  - Redirects are followed manually (max 5) and only if they stay on the same site.
  - Only `text/html` responses are kept. The body is read in 64 KB blocks and abandoned past `MAX_PAGE_BYTES`, so a huge or endless response cannot exhaust memory.
  - Character encoding: if the server doesn't declare a charset, BeautifulSoup's `UnicodeDammit` detects it from `<meta charset>` or by sniffing (avoids `Â£`-style mojibake).
  - Network errors are retried 3 times with backoff, then the page is skipped.
- **JavaScript pages:** if a page has no internal links in its static HTML, it is rendered with Playwright to discover links.

#### `robots_service.py` — `RobotsService`
Downloads `/robots.txt` with Python's `urllib.robotparser`. If it is missing or unreachable, everything is allowed. `allowed()` checks each URL for the crawler's user agent `WebsiteAIChatbot/1.0`.

#### `sitemap_service.py` — `SitemapService`
Downloads `/sitemap.xml` (max 5 MB), parses it with `xml.etree.ElementTree`, and collects every `<loc>` URL. Failures return an empty set; crawling continues by links.

#### `render_service.py` — `RenderService`
Expensive fallback: launches headless Chromium with Playwright, opens the page, waits for `networkidle`, returns the rendered HTML. Any failure returns `None` and is logged, so a missing browser never breaks ingestion.

#### `content_extractor.py` — `ContentExtractor`
- Parses HTML with BeautifulSoup + lxml.
- **Removes noise:** `script, style, noscript, svg, iframe, nav, footer, form`, and cookie / banner elements.
- Picks the main content root: `<main>` → `<article>` → `[role=main]` → `<body>`.
- Walks `h1–h4, p, li, td` in order. Each heading starts a new **section**, and keeps a **heading path** (for example `Pricing › Business plan`), so every chunk knows where it came from.
- Returns `None` if the page has under 100 characters of text (triggers the JavaScript render fallback).

#### `content_cleaner.py` — `ContentCleaner`
Splits sections into sentences **at sentence boundaries only** (so `$19.99` and `v2.1` stay intact), removes sentences repeated anywhere on the page (headers, repeated CTAs), and drops sections under 50 characters.

#### `chunking_service.py` — `ChunkingService`
- Sentence-aware chunking: adds whole sentences until the chunk would exceed `CHUNK_SIZE` words (800).
- When a chunk is closed, the last sentences totalling up to `CHUNK_OVERLAP` words (100, capped at half the chunk size) are carried into the next chunk.
- A single sentence longer than the chunk size is split into word windows.
- Chunks never cross sections, so each keeps its section heading.
- Token count is approximated by word count (`utils/text_utils.py`).

#### `deduplicator.py` — `Deduplicator`
`page_hash(content)` → SHA-256 (`utils/hashing.py`). Used to skip unchanged pages on re-crawl.

#### `embedding_service.py` — `EmbeddingService`
- Loads Sentence Transformers model `sentence-transformers/multi-qa-MiniLM-L6-dot-v1` on CPU, **once** (`lru_cache` singleton), because loading a model is slow.
- Verifies the model's dimension equals `EMBEDDING_DIM` (384), which must match the `vector(384)` column.
- `embed_documents` encodes in a batch with `normalize_embeddings=True` (unit vectors, so cosine similarity is well-behaved). `embed_query` embeds one question.
- Runs locally: no per-request embedding API cost and no data sent to a third party for indexing.

#### `ingestion_service.py` — `IngestionService`
The orchestrator described in section 4. It also owns status updates and the stale-page cleanup.

### 6.4 Retrieval and answer services (`services/`)

#### `vector_search_service.py` — `VectorSearchService`
Calls the `match_chunks_vector` SQL function: `ORDER BY embedding <=> query_embedding` (cosine distance) and returns `1 - distance` as similarity, plus the page URL and title via a join.

#### `keyword_search_service.py` — `KeywordSearchService`
Calls `match_chunks_keyword`, which uses `websearch_to_tsquery('english', question)` against the generated `search_vector` column, ranked with `ts_rank_cd`. Because `websearch_to_tsquery` ANDs words together, a long question can match nothing; the service then searches each meaningful word (≥ 3 chars, not a stop-word) and adds new results until it has `count` items.

#### `hybrid_search_service.py` — `HybridSearchService`
Implements **Reciprocal Rank Fusion**:

```text
score(chunk) = Σ over lists  1 / (k + rank_in_that_list)      k = 60
```

A chunk ranked #1 in both lists scores `2/61 ≈ 0.0328`; #1 in only one list scores `1/61 ≈ 0.0164`. Chunks found by both methods rise to the top. RRF uses only ranks, so it doesn't need to compare cosine similarity with `ts_rank` scores, which live on different scales.

#### `reranker_service.py` — `RerankerService`
Currently keeps the RRF order and truncates to `RERANK_TOP_K` (10). It is a deliberate extension point: swapping in a cross-encoder (a model that reads question and chunk together) would improve precision at the cost of latency. A `RERANKER_MODEL` setting already exists for this.

#### `relevance_service.py` — `RelevanceService`, `NOT_FOUND`, `is_not_found`
- `is_relevant` passes if the top candidate's score ≥ `RELEVANCE_THRESHOLD`.
- `NOT_FOUND` is the exact sentence the grounded prompt must use when evidence is missing; `is_not_found` compares tolerantly (curly quotes, trailing period, whitespace).

#### `context_builder.py` — `ContextBuilder`
Builds the LLM context from the top candidates, each block formatted as:

```text
SOURCE
Title: …
Heading: …
URL: …
Content:
…
```

It stops before 8,000 characters (controls cost and keeps within the model's context window), skips duplicates, and returns the matching `Source` objects so the UI shows exactly what the model saw.

#### `llm_service.py` — `LLMService`
- **Providers:** OpenAI-compatible (`openai.AsyncOpenAI` with a configurable `base_url`, so OpenAI, OpenRouter and similar all work) or **Gemini** via its REST API (`requests`, retried once on 5xx).
- **Prompts:**
  - `SYSTEM_PROMPT` — answer only from context, don't guess, reply with the exact not-found sentence if evidence is insufficient, mention conflicts, be concise.
  - `EVIDENCE_RETRY_PROMPT` — second attempt when the first answer was "not found" even though evidence was retrieved.
  - `GENERAL_PROMPT` — general help without inventing company facts (addresses, prices, policies).
- `temperature=0` for consistent, factual answers; `max_retries=0` and a timeout so the API fails fast.
- **Error mapping:** provider errors become specific exceptions with user-readable messages — invalid key (401), quota / credits (429), model unavailable (403/404/410), timeout — which the chat route returns as 503.

### 6.5 Repositories (`repositories/`)

| Module | Table | Main methods |
| --- | --- | --- |
| `website_repository.py` | `websites` | `create_or_get`, `get`, `list` (newest first), `update`, `delete` |
| `page_repository.py` | `pages` | `get_by_url`, `save` (upsert on `website_id,normalized_url`), `count_by_website`, `delete_except` (removes pages not seen in the latest crawl, in batches of 100 IDs) |
| `chunk_repository.py` | `chunks` | `replace_for_page`, `vector_search` (RPC), `keyword_search` (RPC), `count_by_website` |
| `chat_history_repository.py` | `chat_messages` | `list_for_website` (ordered by time), `save_exchange` (user + assistant rows in one insert) |

### 6.6 Schemas (`schemas/`) and utils (`utils/`)

| Module | Contents |
| --- | --- |
| `schemas/chat.py` | `ChatRequest` (UUID `website_id`, question 3–2000 chars), `ChatResponse`, `ChatMessage` |
| `schemas/common.py` | `Source` (title, heading, url), `RetrievalInfo` |
| `schemas/ingest.py` | `IngestRequest` (`AnyHttpUrl`), `IngestResponse` |
| `schemas/website.py` | `WebsiteSummary`, `WebsiteDeleteResponse` |
| `utils/url_utils.py` | `normalize_url` (scheme check, lowercase, strip fragment, `utm_*` and click IDs, trailing slash), `is_internal_html_url` |
| `utils/hashing.py` | `sha256_text` |
| `utils/text_utils.py` | `normalize_whitespace`, `count_tokens_approximately` |

---

## 7. Database design

Defined in `supabase/migrations/`.

```text
websites 1 ──< pages 1 ──< chunks
    1
    └──────< chat_messages
(all child rows: ON DELETE CASCADE)
```

| Table | Key columns | Notes |
| --- | --- | --- |
| `websites` | `id`, `normalized_url` (unique), `domain`, `status`, `processing_step`, `pages_count`, `chunks_count`, `error_message` | `status` is constrained to `pending, crawling, processing, completed, failed`. |
| `pages` | `website_id`, `url`, `normalized_url`, `title`, `content`, `content_hash`, `last_crawled_at` | Unique on `(website_id, normalized_url)` — enables upsert. |
| `chunks` | `page_id`, `chunk_index`, `heading`, `content`, `token_count`, `embedding vector(384)`, `search_vector tsvector` | `search_vector` is a **generated column**: `to_tsvector('english', heading || content)`, always in sync. Unique on `(page_id, chunk_index)`. |
| `chat_messages` | `website_id`, `role` (`user`/`assistant`), `content`, `sources jsonb`, `created_at` | Index on `(website_id, created_at, id)` for ordered history. |

**Indexes:**
- `HNSW` on `chunks.embedding` with `vector_cosine_ops` — approximate nearest-neighbour search, fast at scale.
- `GIN` on `chunks.search_vector` — full-text search.
- B-tree indexes on foreign keys.

**SQL functions:** `match_chunks_vector` and `match_chunks_keyword` run the searches inside Postgres (one round-trip, filtering by website and joining page URL/title). Both cap results at 50.

**Security:** Row Level Security is enabled on all tables; functions are `security invoker` with a fixed `search_path`; execution is revoked from `anon` and `authenticated` and granted only to `service_role`. Only the backend (with the service-role key) can read or write.

**Triggers:** `set_updated_at` keeps `updated_at` current on `websites` and `pages`.

---

## 8. Frontend modules in detail

All paths are relative to `frontend/src/`.

| Module | Location | What it does |
| --- | --- | --- |
| Entry | `main.tsx`, `App.tsx` | Mounts React with `BrowserRouter`; one route (`/`) → `HomePage`, everything else redirects to `/`. |
| Page / state | `pages/HomePage.tsx` | Holds all state: websites, active website, messages, busy flags, errors. Loads the website list on start, loads chat history when the active website changes, **polls status every 2.5 s** while indexing, and handles ingest, send and delete. `errorText` turns Axios errors (including FastAPI 422 validation lists) into readable messages. |
| Sidebar | `components/website/WebsitePanel.tsx` | URL form ("Add website"), website list with a status dot (green ready, amber in progress, red failed), page/chunk counts, failure reason, and an accessible Delete button with a confirmation. |
| Chat | `components/chatbot/ChatWindow.tsx` | Message list, answers with **numbered source citations** that link to the original pages, auto-scroll, composer (Enter sends, Shift+Enter adds a line), disabled until the website is ready. |
| API client | `api/client.ts`, `api/websiteApi.ts`, `api/chatApi.ts` | Axios instance with `VITE_API_BASE_URL` (default `http://localhost:8000`) and one small function per endpoint. |
| Types | `types/index.ts` | `Website`, `Source`, `ChatResponse`, `Message`. |
| Styles | `styles/index.css`, `tailwind.config.js` | Tailwind; slate neutrals with one cyan accent. |

---

## 9. Configuration

All backend settings come from `backend/.env` (template: `backend/.env.example`) through `core/config.py`. The frontend has a single setting, `VITE_API_BASE_URL`, in `frontend/.env`.

| Group | Settings |
| --- | --- |
| Database | `SUPABASE_URL`, `SUPABASE_KEY` (service role — backend only) |
| LLM | `LLM_PROVIDER` (`openai` or `gemini`), `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `LLM_TIMEOUT_SECONDS` |
| Embeddings | `EMBEDDING_MODEL`, `EMBEDDING_DIM` (must match the `vector(384)` column) |
| Crawling | `MAX_PAGES`, `MAX_DEPTH`, `REQUEST_TIMEOUT`, `MAX_PAGE_BYTES`, `CRAWL_DELAY_SECONDS` |
| Chunking | `CHUNK_SIZE`, `CHUNK_OVERLAP` |
| Retrieval | `VECTOR_TOP_K`, `KEYWORD_TOP_K`, `RERANK_TOP_K`, `RRF_K`, `RELEVANCE_THRESHOLD` |
| HTTP | `CORS_ORIGINS`, `ALLOWED_HOSTS` |

---

## 10. Error handling

| Situation | What the user sees |
| --- | --- |
| Invalid URL or website ID | 400 / 422 with a readable message |
| Website deleted or unknown | 404 "Website not found" |
| Supabase not configured or down | 503 "Supabase database is unavailable…" |
| Migration not run (`PGRST205`) | 503 naming the exact migration file to run |
| Missing / invalid LLM key, quota exhausted, model unavailable, timeout | 503 with a specific message |
| Unexpected server error | 502 "Unable to answer that question right now" (full stack trace in the logs) |
| Ingestion fails | Website status `failed` and `error_message`, shown in the sidebar |
| One page fails to download | Retried 3 times, then skipped; the crawl continues |
| Playwright / Chromium missing | Rendering fallback is skipped and logged; static HTML is still indexed |

---

## 11. Security

- **SSRF protection** — every fetched host is DNS-resolved and refused if any address is private, loopback, link-local or reserved; redirects are followed manually and re-checked.
- **Resource limits** — page size cap (read in blocks), max pages, max depth, request timeouts, sitemap size cap, context size cap, question length cap.
- **Polite crawling** — robots.txt, delay between requests, identifiable user agent.
- **Secrets** — keys only in `backend/.env` (git-ignored); the frontend never sees the Supabase service key or LLM keys.
- **Database** — RLS enabled, search functions restricted to `service_role`.
- **HTTP** — CORS allow-list and `TrustedHostMiddleware`.
- **Prompt safety** — website text is passed as *context*, and the system prompt restricts answers to it; the general fallback is clearly labelled.
- **Missing for production** — authentication, per-user data separation and rate limiting (see section 14).

---

## 12. Testing

Run with `cd backend; .\venv\Scripts\python -m pytest -q`. Tests use **fakes and monkeypatching**, so they don't need Supabase or an LLM key.

| Test file | What it checks |
| --- | --- |
| `test_urls.py` | URL normalisation and internal-link rules |
| `test_cleaning.py` | Duplicate sentence removal, deterministic hashing |
| `test_chunking.py` | Chunk sizes and overlap |
| `test_keyword_search.py` | Per-word fallback search |
| `test_hybrid_search.py` | RRF merging order |
| `test_reranker_service.py` | Top-K truncation |
| `test_ingestion_service.py` | Retry when counting totals |
| `test_ingest_route.py`, `test_chat_route.py` | Route behaviour and error codes |
| `test_llm_errors.py`, `test_gemini_llm.py`, `test_llm_context_retry.py` | Provider error mapping, Gemini parsing, not-found retry |
| `test_fixes.py` | Decimals survive cleaning, tolerant not-found matching, UUID validation (422), stale-page deletion, charset detection |

Frontend: `npm run build` runs the TypeScript compiler (`tsc -b`) and the Vite production build.

---

## 13. Design decisions and trade-offs

| Decision | Why | Trade-off |
| --- | --- | --- |
| **RAG instead of fine-tuning** | Works on any website immediately, content stays fresh, answers cite sources, no training cost. | Answer quality depends on retrieval quality. |
| **Hybrid search (vector + keyword)** | Vectors catch meaning ("cost" ≈ "price"); keywords catch exact terms (product names, codes, numbers) that embeddings blur. | Two queries per question (run in parallel). |
| **RRF to merge** | Simple, robust, no tuning, no need to normalise incompatible scores. | Ignores how confident each search was. |
| **Local embeddings (MiniLM, 384-d)** | Free, fast on CPU, private, small vectors → small index. | Lower quality than large API embedding models; English-focused. |
| **pgvector in Supabase** | One database for relational data, vectors and full-text search; transactions and cascades; no extra vector DB to run. | Dedicated vector DBs scale further for very large corpora. |
| **HNSW index** | Fast approximate search with good recall. | Approximate, uses more memory than IVFFlat. |
| **Sentence-aware chunks with overlap** | Chunks don't cut sentences, and context near boundaries isn't lost. | Overlap stores some text twice. |
| **Content hashing** | Re-crawls skip unchanged pages → no re-embedding. | Any small change re-embeds the whole page. |
| **Background tasks for ingestion** | API stays responsive; the UI polls status. | In-process: lost if the server restarts; not for multiple servers. |
| **Polling instead of WebSockets** | Simple and reliable for a few-second cadence. | Some wasted requests. |
| **Grounded prompt + explicit "not found" + labelled fallback** | Reduces hallucination and is honest about unverified answers. | Sometimes refuses when evidence is phrased indirectly (mitigated by the retry prompt). |
| **Temperature 0** | Deterministic, factual answers. | Less varied wording. |
| **Repository pattern** | Business logic is testable with fakes; SQL in one place. | A little more code. |

---

## 14. Known limitations and next improvements

1. **Real reranking** — plug a cross-encoder (for example `ms-marco-MiniLM`) into `RerankerService` for better precision.
2. **Relevance threshold** — the default `0.0` lets any match through; tune it on real questions, or use the reranker score.
3. **Durable job queue** — replace `BackgroundTasks` with Celery / RQ / a Postgres job table so ingestion survives restarts, can scale out, and two crawls of the same site can't run at once.
4. **Authentication and multi-tenancy** — add users, attach websites to owners, enforce with RLS policies, add rate limiting.
5. **Streaming answers** — stream LLM tokens to the UI (Server-Sent Events) for faster perceived response.
6. **Conversation memory** — send recent messages so follow-up questions ("what about the second one?") work.
7. **Better token counting** — use a real tokenizer instead of word count.
8. **Scheduled re-crawls** — keep indexes fresh automatically.
9. **Evaluation** — a fixed question set with expected sources to measure retrieval recall and answer faithfulness (for example with RAGAS).
10. **Multilingual** — a multilingual embedding model and FTS configuration.
11. **Observability** — log retrieval scores, latency and token usage per request.

---

## 15. Interview preparation

### 15.1 How to explain the project (2 minutes)

1. **Problem** — Businesses want a chatbot that answers from *their* website, without hallucinating.
2. **Approach** — RAG: index the website, retrieve relevant chunks, generate an answer from them only.
3. **Ingestion** — polite BFS crawler (robots.txt, sitemap, depth/page limits, SSRF protection, Playwright fallback) → BeautifulSoup extraction by heading sections → cleaning → sentence-aware chunking with overlap → local embeddings → Supabase (pgvector + full-text).
4. **Retrieval** — vector and keyword search in parallel, merged with Reciprocal Rank Fusion.
5. **Generation** — bounded context with source labels, strict grounding prompt at temperature 0, honest labelled fallback when there's no evidence.
6. **Engineering** — FastAPI layered architecture (routes / services / repositories), async with thread offloading, background ingestion with status polling, typed config, error mapping to clear HTTP codes, RLS-locked database, pytest with fakes, React + TypeScript frontend.

### 15.2 Questions and answers

**Q: What is RAG and why use it here?**
A: Retrieval-Augmented Generation retrieves relevant documents and gives them to an LLM as context. Here it lets the bot answer from any website without training, keeps answers current after a re-crawl, and allows citing sources. Fine-tuning would be expensive, slow to update, and still couldn't cite pages.

**Q: How do you reduce hallucinations?**
A: (1) The model only receives retrieved website text, (2) the system prompt forbids outside knowledge and defines an exact "not found" reply, (3) temperature 0, (4) sources are returned so users can verify, (5) when there's no evidence the answer is explicitly labelled as unverified general guidance.

**Q: Why hybrid search? Isn't vector search enough?**
A: Embeddings capture meaning but blur exact tokens — product codes, names, prices, rare words. Full-text search is exact but misses synonyms. Combining both improves recall on both kinds of question.

**Q: Explain Reciprocal Rank Fusion.**
A: For each result, sum `1/(k + rank)` over the result lists it appears in, with `k = 60`. Items ranked well in both lists win. It uses ranks only, so you don't have to normalise cosine similarity against `ts_rank`, which are on different scales. `k` dampens the advantage of the very top ranks.

**Q: How did you choose chunk size and overlap?**
A: About 800 words keeps a coherent idea (a section of a page) while fitting several chunks into an 8,000-character context; 100 words of overlap keeps context across boundaries. Chunks follow sentence boundaries and never cross headings, and each stores its heading path, which also helps the model and the citations. These are configurable and should be tuned with an evaluation set.

**Q: What is an embedding and why 384 dimensions?**
A: A vector representing the meaning of a text; similar texts are close in vector space. `multi-qa-MiniLM-L6` produces 384 dimensions, is trained for question-to-passage retrieval, runs fast on CPU, and keeps the index small. The database column is `vector(384)`, and the service checks the model matches at startup.

**Q: What is HNSW?**
A: Hierarchical Navigable Small World — a graph-based approximate nearest-neighbour index. It searches in roughly logarithmic time with high recall, instead of comparing the query with every vector.

**Q: Why Supabase/Postgres instead of Pinecone or another vector database?**
A: One system holds relational data, vectors and full-text search, with foreign keys, cascading deletes and SQL functions — simpler to run and keep consistent. For hundreds of millions of vectors a dedicated vector DB could be considered.

**Q: How does the crawler avoid causing problems?**
A: It follows robots.txt, adds a delay between requests, limits pages and depth, stays on the same domain, skips binary files, caps the page size, retries with backoff, and blocks private IP addresses to prevent SSRF.

**Q: What is SSRF and how do you prevent it?**
A: Server-Side Request Forgery: a user submits a URL like `http://169.254.169.254/` or `http://localhost:5432` to make the server reach internal systems. The crawler resolves each host and refuses any non-global IP, and re-checks after every redirect.

**Q: How do you handle JavaScript-heavy websites?**
A: If static HTML yields no content or no links, Playwright renders the page in headless Chromium and the rendered HTML is used. It is a fallback only, because it is much slower.

**Q: How does re-indexing work without re-embedding everything?**
A: Each page's cleaned content is hashed with SHA-256. If the stored hash matches, the page is skipped. Changed pages get their chunks replaced, and pages no longer found on the site are deleted.

**Q: Why run ingestion in the background? How does the UI know progress?**
A: Crawling can take minutes, longer than an HTTP request should wait. The endpoint returns 202 with an ID; the job updates `status` and `processing_step` in the database; the frontend polls every 2.5 seconds.

**Q: The chat endpoint is `async`, but the embedding model and Supabase client are synchronous. How do you avoid blocking?**
A: CPU-bound and blocking calls run in worker threads with `asyncio.to_thread`, and the two searches run concurrently with `asyncio.gather`.

**Q: How would you scale this?**
A: Move ingestion to a durable queue with worker processes; run multiple stateless API instances behind a load balancer; cache question embeddings; tune the HNSW parameters; add read replicas; stream LLM responses; add rate limiting per user.

**Q: How would you measure quality?**
A: Build a test set of questions with expected source pages. Measure retrieval (recall@k, MRR) and answer quality (faithfulness to context, relevance), for example with RAGAS or an LLM-as-judge, and track it whenever chunking, models or prompts change.

**Q: What would you improve first?**
A: A real cross-encoder reranker plus a tuned relevance threshold (better precision), then a durable job queue, then authentication and multi-tenancy.

**Q: What bugs did you find and fix?**
A: (1) The cleaner split text on every period, corrupting prices like `$19.99` — fixed by splitting only at sentence boundaries. (2) Pages without a declared charset were decoded as Latin-1, producing `Â£` — fixed with encoding detection. (3) The crawler could read an unlimited response body into memory — fixed by streaming with a size cap. (4) Re-crawls never removed deleted pages, so stale content was still answered — fixed with a post-crawl cleanup that never runs after an empty crawl. (5) Invalid IDs reached the database and returned 500 — fixed with UUID validation (422). (6) The "not found" detection needed an exact string match — made tolerant.

**Q: Which libraries did you use and why?**
A: FastAPI (async, automatic validation and OpenAPI docs), Pydantic and pydantic-settings (typed models and config), Requests (HTTP), BeautifulSoup + lxml (fast, tolerant HTML parsing), Playwright (JavaScript rendering), Sentence Transformers (local embeddings), supabase-py (database), OpenAI SDK (any OpenAI-compatible provider), React + TypeScript + Vite + Tailwind (typed, fast frontend), pytest (tests).

### 15.3 Numbers worth remembering

| Item | Value |
| --- | --- |
| Embedding dimensions | 384 |
| Chunk size / overlap | 800 / 100 words |
| Candidates per search | 20 vector + 20 keyword |
| RRF `k` | 60 |
| Chunks sent to the LLM | up to 10, max 8,000 characters |
| Crawl limits | 500 pages, depth 3, 0.3 s delay, 2 MB per page |
| Status polling | every 2.5 s |
| Question length | 3–2000 characters |
| LLM temperature | 0 |

### 15.4 Quick file map

```text
backend/app/main.py                              app, middleware, routers
backend/app/core/config.py                       settings from .env
backend/app/api/routes/ingest.py                 POST /api/websites/ingest
backend/app/api/routes/chat.py                   POST /api/chat (RAG pipeline)
backend/app/api/routes/websites.py               list / get / delete / history
backend/app/services/ingestion_service.py        ingestion orchestrator
backend/app/services/crawler.py                  BFS crawler, SSRF guard
backend/app/services/content_extractor.py        HTML → sections
backend/app/services/content_cleaner.py          de-duplication
backend/app/services/chunking_service.py         sentence-aware chunks
backend/app/services/embedding_service.py        Sentence Transformers
backend/app/services/keyword_search_service.py   full-text search
backend/app/services/vector_search_service.py    pgvector search
backend/app/services/hybrid_search_service.py    RRF
backend/app/services/context_builder.py          LLM context + sources
backend/app/services/llm_service.py              OpenAI / Gemini, prompts
backend/app/repositories/*.py                    Supabase data access
supabase/migrations/*.sql                        schema, indexes, SQL functions
frontend/src/pages/HomePage.tsx                  state, polling
frontend/src/components/website/WebsitePanel.tsx sidebar
frontend/src/components/chatbot/ChatWindow.tsx   chat with citations
```
