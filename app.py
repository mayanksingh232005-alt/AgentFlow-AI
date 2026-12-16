
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from datetime import datetime, timezone
import uuid

app = FastAPI(
    title="AgentFlow AI",
    description="Agentic Workflow Automation with Human Approval",
    version="2.0.0"
)

runs = []
MAX_RUNS = 100

SENSITIVE_KEYWORDS = [
    "send", "delete", "purchase", "pay",
    "payment", "publish", "transfer", "submit", "book"
]


class GoalRequest(BaseModel):
    goal: str = Field(min_length=3, max_length=1000)


def plan_goal(goal: str):
    text = goal.strip().lower()

    if any(word in text for word in ["research", "compare", "find", "analyze"]):
        tasks = [
            ("Understand the request", "Identify objectives, constraints and expected output."),
            ("Break down the work", "Create focused research and analysis subtasks."),
            ("Prepare findings", "Organize information into a structured result."),
            ("Quality check", "Review completeness, consistency and missing information.")
        ]

    elif any(word in text for word in ["email", "message", "reply", "draft"]):
        tasks = [
            ("Understand communication goal", "Identify recipient, purpose and tone."),
            ("Prepare draft", "Create content according to the requested objective."),
            ("Review message", "Check clarity, tone and completeness."),
            ("Approval checkpoint", "Ask the user to review before any external communication.")
        ]

    elif any(word in text for word in ["report", "document", "summary", "write"]):
        tasks = [
            ("Define deliverable", "Identify audience, format and key requirements."),
            ("Create outline", "Organize the content into logical sections."),
            ("Prepare first draft", "Generate a structured draft."),
            ("Validate output", "Review structure, accuracy and completeness.")
        ]

    else:
        tasks = [
            ("Interpret objective", "Convert the goal into clear success criteria."),
            ("Plan workflow", "Divide the objective into ordered tasks."),
            ("Execute safe steps", "Process safe internal demonstration tasks."),
            ("Review result", "Check the result against the original objective.")
        ]

    return [
        {
            "id": i + 1,
            "title": title,
            "description": desc,
            "status": "planned"
        }
        for i, (title, desc) in enumerate(tasks)
    ]


