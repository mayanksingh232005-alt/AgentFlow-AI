# AgentFlow AI

**AI-Powered Workflow Planning and Web Research Assistant**

AgentFlow AI is a lightweight AI-assisted workflow planning and web research prototype. It transforms natural-language goals into structured task sequences, enables human review of proposed workflows, and generates research reports using web search results.

**Live Demo:** https://prompt-wars-x-agent-x-2-0-nu.vercel.app/

**Backend:** https://promptwars-x-agent-x-2-0.onrender.com/

---

## 1. Key Features

- **AI Workflow Planning:** Uses Groq-hosted language models to convert user goals into structured, goal-specific tasks.
- **Web Research:** Uses DDGS to search the web and collect relevant search-result snippets and source links.
- **AI Research Summarisation:** Uses Groq to generate structured research reports from available search results.
- **Search Fallback:** Retries unsuccessful searches and attempts a shorter query.
- **Workflow History:** Stores workflow records using SQLite.
- **Human-in-the-Loop Review:** Flags selected sensitive-action requests and records approval or rejection decisions.
- **Interactive Dashboard:** Provides workflow generation, research, history, and safety-review functionality.

> **Important:** AgentFlow AI is a planning and research prototype. It does not independently execute external actions such as sending emails, making payments, deleting files, publishing content, or booking services.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| AI Inference | Groq API |
| AI Model | openai/gpt-oss-120b |
| Web Search | DDGS |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript |
| Validation | Pydantic |
| Configuration | python-dotenv |
| Server | Uvicorn |
| Deployment | Vercel and Render |

## 3. Project Structure

```text
AgentFlow-AI/
├── app.py
├── research_agent.py
├── requirements.txt
├── README.md
├── .gitignore
├── docs/
└── screenshots/
```

The documentation and screenshots folders can contain the project's supporting materials.

## 4. How It Works

1. The user enters a natural-language goal.
2. The FastAPI application sends the goal to Groq.
3. The AI generates an ordered workflow containing relevant tasks.
4. A safety keyword check identifies selected sensitive requests.
5. The user can review and approve or reject a proposed plan.
6. Workflow records and review decisions are stored in SQLite.
7. For research requests, DDGS searches the web and returns result snippets.
8. Groq summarises the available research results into a structured report.
9. The dashboard displays the report and source links.

## 5. Architecture

```mermaid
flowchart TD
    U[User] --> UI[Web Dashboard]
    UI --> API[FastAPI Application]

    API --> PL[Workflow Planner]
    PL <--> G1[Groq API]
    PL --> SAFE[Safety Keyword Check]
    SAFE --> REVIEW[Human Review]
    REVIEW --> DB[(SQLite History)]

    UI --> RA[Research Agent]
    RA --> SEARCH[DDGS Web Search]
    SEARCH --> RA
    RA <--> G2[Groq Summarisation]
    RA --> UI

    DB --> API
    API --> UI
```

## 6. Local Installation and Setup

### Requirements

- Python 3.12 recommended
- Internet connection
- Groq API key

### Step 1: Clone the repository

```bash
git clone https://github.com/mayanksingh232005-alt/AgentFlow-AI.git
cd AgentFlow-AI
```

### Step 2: Create a virtual environment

Windows:

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate
```

### Step 3: Install dependencies

```bash
py -3.12 -m pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
```

Never commit your `.env` file or expose API keys publicly.

### Step 5: Start the application

```bash
py -3.12 -m uvicorn app:app --reload
```

Open:

http://127.0.0.1:8000

API documentation:

http://127.0.0.1:8000/docs

## 7. API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Dashboard |
| POST | `/api/run` | Generate a workflow |
| POST | `/api/research` | Generate a research report |
| GET | `/api/history` | Retrieve workflow history |
| POST | `/api/runs/{run_id}/approval` | Record approval or rejection |
| GET | `/health` | Health check |

## 8. Deployment

AgentFlow AI has been deployed using:

- **Vercel:** Public application deployment.
- **Render:** Separate FastAPI backend deployment.
- **Groq:** Cloud-based AI inference.

Deployment-specific environment variables must be configured securely in the respective hosting platforms.

The Vercel deployment uses temporary `/tmp` storage for SQLite. Its history is not guaranteed to survive instance restarts. Persistent storage configuration is required for reliable long-term history.

## 9. Research Limitations

- Search results depend on DDGS availability.
- Reports are generated from search-result snippets rather than complete extraction of every linked webpage.
- Source quality and coverage can vary.
- Important information should be verified using the original sources.
- AI inference and web search require internet connectivity.

## 10. Safety and Scope

AgentFlow AI is a workflow planning and research prototype, not a fully autonomous execution system.

- AI-generated tasks are proposed plans.
- Selected sensitive actions trigger human review.
- Approval records the user's decision only.
- No external action is executed by the current prototype.

## 11. Future Scope

- Add additional search providers.
- Improve source verification and webpage extraction.
- Expand automated testing and error handling.
- Add external integrations with explicit permissions and safeguards.
- Introduce reliable persistent database storage.

## 12. License

No open-source license has been selected yet. A license can be added before public distribution.

---

**Developed as an academic AI project — AgentFlow AI.**
