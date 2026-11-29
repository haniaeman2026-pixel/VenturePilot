# VenturePilot AI — Architecture

## Runtime flow

1. The browser submits a validated startup brief to `POST /api/strategy/start`.
2. FastAPI creates a SQLite session and starts a background thread.
3. LangGraph invokes six specialist nodes sequentially with a shared typed state.
4. Each node logs its state transition and persists the latest shared state.
5. The browser polls `GET /api/strategy/{session_id}/status` to render progress and event activity.
6. The founder approves the completed strategy.
7. The report service generates a PDF; the share service creates an unguessable bearer token.

## Persistence

SQLite stores strategy payloads, lifecycle state, execution events, knowledge document metadata and share-token mappings. Uploaded files are stored locally under `uploads/`; extracted text is placed in `knowledge_base/` so the lexical retriever can include it in later agent prompts.

## Workflow controls

Pause and resume are cooperative `threading.Event` controls checked at node boundaries. Stop is also cooperative and prevents the next node from running. The system does not attempt to terminate an in-flight Groq request.

## Trust boundaries

- Groq API keys are stored in the local `.env` file and are not returned by settings endpoints.
- Uploaded filenames are normalized to basenames; stored files use generated UUID names.
- Shared report URLs are bearer tokens and should be treated as public to anyone possessing the URL.
- Market sizing, competitor examples and financial estimates are explicitly assumptions unless the founder supplies validated source data.

## Extension points

- Replace lexical retrieval with Chroma or FAISS.
- Add external market-data connectors with source citations and retrieval timestamps.
- Add authentication, role-based access, tenant separation, audit exports and database migrations before multi-user deployment.
- Replace local SQLite/file storage with managed persistence for cloud deployment.
