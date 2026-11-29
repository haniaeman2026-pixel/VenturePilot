# VenturePilot AI — Strategic Intelligence Workspace

A locally runnable, portfolio-grade multi-agent startup strategy advisor built with **FastAPI, LangGraph, Groq, SQLite, and a responsive dark web interface**.

## What the platform does

A founder submits a startup idea and a sequential LangGraph workflow coordinates six specialist agents. The refreshed command center includes a terminal-style live execution feed and a dedicated agent activity monitor that display events returned by the running workflow:

1. **Startup Idea Validation** — problem statement, target audience, value proposition, feasibility, assumptions and experiments.
2. **Market Research** — trends, customer needs, opportunities and TAM/SAM/SOM estimates with explicit assumptions.
3. **Competitor Analysis** — direct/indirect alternatives, strengths, weaknesses and differentiation hypotheses.
4. **Business Model** — revenue streams, pricing hypotheses, acquisition, retention and operating metrics.
5. **Financial Planning** — startup costs, monthly expenses, revenue scenarios, runway and break-even guidance.
6. **Investor Pitch** — executive summary, value proposition, go-to-market plan, funding recommendation and pitch outline.

The agents share LangGraph state. Results and execution events persist in SQLite. The founder approval gate controls final PDF export and creation of a tokenized share link.

## Workspace modules

- Command center with workspace analytics and service health.
- New strategy form and background agent workflow.
- Live workflow progress with agent states and event log.
- Dashboard Command Terminal with real workflow event streaming, progress bar, and Pause / Resume / Stop controls.
- Live Agent Activity monitor showing the current state and latest event for each specialist.
- Pause, resume and stop controls. Controls take effect between agent tasks; an in-flight provider request is allowed to return.
- Strategy history with search, reopen and delete.
- Market intelligence, financial studio and risk center populated from the selected strategy's actual agent outputs.
- Knowledge base uploads for PDF, DOCX, TXT and Markdown. Extracted text is retrieved locally as context for future runs.
- Reports center with founder-approved PDF downloads and shareable report pages.
- Context-aware strategy copilot with persisted per-strategy chat history.
- Settings for Groq API key, model and temperature.
- System diagnostics and installed version display.

## Requirements

- Python 3.10+
- Windows PowerShell, macOS or Linux
- Groq API key for live model inference (optional; demo mode works without it)

## Windows setup

Extract the ZIP, open the `ai-startup-strategy-advisor` folder in VS Code, then run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

If PowerShell blocks environment activation, run this in the current terminal and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Or run the included setup script:

```powershell
.\run_windows.ps1
```

Open:
- Dashboard: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/health

## macOS / Linux

```bash
chmod +x run_mac_linux.sh
./run_mac_linux.sh
```

## Configure Groq

The easiest method is **Settings → Groq configuration** in the app. You can also edit `.env`:

```env
GROQ_API_KEY=your_actual_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
TEMPERATURE=0.25
```

Restart the server after editing `.env` manually. The application never sends the stored key back to the browser; the settings page only shows a masked indicator.

If your Groq account does not have access to the configured model, choose an available model in Settings. Without a key, the full workflow can be tested in demo mode. Demo output is illustrative and is not live AI research.

## Refreshed command center

The dashboard now places the live execution terminal and six-agent activity monitor directly below the workspace metrics. The terminal is populated from the strategy status API; it does not generate pretend AI output. Start a strategy to see real workflow events. Pause / Resume / Stop buttons call the existing workflow-control API and retain its cooperative agent-boundary behaviour.

## How to test the application

