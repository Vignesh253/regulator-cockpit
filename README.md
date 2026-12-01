---
title: RegulatorCockpit
emoji: 🐢
colorFrom: green
colorTo: indigo
sdk: docker
pinned: false
license: mit
---

# RegulatorCockpit — Multi-Agent Regulatory & Compliance Intelligence

**Live Deployment (Hugging Face Spaces):** https://huggingface.co/spaces/viki45101/RegulatorCockpit

**RegulatorCockpit** is a full-stack AI regulatory monitoring and compliance intelligence platform powered by a **6-agent LangGraph `StateGraph` orchestration pipeline**, **FastAPI** backend, automated guardrails, and an interactive web cockpit.

---

## Multi-Agent LangGraph Architecture

The core analysis engine (`build_pipeline()` in `backend_api.py`) orchestrates 6 specialized agents sequentially over a shared `PipelineState`:

```text
Regulation Input
   │
   ▼
[1. Researcher Agent]        ─► Extracts actionable compliance obligations & stores in Supabase
   │
   ▼
[2. Analyst Agent]           ─► Interprets regulatory scope & compliance requirements
   │
   ▼
[3. Impact Agent]            ─► Scores operational & product-level business impact
   │
   ▼
[4. Conflict Detector Agent] ─► Identifies cross-jurisdictional or policy conflicts
   │
   ▼
[5. Resolver Agent]          ─► Proposes conflict mitigation & resolution strategies
   │
   ▼
[6. Writer Agent]            ─► Generates executive report, RISK_LEVEL & Jira ticket plan
   │
   ▼
Outputs: PDF Report (FPDF) · Jira Ticket (/api/jira/create) · Slack Alert · Dashboard UI
```

### Reliability & Guardrails
- **Multi-Key & Model Fallback (`call_llm`):** Automatic API key rotation and fallback model switching per agent (`AGENT_MODELS`).
- **Guardrails:** `guardrail_rate_limiter`, `guardrail_check_obligations`, and `guardrail_check_severity` validate agent outputs and prevent runaway loops.
- **Automated Scheduling:** Background regulatory checks configured via `scheduler_config.json`.

---

## Repository Structure

```text
regulator-cockpit/
├── backend_api.py                  # FastAPI server, REST routes & scheduler
├── agents/
│   ├── langgraph_pipeline.py       # 6-agent LangGraph StateGraph orchestration
│   └── guardrails.py               # Output validation & per-run rate limiters
├── core/
│   └── config.py                   # Env config, Supabase client, Groq key rotation & Tavily
├── services/
│   └── notifications.py            # PDF generation (FPDF), Jira tickets & Slack alerts
├── frontend/
│   ├── index.html                  # Cockpit dashboard UI
│   ├── app.js                      # Frontend state, charts & API client
│   └── style.css                   # Dashboard styling & responsive layout
├── static/                         # Generated PDF compliance reports
├── scheduler_config.json           # Scheduled monitoring configuration
├── Dockerfile                      # Docker container config (port 7860)
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment variable template
└── README.md
```

---

## Quick Start

### 1. Clone & Configure Environment

```bash
git clone https://github.com/Vignesh253/regulator-cockpit.git
cd regulator-cockpit
cp .env.example .env    # Fill in Supabase, Groq, Jira, and Slack credentials
```

### 2. Run Locally

```bash
pip install -r requirements.txt
uvicorn backend_api:app --host 0.0.0.0 --port 7860
```

### 3. Run with Docker

```bash
docker build -t regulator-cockpit .
docker run -p 7860:7860 --env-file .env regulator-cockpit
```

Then open `http://localhost:7860`.

---

## Author

**Vignesh Sivaguru**  
GitHub: [@Vignesh253](https://github.com/Vignesh253)
