import os
import json
import httpx
import re
import uuid
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from groq import Groq
from research_agent import research_web, summarize_research

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

app = FastAPI(
    title="AgentFlow AI",
    description="Agentic Workflow Automation with Human Approval",
    version="2.0.0"
)


# Persistent workflow history (SQLite)
BASE_DIR = Path(__file__).resolve().parent

if os.getenv("VERCEL"):
    DB_PATH = Path("/tmp/agentflow.db")
else:
    DB_PATH = BASE_DIR / "agentflow.db"

MAX_RUNS = 100



def get_db_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    """Create the workflow history table if it does not already exist."""
    with get_db_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS workflow_runs (
                run_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                goal TEXT NOT NULL,
                run_data TEXT NOT NULL
            )
        """)
        connection.execute("""
            DELETE FROM workflow_runs
            WHERE run_id NOT IN (
                SELECT run_id FROM workflow_runs
                ORDER BY created_at DESC LIMIT ?
            )
        """, (MAX_RUNS,))


def save_run(run):
    """Save one generated workflow and keep only the latest MAX_RUNS records."""
    with get_db_connection() as connection:
        connection.execute(
            """INSERT INTO workflow_runs (run_id, created_at, goal, run_data)
               VALUES (?, ?, ?, ?)""",
            (
                run["run_id"],
                run["created_at"],
                run["goal"],
                json.dumps(run, ensure_ascii=False)
            )
        )
        connection.execute("""
            DELETE FROM workflow_runs
            WHERE run_id NOT IN (
                SELECT run_id FROM workflow_runs
                ORDER BY created_at DESC LIMIT ?
            )
        """, (MAX_RUNS,))


def fetch_runs():
    """Return saved workflow records, newest first."""
    with get_db_connection() as connection:
        rows = connection.execute(
            "SELECT run_data FROM workflow_runs ORDER BY created_at DESC LIMIT ?",
            (MAX_RUNS,)
        ).fetchall()
    return [json.loads(row["run_data"]) for row in rows]


def update_saved_run(run):
    """Persist an updated workflow record, such as an approval decision."""
    with get_db_connection() as connection:
        cursor = connection.execute(
            "UPDATE workflow_runs SET run_data = ? WHERE run_id = ?",
            (json.dumps(run, ensure_ascii=False), run["run_id"])
        )
        return cursor.rowcount > 0


init_db()

SENSITIVE_KEYWORDS = [
    "send", "delete", "purchase", "pay", "payment",
    "publish", "transfer", "submit", "book"
]


class GoalRequest(BaseModel):
    goal: str = Field(min_length=3, max_length=1000)


class ApprovalRequest(BaseModel):
    action: str = Field(pattern="^(approved|rejected)$")


def plan_goal(goal: str):
    """Generate a goal-specific workflow using Groq. Planning only; no tools execute."""
    if groq_client is None:
        raise HTTPException(
            status_code=503,
            detail="Groq API key is missing. Add GROQ_API_KEY to your local .env file."
        )

    system_prompt = """
You are AgentFlow AI's workflow planning engine.
Turn the user's goal into a practical, ordered workflow.
Return ONLY a JSON object:
{
  "summary": "Concise description of the proposed workflow",
  "tasks": [
    {"title": "Short action-oriented title",
     "description": "Specific description of the task"}
  ]
}
Rules:
- Create 4 to 7 meaningful steps in logical order.
- Make tasks specific to the user's actual goal.
- Include research, drafting, analysis, validation, or review only when relevant.
- Never claim that an external action has already happened.
- For sending, deleting, purchasing, publishing, booking, submitting or transferring,
  include preparation and human review; do not perform the action.
