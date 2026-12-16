# AgentFlow AI --- System Architecture

This document describes the high-level architecture of the AgentFlow AI
prototype.

## Architecture diagram

``` mermaid
flowchart TD
    USER["User"] --> DASH["Web Dashboard<br/>HTML · CSS · JavaScript"]
    DASH --> API["FastAPI Backend"]

    API --> PLANNER["Workflow Planner"]
    PLANNER <--> GROQ1["Groq API<br/>Task generation"]
    PLANNER --> SAFETY["Sensitive-keyword safety check"]
    SAFETY --> REVIEW["Human review<br/>Approve / Reject plan"]
    REVIEW --> DB[("SQLite<br/>Workflow history")]
    DB --> API
    API --> DASH

    DASH --> RESEARCH["Research Agent"]
    RESEARCH --> SEARCH["DDGS Web Search"]
    SEARCH --> RESEARCH
    RESEARCH <--> GROQ2["Groq API<br/>Research summarisation"]
    RESEARCH --> DASH
```

## Component responsibilities

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  User                                Enters a goal or research request
                                      and reviews the output.

  Web Dashboard                       Provides the browser interface and
                                      displays plans, reports, source
                                      links, and history.

  FastAPI Backend                     Receives dashboard requests and
                                      coordinates the application logic.

  Workflow Planner                    Sends the user's goal to Groq and
                                      converts the structured response
                                      into proposed tasks.

  Safety Check                        Flags selected sensitive-action
                                      keywords for human review.

  Human Review                        Records the user's approval or
                                      rejection of the proposed plan.

  SQLite                              Persists workflow history and
                                      review decisions.

  Research Agent                      Coordinates web search and research
                                      summarisation.

  DDGS                                Retrieves web search-result
                                      snippets and source links.

  Groq API                            Powers workflow generation and
                                      research-report summarisation.
  -----------------------------------------------------------------------

## Important execution boundary

AgentFlow AI is a workflow-planning and research prototype. The planner
proposes tasks; it does not execute external actions. The
approval/rejection flow records a human decision about the proposed
plan. It does not send emails, make payments, delete files, publish
content, book services, or perform other external actions.

## Research limitation

The research report is based on search-result snippets returned by DDGS,
not full extraction and verification of every linked webpage. Search
availability can vary, even with retry and shorter-query fallback logic.