1. Open **New strategy** and enter a startup idea with at least 20 characters.
2. Click **Launch agent workflow**.
3. Watch the six agent cards and event log update while the background workflow runs.
4. Test Pause / Resume / Stop. These controls are cooperative and take effect at agent boundaries; they do not interrupt an active network request.
5. Open each specialist finding and inspect the output.
6. Add optional review notes and click **Approve strategy**.
7. Click **Download PDF** or **Share report**. Share links are bearer links: anyone with the link can view that report.
8. Reopen the saved run from **Strategy history**.
9. Upload a PDF, DOCX, TXT or Markdown document in **Knowledge base**; it will be included in local retrieval context for subsequent strategy runs.
10. Open **System & updates** to inspect service health and the installed application version.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | API and AI provider status |
| GET | `/api/analytics` | Workspace counts |
| GET | `/api/agents` | Agent directory |
| POST | `/api/strategy/start` | Start background multi-agent workflow |
| POST | `/api/strategy` | Synchronous compatibility endpoint |
| GET | `/api/strategy/{id}/status` | Live workflow state and events |
| POST | `/api/strategy/{id}/control/{pause\\|resume\\|cancel}` | Cooperative workflow controls |
| GET | `/api/sessions` | Search/list history |
| GET | `/api/sessions/{id}` | Session payload and event log |
| POST | `/api/sessions/{id}/save` | Mark as saved in history |
| DELETE | `/api/sessions/{id}` | Delete a strategy |
| POST | `/api/sessions/{id}/approval` | Approve or reject final report |
| POST | `/api/sessions/{id}/revision` | Save revision notes |
| GET/POST | `/api/sessions/{id}/chat` | Strategy copilot and chat history |
| GET | `/api/sessions/{id}/report.pdf` | Download approved PDF |
| POST | `/api/sessions/{id}/share` | Create share token |
| GET | `/shared/{token}` | View shared report |
| GET/POST/DELETE | `/api/knowledge...` | Manage knowledge documents |
| GET/PUT | `/api/settings` | Read/update AI configuration |
| GET | `/api/system` | System diagnostics |

## Architecture

```mermaid
flowchart TD
    A[Founder Workspace] --> B[FastAPI]
    B --> C[Background Workflow Controller]
    C --> D[LangGraph Shared State]
    D --> E[Idea Validation Agent]
    E --> F[Market Research Agent]
    F --> G[Competitor Agent]
    G --> H[Business Model Agent]
    H --> I[Financial Planning Agent]
    I --> J[Investor Pitch Agent]
    K[Knowledge Base] --> D
    D --> L[SQLite Sessions and Events]
    J --> M[Founder Approval Gate]
    M --> N[PDF Report and Share Link]
```

## Project structure

```text
ai-startup-strategy-advisor/
├── app/
│   ├── agents.py
│   ├── config.py
│   ├── controls.py
│   ├── database.py
│   ├── knowledge.py
│   ├── main.py
│   ├── report.py
│   ├── schemas.py
│   ├── state.py
│   └── workflow.py
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── knowledge_base/
├── uploads/
├── data/
├── tests/
├── .env.example
├── requirements.txt
├── ARCHITECTURE.md
└── README.md
```

## Data, security and production notes

- SQLite and uploaded knowledge files are stored locally.
- `.env`, the database, and uploaded user documents are excluded from Git by `.gitignore`.
- Share links are bearer links. Do not share sensitive business data through public links.
- This portfolio build does not include user authentication, tenant isolation, encryption-at-rest, rate limiting, managed backups or security auditing.
- The local knowledge retriever is a lightweight lexical retrieval implementation, not a hosted vector database. It is suitable for a local demo and can be replaced with Chroma/FAISS for larger corpora.
- Market and competitor analysis is not live web research unless separately connected to verified data sources. The agents are instructed to label assumptions rather than invent citations.
- Financial projections are illustrative planning scenarios, not investment advice.
- Pause, resume and stop are cooperative controls at agent boundaries. A provider request already in progress is not forcefully terminated.
- The Updates page reports the installed version and system health; it does not self-modify project source files.

## Assignment submission checklist

- [ ] Run the app and test all six agents in Groq mode.
- [ ] Test demo mode with no API key.
- [ ] Approve a strategy and download a PDF.
- [ ] Create and open a share link.
- [ ] Upload and remove a knowledge document.
- [ ] Verify strategy history, search, reopen and delete.
- [ ] Capture screenshots and record a 3–5 minute demo.
- [ ] Push the repository to GitHub.
- [ ] Prepare an 8–10 slide presentation.