- Do not return markdown fences or text outside JSON.
"""

    try:
        response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": goal}
            ],
            temperature=0.2,
            max_completion_tokens=1400,
            response_format={"type": "json_object"}
        )

        data = json.loads(response.choices[0].message.content)
        summary = data.get("summary")
        raw_tasks = data.get("tasks")

        if not isinstance(summary, str) or not summary.strip():
            raise ValueError("Missing workflow summary.")
        if not isinstance(raw_tasks, list) or not 1 <= len(raw_tasks) <= 10:
            raise ValueError("Invalid task list.")

        tasks = []
        for item in raw_tasks:
            if not isinstance(item, dict):
                continue
            title = item.get("title")
            description = item.get("description")
            if not isinstance(title, str) or not title.strip():
                continue
            if not isinstance(description, str) or not description.strip():
                continue
            tasks.append({
                "id": len(tasks) + 1,
                "title": title.strip()[:120],
                "description": description.strip()[:600],
                "status": "planned"
            })

        if not tasks:
            raise ValueError("No valid tasks returned.")

        return {"summary": summary.strip()[:1000], "plan": tasks}

    except HTTPException:
        raise
    except Exception as exc:
        print(f"Groq planning error: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=502,
            detail="AI workflow generation failed. Please try again in a moment."
        )


def execute_plan(goal: str, plan: list):
    """Record proposed tasks only. No external actions are executed."""
    words = set(re.findall(r"[a-z]+", goal.lower()))
    approval_required = bool(words.intersection(SENSITIVE_KEYWORDS))

    logs = [
        {
            "step": task["title"],
            "status": "planned",
            "message": task["description"]
        }
        for task in plan
    ]

    return {
        "summary": "AI generated a workflow plan. No external actions were executed.",
        "approval_required": approval_required,
        "execution_log": logs,
        "safety_note": (
            "This goal may involve a sensitive or external action. Human review "
            "and approval are required before any such action is attempted."
            if approval_required
            else "This is a proposed plan only. No external actions were performed."
        )
    }


@app.get("/", response_class=HTMLResponse)
def home():
    return r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#080d19">

<title>AgentFlow AI — Workflow Studio</title>

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap" rel="stylesheet">

<style>
:root{
--bg:#080d19;
--panel:#101a2b;
--line:rgba(151,174,211,.14);
--text:#edf4ff;
--muted:#91a2bd;
--blue:#7895ff;
--cyan:#51d5e5;
--green:#55d6a0;
--amber:#f4bd67
}

*{box-sizing:border-box}

body{
margin:0;
background:radial-gradient(ellipse at 70% -10%,rgba(72,110,220,.2),transparent 38%),var(--bg);
color:var(--text);
font-family:"DM Sans",sans-serif;
min-height:100vh
}

button,textarea{font:inherit}

.app{
display:flex;
min-height:100vh
}

.sidebar{
width:245px;
position:fixed;
inset:0 auto 0 0;
background:#0a1220;
border-right:1px solid var(--line);
padding:25px 17px;
display:flex;
flex-direction:column
}

.brand{
display:flex;
align-items:center;
gap:11px;
padding:2px 8px 36px
}

.logo{
height:38px;
width:38px;
border-radius:12px;
background:linear-gradient(135deg,#829aff,#4bd2df);
display:grid;
place-items:center;
color:#071321;
font-size:21px;
font-weight:700;
box-shadow:0 8px 25px #527cff44
}

.brand b{font:700 17px "Space Grotesk"}
.brand span{color:var(--cyan)}

.nav-label{
font-size:10px;
letter-spacing:1.7px;
color:#60718d;
padding:10px 12px;
text-transform:uppercase
}

.nav{display:grid;gap:6px}

.nav button{
border:1px solid transparent;
background:none;
color:#91a1ba;
text-align:left;
padding:12px;
border-radius:10px;
display:flex;
gap:12px;
align-items:center;
font-size:13px
}

.nav button:hover,
.nav button.active{
background:#718cff19;
border-color:#718cff30;
color:#edf4ff
}

.nav button.active i{color:var(--cyan)}
.nav i{font-style:normal;width:18px;text-align:center;font-size:16px}

.side-bottom{
margin-top:auto;
border:1px solid var(--line);
background:#111d30;
border-radius:12px;
padding:14px;
font-size:12px
}

.online{color:#a5f0ce;font-weight:700}

.online:before{
content:"";
display:inline-block;
width:7px;
height:7px;
background:var(--green);
border-radius:50%;
margin-right:8px;
box-shadow:0 0 10px var(--green)
}

.side-bottom p{
font-size:10px;
line-height:1.6;
color:var(--muted);
margin:8px 0 0
}

main{
margin-left:245px;
width:calc(100% - 245px);
padding:0 42px 40px
}

.top{
height:72px;
border-bottom:1px solid var(--line);
display:flex;
align-items:center;
justify-content:space-between;
color:var(--muted);
font-size:12px
}

.top strong{color:var(--text)}

.pill{
border:1px solid #55d6a033;
color:#a5f0ce;
background:#55d6a010;
padding:7px 11px;
border-radius:30px;
font-size:10px
}

.content{max-width:1180px;margin:auto}

.hero{padding:42px 0 25px}

.eyebrow{
font-size:10px;
letter-spacing:2px;
color:var(--cyan);
font-weight:700
}

h1,h2,h3{font-family:"Space Grotesk"}

h1{
font-size:clamp(31px,4vw,44px);
letter-spacing:-1.6px;
line-height:1.12;
margin:12px 0 9px
}

.gradient{
background:linear-gradient(90deg,#f2f6ff,#a6baff 60%,#5ad9e5);
color:transparent;
background-clip:text
}

.hero p{
color:var(--muted);
font-size:13px;
line-height:1.7;
max-width:620px;
margin:0
}

.stats{
display:grid;
grid-template-columns:repeat(3,1fr);
gap:13px;
margin-bottom:18px
}

.stat,.panel{
background:linear-gradient(145deg,#121f33,#0d1728);
border:1px solid var(--line);
border-radius:15px
}

.stat{padding:15px 18px}

.stat label{font-size:10px;color:var(--muted)}

.stat b{
display:block;
font:600 24px "Space Grotesk";
margin-top:7px
}

.stat small{color:#7486a1;font-size:10px}

.layout{
display:grid;
grid-template-columns:minmax(0,1.55fr) minmax(250px,.8fr);
gap:15px;
align-items:start
}

.panel-head{
padding:18px 20px 0;
display:flex;
justify-content:space-between;
align-items:center
}

.panel-head b{font:600 15px "Space Grotesk"}

.sub{
font-size:10px;
color:var(--muted);
margin-top:5px
}

.panel-body{padding:18px 20px 20px}

.fieldrow{
display:flex;
justify-content:space-between;
margin-bottom:9px
}

.fieldrow label{font-size:11px;font-weight:700}
.fieldrow span{font-size:10px;color:#7385a1}

textarea{
width:100%;
height:125px;
resize:vertical;
background:#091322;
border:1px solid #2a3e60;
border-radius:12px;
padding:15px;
color:var(--text);
font-size:13px;
line-height:1.7;
outline:none
}

textarea:focus{
border-color:var(--blue);
box-shadow:0 0 0 3px #7895ff1b
}

textarea::placeholder{color:#60718d}

.actionrow{
display:flex;
justify-content:space-between;
align-items:center;
gap:12px;
margin-top:10px
}

.tip{font-size:10px;color:#71839e}

.primary{
border:0;
border-radius:10px;
padding:12px 17px;
background:linear-gradient(110deg,#8ba3ff,#55d5e2);
color:#071321;
font-size:11px;
font-weight:700;
box-shadow:0 8px 22px #5b9aff30
}

.primary:hover{transform:translateY(-1px)}
.primary:disabled{opacity:.6}
.secondary{
 border:1px solid #51d5e577;
 border-radius:10px;
 padding:12px 17px;
 background:#51d5e510;
 color:#bceff4;
 font-size:11px;
 font-weight:700
}
.secondary:hover{background:#51d5e51c}
.secondary:disabled{opacity:.6}
.research-output{
 display:none;
 margin-top:15px;
 padding:16px 18px;
 border:1px solid #51d5e544;
 border-radius:12px;
 background:#08132288
}
.research-output h3{font-size:14px;margin:0 0 10px}
.research-report{
 white-space:pre-wrap;
 color:#c3d0e4;
 font-size:11px;
 line-height:1.8
}
.research-sources{margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}
.research-sources a{display:block;color:#9eb4ff;font-size:10px;line-height:1.6;margin:6px 0;overflow-wrap:anywhere}

.examples{
display:flex;
gap:7px;
flex-wrap:wrap;
margin-top:15px
}

.example{
background:#ffffff06;
border:1px solid var(--line);
border-radius:30px;
padding:7px 10px;
color:#a9bad3;
font-size:10px
}

.example:hover{
border-color:#51d5e577;
color:white
}

.stack{display:grid;gap:14px}

.info{padding:17px 18px}

.info h3{
font-size:13px;
margin:0 0 15px
}

.feature{
display:flex;
gap:10px;
margin:13px 0
}

.ico{
width:30px;
height:30px;
flex:0 0 30px;
border-radius:9px;
background:#7895ff1d;
color:#a9bcff;
display:grid;
place-items:center
}

.feature b{
display:block;
font-size:11px;
margin:2px 0 4px
}

.feature span{
display:block;
color:var(--muted);
font-size:10px;
line-height:1.5
}

.safety{border-color:#f4bd6738}
.safety .ico{background:#f4bd6718;color:var(--amber)}

.results{
display:none;
margin-top:17px;
overflow:hidden;
animation:up .3s ease
}

@keyframes up{
from{opacity:0;transform:translateY(8px)}
to{opacity:1;transform:translateY(0)}
}

.result-head{
padding:16px 18px;
border-bottom:1px solid var(--line);
display:flex;
justify-content:space-between;
gap:12px
}

.result-head b{font:600 14px "Space Grotesk"}

.meta{
font-size:9px;
color:var(--muted);
margin-top:5px;
word-break:break-all
}

.badge{
font-size:9px;
color:var(--green);
background:#55d6a015;
border-radius:30px;
padding:6px 9px;
height:max-content
}

.badge.warn{
color:var(--amber);
background:#f4bd6718
}

.result-body{padding:16px 18px}

.summary{
font-size:11px;
color:#c3d0e4;
line-height:1.7;
margin:0 0 13px
}

.steps{display:grid;gap:9px}

.step{
display:grid;
grid-template-columns:27px 1fr auto;
gap:10px;
padding:11px;
border:1px solid var(--line);
border-radius:10px;
background:#08132288
}

.num{
height:26px;
width:26px;
border-radius:8px;
background:#7895ff20;
color:#aec0ff;
display:grid;
place-items:center;
font-size:10px
}

.step b{
font-size:11px;
display:block;
margin:2px 0 4px
}

.step p{
font-size:10px;
color:var(--muted);
line-height:1.5;
margin:0
}

.state{
font-size:9px;
color:var(--green);
padding-top:4px;
white-space:nowrap
}

.state.wait{color:var(--amber)}

.approval{
display:none;
margin-top:12px;
padding:12px;
border:1px solid #f4bd6740;
background:#f4bd670d;
color:#f5d69e;
border-radius:10px;
font-size:10px;
line-height:1.6
}
.approval-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.approval-actions button{cursor:pointer}
.approval-status{margin-top:8px;font-weight:700}

.logs{
margin-top:14px;
border:1px solid var(--line);
border-radius:10px;
overflow:hidden
}

.loghead{
padding:10px 12px;
font-size:10px;
font-weight:700;
background:#ffffff06
}

.log{
padding:10px 12px;
border-top:1px solid var(--line);
display:flex;
justify-content:space-between;
gap:10px;
font-size:10px;
color:var(--muted)
}

.log strong{color:#dce7f7;font-weight:600}

.view{display:none}

.sectiontitle{
display:flex;
justify-content:space-between;
align-items:center;
margin:24px 0 12px
}

.sectiontitle h2{font-size:16px}

.historyitem{
padding:13px;
border:1px solid var(--line);
border-radius:10px;
margin-bottom:9px;
background:#08132288
}

.historyitem b{
font-size:11px;
display:block;
overflow:hidden;
text-overflow:ellipsis;
white-space:nowrap
}

.historyitem span{
font-size:10px;
color:var(--muted);
display:block;
margin-top:5px
}

.empty{font-size:11px;color:var(--muted);padding:12px}

footer{
border-top:1px solid var(--line);
margin-top:28px;
padding-top:16px;
color:#657894;
font-size:9px;
display:flex;
justify-content:space-between
}

.toast{
display:none;
position:fixed;
bottom:20px;
right:20px;
padding:12px 16px;
border:1px solid var(--line);
background:#182940;
border-radius:10px;
font-size:11px;
z-index:10
}

@media(max-width:950px){
main{padding:0 23px 35px}
.sidebar{width:205px}
main{margin-left:205px;width:calc(100% - 205px)}
.layout{grid-template-columns:1fr}
.stack{grid-template-columns:1fr 1fr}
}

@media(max-width:650px){
.sidebar{width:62px;padding:18px 7px}
.brand{padding:0 4px 25px}
.brand b,.nav-label,.nav button span:last-child,.side-bottom{display:none}
.nav button{justify-content:center;padding:12px 7px}
.nav i{width:auto}
main{margin-left:62px;width:calc(100% - 62px);padding:0 13px 30px}
.hero{padding-top:29px}
.stats{gap:7px}
.stat{padding:12px 9px}
.stat b{font-size:18px}
.stat label{font-size:9px}
.stack{grid-template-columns:1fr}
.actionrow{align-items:stretch;flex-direction:column}
.primary{width:100%}
footer{gap:8px;flex-direction:column}
.step{grid-template-columns:25px 1fr}
.state{grid-column:2}
}
</style>
</head>
<body>
<div class="app">

<aside class="sidebar">
 <div class="brand">
  <div class="logo">✳</div>
  <b>AgentFlow <span>AI</span></b>
 </div>

 <div class="nav-label">Workspace</div>

 <nav class="nav">
  <button class="active" data-view="dashboard"
   onclick="switchView('dashboard',this)">
   <i>⌂</i><span>Dashboard</span>
  </button>

  <button data-view="workflows"
   onclick="switchView('workflows',this)">
   <i>⌘</i><span>Workflows</span>
  </button>

  <button data-view="history"
   onclick="switchView('history',this)">
   <i>◷</i><span>Run history</span>
  </button>
 </nav>

 <div class="nav-label" style="margin-top:22px">Project</div>

 <nav class="nav">
  <button onclick="document.getElementById('safety').scrollIntoView({behavior:'smooth'})">
   <i>◇</i><span>Safety & control</span>
  </button>
  <button onclick="toast('AgentFlow AI · Prototype v2.0')">
   <i>ⓘ</i><span>About</span>
  </button>
 </nav>

 <div class="side-bottom">
  <div class="online">System operational</div>
  <p>AI planner and web research · Groq-powered.</p>
 </div>
</aside>

<main>
<header class="top">
 <span>Workspace / <strong id="crumb">Dashboard</strong></span>
 <span class="pill">● AI planner online</span>
</header>

<div class="content">

<section class="hero">
 <div class="eyebrow">PS01 · AGENTIC WORKFLOW AUTOMATION</div>

 <h1>
  <span class="gradient">Turn your ideas</span><br>
  into organised workflows.
 </h1>

 <p>
  Describe what you want to accomplish.
  AgentFlow AI breaks your goal into clear steps,
  shows the plan and flags actions that need human attention.
 </p>
</section>

<section class="stats">
 <div class="stat">
  <label>Total workflow runs</label>
  <b id="totalRuns">—</b>
  <small>Recorded in this session</small>
 </div>

 <div class="stat">
  <label>Planning engine</label>
  <b style="font-size:19px">Ready</b>
  <small>Groq-powered dynamic planning</small>
 </div>

 <div class="stat">
  <label>Safety layer</label>
  <b style="font-size:19px;color:var(--green)">Enabled</b>
  <small>Sensitive-action flagging</small>
 </div>
</section>

<section id="dashboardView" class="layout">

 <div>
  <div class="panel">

   <div class="panel-head">
    <div>
     <b>Create a new workflow</b>
     <div class="sub">Start with a goal. We'll organise the steps.</div>
    </div>
    <span class="pill">✧ Planner</span>
   </div>

   <div class="panel-body">

    <div class="fieldrow">
     <label for="goal">YOUR GOAL</label>
     <span>Natural language · 3–1000 characters</span>
    </div>

    <textarea id="goal" maxlength="1000"
     placeholder="Example: Research three AI project management tools and prepare a comparison report..."></textarea>

    <div class="actionrow">
     <span class="tip">↳ Be clear about the outcome you want.</span>

     <div style="display:flex;gap:8px;flex-wrap:wrap">
      <button class="secondary" id="researchButton"
       onclick="runResearch()">
       Research this goal ↗
      </button>
      <button class="primary" id="runButton"
       onclick="runWorkflow()">
       Generate workflow →
      </button>
     </div>
    </div>

    <div class="examples">
     <button class="example"
      onclick="example('Research three AI project management tools and compare their features')">
      ⌕ Research & compare
     </button>

     <button class="example"
      onclick="example('Draft an email inviting sponsors to our college event')">
      ✉ Draft communication
     </button>

     <button class="example"
      onclick="example('Prepare a project report with an outline and summary')">
      ▤ Prepare a report
     </button>
    </div>

    <div class="panel results" id="results">

     <div class="result-head">
      <div>
       <b>Workflow overview</b>
       <div class="meta" id="runMeta"></div>
      </div>
      <span class="badge" id="runBadge">AI plan generated</span>
     </div>

     <div class="result-body">

      <p class="summary" id="summary"></p>

      <div class="steps" id="steps"></div>

      <div class="approval" id="approval"></div>

      <div class="logs">
       <div class="loghead">EXECUTION ACTIVITY</div>
       <div id="logs"></div>
      </div>

     </div>
    </div>

    <div class="research-output" id="researchOutput">
     <h3>AI research report</h3>
     <div class="research-report" id="researchReport"></div>
     <div class="research-sources" id="researchSources"></div>
    </div>

   </div>
  </div>
 </div>

 <div class="stack">

  <div class="panel info">
   <h3>How AgentFlow works</h3>

   <div class="feature">
    <div class="ico">⌕</div>
    <div>
     <b>01 · Understand</b>
     <span>Groq AI interprets your goal and requirements.</span>
    </div>
   </div>

   <div class="feature">
    <div class="ico">⌘</div>
    <div>
     <b>02 · Plan</b>
     <span>The AI creates a goal-specific sequence of tasks.</span>
    </div>
   </div>

   <div class="feature">
    <div class="ico">◷</div>
    <div>
     <b>03 · Track</b>
     <span>Review the proposed tasks and planning activity.</span>
    </div>
   </div>
  </div>

  <div class="panel info safety" id="safety">
   <h3>Human-in-the-loop control</h3>

   <div class="feature">
    <div class="ico">◇</div>
    <div>
     <b>People stay in control</b>
     <span>Sensitive requests are flagged for human approval.</span>
    </div>
   </div>

   <div class="feature">
    <div class="ico">✓</div>
    <div>
     <b>Transparent by design</b>
     <span>AI planning is enabled. External actions still require separate tools and approval.</span>
    </div>
   </div>
  </div>

 </div>
</section>

<section id="historyView" class="view">
 <div class="sectiontitle">
  <h2>Recent workflow runs</h2>
  <button class="example" onclick="loadHistory()">↻ Refresh</button>
 </div>

 <div class="panel">
  <div class="panel-body" id="historyList">
   <div class="empty">Loading history...</div>
  </div>
 </div>
</section>

<section id="workflowsView" class="view">

 <div class="sectiontitle">
  <h2>Workflow categories</h2>
  <span class="sub">AI-generated workflow planning</span>
 </div>

 <div class="stats" style="grid-template-columns:repeat(2,1fr)">

  <div class="panel info">
   <h3>⌕ Research & analysis</h3>
   <div class="sub">Research, compare, find and analyse requests.</div>
  </div>

  <div class="panel info">
   <h3>✉ Communication</h3>
   <div class="sub">Email, message, reply and draft requests.</div>
  </div>

  <div class="panel info">
   <h3>▤ Reports & documents</h3>
   <div class="sub">Report, document, summary and writing requests.</div>
  </div>

  <div class="panel info">
   <h3>⌘ General workflows</h3>
   <div class="sub">Other goals receive a general task plan.</div>
  </div>

 </div>

 <div class="panel info">
  <h3>Prototype note</h3>
  <p class="sub">
   Workflow steps are generated dynamically by the AI planner.
   The planner proposes tasks. Research searches the web and summarizes result snippets; external actions are not executed.
  </p>
 </div>
</section>

<footer>
 <span>AGENTFLOW AI · WORKFLOW STUDIO</span>
 <span>Built for PS01 · Human oversight matters</span>
</footer>

</div>
</main>
</div>

<div class="toast" id="toast"></div>

<script>

function esc(v){
 return String(v).replace(/[&<>"']/g,c=>({
  "&":"&amp;",
  "<":"&lt;",
  ">":"&gt;",
  '"':"&quot;",
  "'":"&#39;"
 }[c]));
}

function example(v){
 document.getElementById("goal").value=v;
 document.getElementById("goal").focus();
}

// Render the model's Markdown as safe, readable HTML (without trusting model HTML).
function renderResearchMarkdown(markdown){
 const escText = value => String(value).replace(/[&<>"']/g, c => ({
  "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
 }[c]));
 const inline = value => escText(value)
  .replace(/\*\*(.+?)\*\*/g,"<strong>$1</strong>")
  .replace(/\*(.+?)\*/g,"<em>$1</em>")
  .replace(/`([^`]+)`/g,"<code>$1</code>");
 const lines=String(markdown||"").replace(/\r/g,"").split("\n");
 const out=[]; let i=0;
 while(i<lines.length){
  const line=lines[i].trim();
  if(!line){i++;continue;}
  if(/^---+$/.test(line)||/^\*\*\*+$/.test(line)){out.push("<hr>");i++;continue;}
  if(/^\|.*\|$/.test(line) && i+1<lines.length && /^\|?\s*:?-{3,}/.test(lines[i+1].trim())){
   const cells=row=>row.trim().replace(/^\|/,'').replace(/\|$/,'').split('|').map(x=>x.trim());
   const headers=cells(line); i+=2; let rows=[];
   while(i<lines.length && /^\|.*\|$/.test(lines[i].trim())){rows.push(cells(lines[i]));i++;}
   out.push('<div class="research-table-wrap"><table><thead><tr>'+headers.map(x=>'<th>'+inline(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+headers.map((_,j)=>'<td>'+inline(r[j]||'')+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>');
   continue;
  }
  let m=line.match(/^(#{1,3})\s+(.+)/);
  if(m){const level=m[1].length===1?2:3;out.push('<h'+level+'>'+inline(m[2])+'</h'+level+'>');i++;continue;}
  if(/^[-*]\s+/.test(line)||/^\d+[.)]\s+/.test(line)){
   const ordered=/^\d+[.)]\s+/.test(line); const tag=ordered?'ol':'ul';let items=[];
   while(i<lines.length && (ordered?/^\d+[.)]\s+/:/^[-*]\s+/).test(lines[i].trim())){items.push('<li>'+inline(lines[i].trim().replace(ordered?/^\d+[.)]\s+/:/^[-*]\s+/,''))+'</li>');i++;}
   out.push('<'+tag+'>'+items.join('')+'</'+tag+'>');continue;
  }
  let paragraph=[line];i++;
  while(i<lines.length && lines[i].trim() && !/^(#{1,3}\s|---+$|\*\*\*+$|[-*]\s+|\d+[.)]\s+|\|.*\|$)/.test(lines[i].trim())){paragraph.push(lines[i].trim());i++;}
  out.push('<p>'+inline(paragraph.join(' '))+'</p>');
 }
 return out.join('');
}

function toast(v){
 let t=document.getElementById("toast");
 t.textContent=v;
 t.style.display="block";
 clearTimeout(window.tt);
 window.tt=setTimeout(()=>t.style.display="none",2500);
}

function switchView(v,b){

 document.querySelectorAll(".nav button[data-view]")
 .forEach(x=>x.classList.toggle("active",x===b));

 document.getElementById("dashboardView").style.display=
 v==="dashboard"?"grid":"none";

 document.getElementById("historyView").style.display=
 v==="history"?"block":"none";

 document.getElementById("workflowsView").style.display=
 v==="workflows"?"block":"none";

 document.getElementById("crumb").textContent=
 v==="dashboard"?"Dashboard":
 v==="history"?"Run history":"Workflows";

 if(v==="history")loadHistory();
}

async function runResearch(){
 let goal=document.getElementById("goal").value.trim();
 let btn=document.getElementById("researchButton");
 let output=document.getElementById("researchOutput");

 if(goal.length<3){
  toast("Enter a research goal of at least 3 characters.");
  return;
 }

 btn.disabled=true;
 btn.textContent="Researching...";
 output.style.display="block";
 document.getElementById("researchReport").textContent=
  "Searching the web and analysing available search-result snippets...";
 document.getElementById("researchSources").innerHTML="";

 try{
  let r=await fetch("/api/research",{
   method:"POST",
   headers:{"Content-Type":"application/json"},
   body:JSON.stringify({goal})
  });
  let d=await r.json();
  if(!r.ok)throw new Error(d.detail||"Research request failed.");

  document.getElementById("researchReport").innerHTML=renderResearchMarkdown(d.report);
  let sources=d.sources||[];
  let validSources=sources.map(x=>{
   try{
    const parsed=new URL(String(x.url||""));
    if(!["http:","https:"].includes(parsed.protocol))return null;
    return {title:String(x.title||parsed.hostname),url:parsed.href,domain:parsed.hostname};
   }catch(_){return null;}
  }).filter(Boolean);
  document.getElementById("researchSources").innerHTML=
   "<b style='font-size:11px'>SOURCES ("+validSources.length+")</b>"+
   (validSources.length?'<div class="source-list">'+validSources.map(x=>
    `<div class="source-card"><div><b>${esc(x.title)}</b><span>${esc(x.domain)}</span></div><a href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">Open source ↗</a></div>`
   ).join("")+'</div>':'<p class="sub">No directly usable source links were returned. Try another search.</p>');
  toast("Research report generated.");
 }catch(e){
  document.getElementById("researchReport").textContent=e.message;
  toast("Research could not be completed.");
 }finally{
  btn.disabled=false;
  btn.textContent="Research this goal ↗";
 }
}

async function stats(){

 try{
  let r=await fetch("/api/history");
  let d=await r.json();

  document.getElementById("totalRuns").textContent=d.total_runs;

 }catch(e){
  document.getElementById("totalRuns").textContent="—";
 }
}

async function loadHistory(){

 let el=document.getElementById("historyList");

 el.innerHTML='<div class="empty">Loading history...</div>';

 try{

  let r=await fetch("/api/history");
  let d=await r.json();

  document.getElementById("totalRuns").textContent=d.total_runs;

  if(!d.runs.length){
   el.innerHTML='<div class="empty">No runs yet. Create your first workflow from Dashboard.</div>';
   return;
  }

  el.innerHTML=d.runs.slice().reverse().map(x=>`
   <div class="historyitem">
    <b>${esc(x.goal)}</b>
    <span>
     ${esc(new Date(x.created_at).toLocaleString())}
     · ${esc(x.run_id.slice(0,8))}
     · ${x.result.approval_status?"Plan "+x.result.approval_status:(x.result.approval_required?"Approval required":"AI plan generated")}
    </span>
   </div>
  `).join("");

 }catch(e){

  el.innerHTML='<div class="empty">Could not load history.</div>';
 }
}

async function submitApproval(runId, action){
 try{
  const response=await fetch(`/api/runs/${encodeURIComponent(runId)}/approval`,{
   method:"POST",
   headers:{"Content-Type":"application/json"},
   body:JSON.stringify({action})
  });
  const data=await response.json();
  if(!response.ok)throw new Error(data.detail||"Could not save approval decision.");

  const approvalBox=document.getElementById("approval");
  approvalBox.innerHTML=`<b>Decision saved:</b> ${esc(data.result.approval_status)}.<div class="approval-status">This records your review only. No external action was executed.</div>`;
  const badge=document.getElementById("runBadge");
  badge.textContent=action==="approved"?"Plan approved":"Plan rejected";
  badge.className="badge"+(action==="rejected"?" warn":"");
  toast(action==="approved"?"Plan approval saved.":"Plan rejection saved.");
  await stats();
 }catch(error){
  toast(error.message);
 }
}

async function runWorkflow(){

 let goal=document.getElementById("goal").value.trim();
 let btn=document.getElementById("runButton");
 let res=document.getElementById("results");

 if(goal.length<3){
  toast("Please enter at least 3 characters.");
  return;
 }

 btn.disabled=true;
 btn.textContent="Building workflow...";

 res.style.display="block";

 document.getElementById("summary").textContent=
 "Analysing your goal and preparing the workflow...";

 document.getElementById("steps").innerHTML="";
 document.getElementById("logs").innerHTML="";
 document.getElementById("approval").style.display="none";

 try{

  let r=await fetch("/api/run",{
   method:"POST",
   headers:{"Content-Type":"application/json"},
   body:JSON.stringify({goal})
  });

  let d=await r.json();

  if(!r.ok)throw new Error(d.detail||"Workflow request failed.");

  document.getElementById("runMeta").textContent=
   "Run "+d.run_id+" · "+new Date(d.created_at).toLocaleString();

  document.getElementById("summary").textContent=d.result.summary;

  let badge=document.getElementById("runBadge");

  badge.textContent=d.result.approval_required?
   "Approval required":"AI plan generated";

  badge.className="badge"+
   (d.result.approval_required?" warn":"");

  document.getElementById("steps").innerHTML=d.plan.map(t=>`
   <div class="step">
    <div class="num">${esc(t.id)}</div>
    <div>
     <b>${esc(t.title)}</b>
     <p>${esc(t.description)}</p>
    </div>
    <span class="state ${t.status==="awaiting_approval"?"wait":""}">
     ${esc(t.status.replace("_"," "))}
    </span>
   </div>
  `).join("");

  if(d.result.approval_required){

   let a=document.getElementById("approval");

   a.style.display="block";

   a.innerHTML=
    `<b>Human approval required.</b> This request may involve a sensitive action. Review the proposed plan, then choose an option below. No external action will be performed.
     <div class="approval-actions">
      <button class="secondary" onclick="submitApproval('${esc(d.run_id)}','approved')">Approve plan</button>
      <button class="example" onclick="submitApproval('${esc(d.run_id)}','rejected')">Reject plan</button>
     </div>`;
  }

  document.getElementById("logs").innerHTML=
   d.result.execution_log.map(x=>`
    <div class="log">
     <span>
      <strong>${esc(x.step)}</strong><br>
      ${esc(x.message)}
     </span>
     <span>${esc(x.status)}</span>
    </div>
   `).join("");

  await stats();

  toast("AI workflow plan generated.");

 }catch(e){

  document.getElementById("summary").textContent=e.message;
  toast("Could not generate workflow.");

 }finally{

  btn.disabled=false;
  btn.textContent="Generate workflow →";
 }
}

stats();

</script>
</body>
</html>
"""


