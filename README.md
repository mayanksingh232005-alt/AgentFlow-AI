# AgentFlow AI

**AgentFlow AI** is a lightweight AI-assisted workflow planning and
web-research prototype. It helps a user turn a natural-language goal
into an organised sequence of tasks, review the proposed plan, and
generate a research report from web search results.

> **Prototype boundary:** AgentFlow AI proposes and records plans. It
> does not actually send emails, make payments, delete files, publish
> content, book services, or perform other external actions.

## Features

-   **AI workflow planning:** Uses Groq-hosted language models to
    convert a goal into a structured plan of tasks.
-   **Web research:** Searches the web with DDGS, collects result
    snippets and source links, and asks a Groq model to prepare a
    structured report.
-   **Search fallback:** Retries failed searches and tries a shorter
    version of the user's query.
-   **Run history:** Stores workflow records in SQLite so history can
    remain available after the server restarts.
-   **Human-in-the-loop review:** Flags goals containing selected
    sensitive-action keywords and provides an approval/rejection review
    flow.
-   **Dashboard:** A browser-based interface for creating workflows,
    running research, viewing history, and reviewing safety information.

## Technology stack

  Area                  Technology
  --------------------- -----------------------
  Backend API           Python, FastAPI
  AI inference          Groq API
  Web search            DDGS
  Database              SQLite
  Frontend              HTML, CSS, JavaScript
  Data validation       Pydantic
  Local configuration   python-dotenv
  ASGI server           Uvicorn

## Project structure

A simplified view of the project files:

``` text
AgentFlow-AI/
├── app.py                 # FastAPI application and dashboard
├── research_agent.py     # Web search and AI research summarisation
├── requirements.txt      # Python dependencies
├── .env                  # Local secrets and model configuration (not committed)
├── .gitignore
└── agentflow.db          # SQLite database created by the application
```

The exact files may vary slightly depending on the current project
version.

## Requirements

-   Windows, macOS, or Linux
-   Python 3.12 recommended for this project
-   Internet connection
-   Groq API key

## Setup

### 1. Clone or download the repository

``` bash
git clone https://github.com/mayanksingh232005-alt/PromptWars-x-Agent-X-2.0.git
cd PromptWars-x-Agent-X-2.0
```

If you downloaded the ZIP, open a terminal in the extracted project
folder instead.

### 2. Create a virtual environment (recommended)

Windows:

``` cmd
py -3.12 -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

``` cmd
py -3.12 -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a file named `.env` in the project root:

``` env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
```

Replace the placeholder with your own Groq API key. Keep `.env` private
and never commit it to GitHub. If a key has ever been exposed, revoke it
and create a new one.

### 5. Start the application

``` cmd
py -3.12 -m uvicorn app:app --reload
```

Open the local dashboard:

``` text
http://127.0.0.1:8000
```

To stop the server, press `Ctrl + C` in the terminal.

## How it works

1.  The user enters a goal in the dashboard.
2.  The FastAPI backend sends the goal to the Groq model.
3.  The model returns a structured workflow plan.
4.  AgentFlow checks the goal for selected sensitive-action keywords and
    flags it for human review when needed.
5.  Workflow information and review decisions are retained in the
    application's SQLite history.
6.  For a research request, the Research Agent searches for web results,
    retries and tries a shorter query if needed, then sends available
    snippets to Groq for summarisation.
7.  The dashboard displays the report and the source links returned by
    the search provider.

## Architecture diagram

``` mermaid
flowchart TD
    U[User] --> UI[Web Dashboard<br/>HTML, CSS, JavaScript]
    UI --> API[FastAPI Backend]

    API --> PL[Workflow Planner]
    PL --> G1[Groq API]
    G1 --> PL
    PL --> SAFE[Safety Keyword Check]
    SAFE --> REVIEW[Human Review<br/>Approve / Reject Plan]
    REVIEW --> DB[(SQLite Run History)]
    SAFE --> DB
    DB --> API
    API --> UI

    UI --> RA[Research Agent]
    RA --> SEARCH[DDGS Web Search]
    SEARCH --> RA
    RA --> G2[Groq API<br/>Report Summarisation]
    G2 --> RA
    RA --> UI
```

## Research limitations

-   Search results depend on the availability and behaviour of the DDGS
    search service. Retries and a shorter-query fallback improve
    resilience but cannot guarantee results for every query.
-   Research reports are generated from search-result snippets, not a
    complete extraction and verification of every linked webpage.
-   Source quality and coverage may vary. Users should open and verify
    important sources before relying on the report.
-   Groq inference and web search require an internet connection and
    valid service availability.

## Safety and scope

The current project is a planning and research prototype, not a fully
autonomous agent that operates external services.

-   Workflow steps are proposed and displayed as planned tasks.
-   Sensitive-action keywords can trigger a human-review requirement.
-   Approving or rejecting a plan records the user's decision; it does
    not itself execute the proposed external action.
-   No email, payment, file deletion, publishing, booking, or transfer
    is performed by the current prototype.

## Future improvements

-   Add a second web-search provider as a fallback.
-   Improve source verification and retrieve full webpage content where
    permitted.
-   Add more detailed test coverage and structured error reporting.
-   Connect external tools only with explicit permissions, safeguards,
    and a separate confirmation step.

## License

Add the license selected for your project before public distribution.


---

## Project Documentation

Explore the technical documentation and implementation details of AgentFlow AI.

- [Project Report (PDF)](./AgentFlow%20AI%20Project%20Report.pdf)
- [System Architecture](./AgentFlow_Architecture.md)

## Live Demo

[Try AgentFlow AI](https://prompt-wars-x-agent-x-2-0-nu.vercel.app/)

## Source Code

[View GitHub Repository](https://github.com/mayanksingh232005-alt/PromptWars-x-Agent-X-2.0)