def execute_plan(goal: str, plan: list):
    approval_required = any(
        word in goal.lower() for word in SENSITIVE_KEYWORDS
    )

    logs = []

    for task in plan:
        if approval_required and task["title"] == "Approval checkpoint":
            task["status"] = "awaiting_approval"
        else:
            task["status"] = "completed"

        logs.append({
            "step": task["title"],
            "status": task["status"],
            "message": task["description"]
        })

    return {
        "summary": "Workflow prepared successfully. Sensitive external actions are not performed automatically.",
        "approval_required": approval_required,
        "execution_log": logs,
        "safety_note": (
            "User approval is required before sensitive actions."
            if approval_required
            else "Only safe internal demo steps were simulated."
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
:root {
--bg:#080d19;
--panel:#101a2b;
--panel2:#0c1627;
--line:rgba(151,174,211,.14);
--text:#edf4ff;
--muted:#91a2bd;
--blue:#7895ff;
--cyan:#51d5e5;
--green:#55d6a0;
--amber:#f4bd67;
}

* { box-sizing:border-box; }

body {
margin:0;
background:radial-gradient(ellipse at 70% -10%,rgba(72,110,220,.2),transparent 38%),var(--bg);
color:var(--text);
font-family:"DM Sans",sans-serif;
min-height:100vh;
}

button,textarea { font:inherit; }

.app { display:flex; min-height:100vh; }

.sidebar {
width:245px;
position:fixed;
inset:0 auto 0 0;
background:#0a1220;
border-right:1px solid var(--line);
padding:25px 17px;
display:flex;
flex-direction:column;
}

.brand {
display:flex;
align-items:center;
gap:11px;
padding:2px 8px 36px;
}

.logo {
height:38px;
width:38px;
border-radius:12px;
background:linear-gradient(135deg,#829aff,#4bd2df);
display:grid;
place-items:center;
color:#071321;
font-size:21px;
font-weight:700;
box-shadow:0 8px 25px #527cff44;
}

.brand b { font:700 17px "Space Grotesk"; }
.brand span { color:var(--cyan); }

.nav-label {
font-size:10px;
letter-spacing:1.7px;
color:#60718d;
padding:10px 12px;
text-transform:uppercase;
}

.nav { display:grid; gap:6px; }

.nav button {
border:1px solid transparent;
background:none;
color:#91a1ba;
text-align:left;
padding:12px;
border-radius:10px;
display:flex;
gap:12px;
align-items:center;
font-size:13px;
cursor:pointer;
}

.nav button:hover,
.nav button.active {
background:#718cff19;
border-color:#718cff30;
color:#edf4ff;
}

.nav button.active i { color:var(--cyan); }
.nav i { font-style:normal; width:18px; text-align:center; font-size:16px; }

.side-bottom {
margin-top:auto;
border:1px solid var(--line);
background:#111d30;
border-radius:12px;
padding:14px;
font-size:12px;
}

.online { color:#a5f0ce; font-weight:700; }

.online:before {
content:"";
display:inline-block;
width:7px;
height:7px;
background:var(--green);
border-radius:50%;
margin-right:8px;
box-shadow:0 0 10px var(--green);
}

.side-bottom p {
font-size:10px;
line-height:1.6;
color:var(--muted);
margin:8px 0 0;
}

main {
margin-left:245px;
width:calc(100% - 245px);
padding:0 42px 40px;
}

.top {
height:72px;
border-bottom:1px solid var(--line);
display:flex;
align-items:center;
justify-content:space-between;
color:var(--muted);
font-size:12px;
}

.top strong { color:var(--text); }

.pill {
border:1px solid #55d6a033;
color:#a5f0ce;
background:#55d6a010;
padding:7px 11px;
border-radius:30px;
font-size:10px;
}

.content { max-width:1180px; margin:auto; }

.hero { padding:42px 0 25px; }

.eyebrow {
font-size:10px;
letter-spacing:2px;
color:var(--cyan);
font-weight:700;
}

h1,h2,h3 { font-family:"Space Grotesk"; }

h1 {
font-size:clamp(31px,4vw,44px);
letter-spacing:-1.6px;
line-height:1.12;
margin:12px 0 9px;
}

.gradient {
background:linear-gradient(90deg,#f2f6ff,#a6baff 60%,#5ad9e5);
color:transparent;
background-clip:text;
}

.hero p {
color:var(--muted);
font-size:13px;
line-height:1.7;
max-width:620px;
margin:0;
}

.stats {
display:grid;
grid-template-columns:repeat(3,1fr);
gap:13px;
margin-bottom:18px;
}

.stat,.panel {
background:linear-gradient(145deg,#121f33,#0d1728);
border:1px solid var(--line);
border-radius:15px;
}

.stat { padding:15px 18px; }
.stat label { font-size:10px; color:var(--muted); }

.stat b {
display:block;
font:600 24px "Space Grotesk";
margin-top:7px;
}

.stat small { color:#7486a1; font-size:10px; }

.layout {
display:grid;
grid-template-columns:minmax(0,1.55fr) minmax(250px,.8fr);
gap:15px;
align-items:start;
}

.panel-head {
padding:18px 20px 0;
display:flex;
justify-content:space-between;
align-items:center;
}

.panel-head b { font:600 15px "Space Grotesk"; }

.sub {
font-size:10px;
color:var(--muted);
margin-top:5px;
}

.panel-body { padding:18px 20px 20px; }

.fieldrow {
display:flex;
justify-content:space-between;
margin-bottom:9px;
}

.fieldrow label { font-size:11px; font-weight:700; }
.fieldrow span { font-size:10px; color:#7385a1; }

textarea {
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
outline:none;
}

textarea:focus {
border-color:var(--blue);
box-shadow:0 0 0 3px #7895ff1b;
}

textarea::placeholder { color:#60718d; }

.actionrow {
display:flex;
justify-content:space-between;
align-items:center;
gap:12px;
margin-top:10px;
}

.tip { font-size:10px; color:#71839e; }

.primary {
border:0;
border-radius:10px;
padding:12px 17px;
background:linear-gradient(110deg,#8ba3ff,#55d5e2);
color:#071321;
font-size:11px;
font-weight:700;
box-shadow:0 8px 22px #5b9aff30;
cursor:pointer;
}

.primary:hover { transform:translateY(-1px); }
.primary:disabled { opacity:.6; }

.examples {
display:flex;
gap:7px;
flex-wrap:wrap;
margin-top:15px;
}

.example {
background:#ffffff06;
border:1px solid var(--line);
border-radius:30px;
padding:7px 10px;
color:#a9bad3;
font-size:10px;
cursor:pointer;
}

.example:hover { border-color:#51d5e577; color:white; }

.stack { display:grid; gap:14px; }
.info { padding:17px 18px; }
.info h3 { font-size:13px; margin:0 0 15px; }

.feature {
display:flex;
gap:10px;
margin:13px 0;
}

.ico {
width:30px;
height:30px;
flex:0 0 30px;
border-radius:9px;
background:#7895ff1d;
color:#a9bcff;
display:grid;
place-items:center;
}

.feature b { display:block; font-size:11px; margin:2px 0 4px; }
.feature span { display:block; color:var(--muted); font-size:10px; line-height:1.5; }

.safety { border-color:#f4bd6738; }
.safety .ico { background:#f4bd6718; color:var(--amber); }

.results {
display:none;
margin-top:17px;
overflow:hidden;
animation:up .3s ease;
}

@keyframes up {
from { opacity:0; transform:translateY(8px); }
to { opacity:1; transform:translateY(0); }
}

.result-head {
padding:16px 18px;
border-bottom:1px solid var(--line);
display:flex;
justify-content:space-between;
gap:12px;
}

.result-head b { font:600 14px "Space Grotesk"; }

.meta {
font-size:9px;
color:var(--muted);
margin-top:5px;
word-break:break-all;
}

.badge {
font-size:9px;
color:var(--green);
background:#55d6a015;
border-radius:30px;
padding:6px 9px;
height:max-content;
}

.badge.warn { color:var(--amber); background:#f4bd6718; }

.result-body { padding:16px 18px; }

.summary {
font-size:11px;
color:#c3d0e4;
line-height:1.7;
margin:0 0 13px;
}

.steps { display:grid; gap:9px; }

.step {
display:grid;
grid-template-columns:27px 1fr auto;
gap:10px;
padding:11px;
border:1px solid var(--line);
border-radius:10px;
background:#08132288;
}

.num {
height:26px;
width:26px;
border-radius:8px;
background:#7895ff20;
color:#aec0ff;
display:grid;
place-items:center;
font-size:10px;
}

.step b { font-size:11px; display:block; margin:2px 0 4px; }
.step p { font-size:10px; color:var(--muted); line-height:1.5; margin:0; }

.state {
font-size:9px;
color:var(--green);
padding-top:4px;
white-space:nowrap;
}

.state.wait { color:var(--amber); }

.approval {
display:none;
margin-top:12px;
padding:13px;
border:1px solid #f4bd6755;
background:#f4bd6710;
border-radius:10px;
font-size:11px;
line-height:1.6;
color:#f5d59e;
}

.logs { margin-top:18px; }
.loghead { font-size:9px; letter-spacing:1.5px; color:var(--cyan); margin-bottom:10px; }

.log {
display:flex;
justify-content:space-between;
gap:12px;
padding:10px 0;
border-bottom:1px solid var(--line);
font-size:10px;
color:var(--muted);
line-height:1.6;
}

.log strong { color:var(--text); }
.log span:last-child { color:var(--green); white-space:nowrap; }

.view { display:none; padding-top:25px; }

.sectiontitle {
display:flex;
justify-content:space-between;
align-items:center;
margin-bottom:15px;
}

.sectiontitle h2 { font-size:21px; margin:0; }

.historyitem {
padding:15px 0;
border-bottom:1px solid var(--line);
}

.historyitem:last-child { border-bottom:0; }
.historyitem b { display:block; font-size:12px; margin-bottom:7px; }
.historyitem span { color:var(--muted); font-size:10px; }

.empty { color:var(--muted); font-size:12px; padding:18px 0; }

footer {
display:flex;
justify-content:space-between;
gap:12px;
padding-top:35px;
color:#53647e;
font-size:9px;
letter-spacing:1px;
}

.toast {
display:none;
position:fixed;
bottom:22px;
right:22px;
background:#17263b;
border:1px solid #7895ff55;
color:white;
padding:12px 16px;
border-radius:10px;
font-size:12px;
z-index:20;
box-shadow:0 10px 35px #0008;
}

@media(max-width:950px) {
.sidebar { width:205px; }
main { margin-left:205px; width:calc(100% - 205px); padding:0 22px 30px; }
.layout { grid-template-columns:1fr; }
}

@media(max-width:650px) {
.sidebar {
position:relative;
width:100%;
height:auto;
inset:auto;
padding:12px;
}

.brand { padding:5px 7px 12px; }
.nav-label,.side-bottom { display:none; }
.nav { grid-template-columns:repeat(3,1fr); }
.nav button { justify-content:center; padding:10px 5px; font-size:10px; }
.nav button i { display:none; }

.app { display:block; }
main { margin:0; width:100%; padding:0 15px 25px; }
.top { height:55px; }
.hero { padding:28px 0 20px; }
.stats { gap:7px; }
.stat { padding:11px 9px; }
.stat b { font-size:19px; }
.stat label,.stat small { font-size:9px; }
.actionrow { align-items:flex-start; flex-direction:column; }
.primary { width:100%; }
footer { flex-direction:column; }
}
</style>
</head>

<body>
<div class="app">

<aside class="sidebar">
 <div class="brand">
  <div class="logo">A</div>
  <div><b>Agent<span>Flow</span> AI</b></div>
 </div>

 <div class="nav-label">Workspace</div>

 <nav class="nav">
  <button class="active" data-view="dashboard" onclick="switchView('dashboard',this)">
   <i>⌂</i><span>Dashboard</span>
  </button>

  <button data-view="workflows" onclick="switchView('workflows',this)">
   <i>⌘</i><span>Workflows</span>
  </button>

  <button data-view="history" onclick="switchView('history',this)">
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
  <p>Planner ready · External actions are not performed by this demo.</p>
 </div>
</aside>

<main>
<header class="top">
 <span>Workspace / <strong id="crumb">Dashboard</strong></span>
 <span class="pill">● Prototype online</span>
</header>

<div class="content">

<section class="hero">
 <div class="eyebrow">PS01 · AGENTIC WORKFLOW AUTOMATION</div>

 <h1>
  <span class="gradient">Turn your ideas</span><br>
  into organised workflows.
 </h1>

 <p>
 Describe what you want to accomplish. AgentFlow AI breaks your goal
 into clear steps, shows the plan and flags actions that need human attention.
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
  <small>Keyword-based task routing</small>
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
   <button class="primary" id="runButton" onclick="runWorkflow()">
    Generate workflow →
   </button>
  </div>

  <div class="examples">
   <button class="example" onclick="example('Research three AI project management tools and compare their features')">
    ⌕ Research & compare
   </button>

   <button class="example" onclick="example('Draft an email inviting sponsors to our college event')">
    ✉ Draft communication
   </button>

   <button class="example" onclick="example('Prepare a project report with an outline and summary')">
    ▤ Prepare a report
   </button>
  </div>

  <div class="panel results" id="results">
   <div class="result-head">
    <div>
     <b>Workflow overview</b>
     <div class="meta" id="runMeta"></div>
    </div>
    <span class="badge" id="runBadge">Simulation complete</span>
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
    <span>Your goal is analysed and assigned to a task category.</span>
   </div>
  </div>

  <div class="feature">
   <div class="ico">⌘</div>
   <div>
    <b>02 · Plan</b>
    <span>The planner creates an ordered set of workflow steps.</span>
   </div>
  </div>

  <div class="feature">
   <div class="ico">◷</div>
   <div>
    <b>03 · Track</b>
    <span>Review step status, results and execution activity.</span>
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
    <span>This demo simulates internal steps. It does not perform external actions.</span>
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
  <span class="sub">Current planner logic</span>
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
   Categories are selected using keyword-based rules.
   Execution is simulated; no external services are called.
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
function esc(v) {
 return String(v).replace(/[&<>"']/g,c=>({
  "&":"&amp;",
  "<":"&lt;",
  ">":"&gt;",
  '"':"&quot;",
  "'":"&#39;"
 }[c]));
}

function example(v) {
 document.getElementById("goal").value=v;
 document.getElementById("goal").focus();
}

function toast(v) {
 let t=document.getElementById("toast");
 t.textContent=v;
 t.style.display="block";
 clearTimeout(window.tt);
 window.tt=setTimeout(()=>t.style.display="none",2500);
}

function switchView(v,b) {
 document.querySelectorAll(".nav button[data-view]").forEach(x=>{
  x.classList.toggle("active",x===b);
 });

 document.getElementById("dashboardView").style.display=
  v==="dashboard"?"grid":"none";

 document.getElementById("historyView").style.display=
  v==="history"?"block":"none";

 document.getElementById("workflowsView").style.display=
  v==="workflows"?"block":"none";

 document.getElementById("crumb").textContent=
  v==="dashboard"?"Dashboard":
  v==="history"?"Run history":"Workflows";

 if(v==="history") loadHistory();
}

async function stats() {
 try {
  let r=await fetch("/api/history");
  let d=await r.json();
  document.getElementById("totalRuns").textContent=d.total_runs;
 } catch(e) {
  document.getElementById("totalRuns").textContent="—";
 }
}

async function loadHistory() {
 let el=document.getElementById("historyList");
 el.innerHTML='<div class="empty">Loading history...</div>';

 try {
  let r=await fetch("/api/history");
  let d=await r.json();

  document.getElementById("totalRuns").textContent=d.total_runs;

  if(!d.runs.length) {
   el.innerHTML='<div class="empty">No runs yet. Create your first workflow from Dashboard.</div>';
   return;
  }

  el.innerHTML=d.runs.slice().reverse().map(x=>`
   <div class="historyitem">
    <b>${esc(x.goal)}</b>
    <span>
     ${esc(new Date(x.created_at).toLocaleString())}
     · ${esc(x.run_id.slice(0,8))}
     · ${x.result.approval_required?"Approval flagged":"Simulation complete"}
    </span>
   </div>
  `).join("");

 } catch(e) {
  el.innerHTML='<div class="empty">Could not load history.</div>';
 }
}

async function runWorkflow() {
 let goal=document.getElementById("goal").value.trim();
 let btn=document.getElementById("runButton");
 let res=document.getElementById("results");

 if(goal.length<3) {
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

 try {
  let r=await fetch("/api/run",{
   method:"POST",
   headers:{"Content-Type":"application/json"},
   body:JSON.stringify({goal})
  });

  let d=await r.json();

  if(!r.ok) throw new Error(d.detail||"Workflow request failed.");

  document.getElementById("runMeta").textContent=
   "Run "+d.run_id+" · "+new Date(d.created_at).toLocaleString();

  document.getElementById("summary").textContent=d.result.summary;

  let badge=document.getElementById("runBadge");
  badge.textContent=d.result.approval_required?
   "Approval flagged":"Simulation complete";

  badge.className="badge"+(d.result.approval_required?" warn":"");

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

  if(d.result.approval_required) {
   let a=document.getElementById("approval");
   a.style.display="block";
   a.innerHTML=
    "<b>Human attention required.</b> This request contains a sensitive-action keyword. No external action was performed.";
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
  toast("Workflow plan generated.");

 } catch(e) {
  document.getElementById("summary").textContent=e.message;
  toast("Could not generate workflow.");

 } finally {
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

    plan = plan_goal(goal)
    result = execute_plan(goal, plan)

    run = {
        "run_id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "goal": goal,
        "plan": plan,
        "result": result
    }

    runs.append(run)

    if len(runs) > MAX_RUNS:
        runs.pop(0)

    return run


@app.get("/api/history")
def get_history():
    return {
        "total_runs": len(runs),
        "runs": runs
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "AgentFlow AI",
        "version": "2.0.0"
    }