@app.post("/api/run")
def run_workflow(request: GoalRequest):

    goal = request.goal.strip()

    if not goal:
        return {"error": "Goal cannot be empty"}

    ai_output = plan_goal(goal)
    plan = ai_output["plan"]
    result = execute_plan(goal, plan)
    result["summary"] = ai_output["summary"] + " No external actions were executed."

    run = {
        "run_id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "goal": goal,
        "plan": plan,
        "result": result
    }

    try:
        save_run(run)
    except sqlite3.Error as exc:
        print(f"Workflow history save error: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Workflow was generated but could not be saved to history."
        )

    return run


@app.post("/api/runs/{run_id}/approval")
def record_approval(run_id: str, request: ApprovalRequest):
    """Save a human review decision; this does not execute external actions."""
    saved_runs = fetch_runs()
    run = next((item for item in saved_runs if item["run_id"] == run_id), None)
    if run is None:
        raise HTTPException(status_code=404, detail="Workflow run was not found.")

    if not run.get("result", {}).get("approval_required"):
        raise HTTPException(status_code=400, detail="This workflow does not require approval.")

    run["result"]["approval_status"] = request.action
    run["result"]["approval_updated_at"] = datetime.now(timezone.utc).isoformat()
    run["result"]["approval_message"] = (
        "The plan was approved by the user. No external action was executed."
        if request.action == "approved"
        else "The plan was rejected by the user. No external action was executed."
    )

    try:
        if not update_saved_run(run):
            raise HTTPException(status_code=404, detail="Workflow run was not found.")
    except sqlite3.Error as exc:
        print(f"Approval save error: {type(exc).__name__}: {exc}")
        raise HTTPException(status_code=500, detail="Could not save approval decision.")

    return run


@app.post("/api/research")
def run_research(request: GoalRequest):
    """Search the web and summarize returned snippets; does not execute external actions."""
    query = request.goal.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Research query cannot be empty.")

    try:
        sources = research_web(query, max_results=5)
        if not sources:
            raise HTTPException(
                status_code=502,
                detail="Web search returned no results. Please try a different query."
            )

        report = summarize_research(query, sources)
        return {
            "query": query,
            "report": report,
            "sources": sources,
            "source_count": len(sources),
            "note": "The report is based on search-result snippets, not full webpage extraction."
        }
    except HTTPException:
        raise
    except Exception as exc:
        print(f"Research error: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=502,
            detail="Research failed. Check the search connection and Groq configuration, then try again."
        )


@app.get("/api/history")
def get_history():
    try:
        saved_runs = fetch_runs()
        return {
            "total_runs": len(saved_runs),
            "runs": saved_runs
        }
    except (sqlite3.Error, json.JSONDecodeError) as exc:
        print(f"Workflow history read error: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Could not load workflow history."
        )


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "AgentFlow AI",
        "version": "2.0.0"
    }

@app.get("/api/diagnose-groq")
async def diagnose_groq():
    if not GROQ_API_KEY:
        return {"status": "error", "reason": "GROQ_API_KEY is missing"}

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}"}
            )

        return {
            "status": "success" if response.status_code == 200 else "error",
            "http_status": response.status_code
        }

    except Exception as exc:
        return {
            "status": "error",
            "error_type": type(exc).__name__,
            "message": str(exc)[:300]
        }
