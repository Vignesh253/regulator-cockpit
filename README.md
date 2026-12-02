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

[![Python CI](https://github.com/Vignesh253/regulator-cockpit/actions/workflows/ci.yml/badge.svg)](https://github.com/Vignesh253/regulator-cockpit/actions/workflows/ci.yml)
[![Live Space](https://img.shields.io/badge/Live_Demo-Hugging_Face_Spaces-FFD21E?style=flat-square&logo=huggingface&logoColor=black)](https://huggingface.co/spaces/viki45101/RegulatorCockpit)

**RegulatorCockpit** is a full-stack AI regulatory monitoring and compliance intelligence platform powered by a **6-agent LangGraph `StateGraph` orchestration pipeline**, **FastAPI** backend, automated guardrails, and an interactive web cockpit.

---

## Multi-Agent LangGraph Architecture

The core analysis engine (`build_pipeline()` in `agents/langgraph_pipeline.py`) orchestrates 6 specialized agents sequentially over a shared `PipelineState`:

```mermaid
flowchart LR
    A["Regulation Input\n(Tavily / RSS / Mock)"] --> B["1. Researcher Agent\n(Extract Obligations)"]
    B --> C["2. Analyst Agent\n(Scope & Rules)"]
    C --> D["3. Impact Agent\n(Product Risk Score)"]
    D --> E["4. Conflict Detector\n(Cross-Jurisdiction)"]
    E --> F["5. Resolver Agent\n(Mitigation Plan)"]
    F --> G["6. Writer Agent\n(Report & Severity)"]
    G --> H["Outputs:\nPDF (FPDF) · Jira · Slack · Supabase"]
```

### Reliability & Guardrails
- **Multi-Key & Model Fallback (`call_llm` in `core/config.py`):** Automatic API key rotation and fallback model switching per agent (`AGENT_MODELS`).
- **Guardrails (`agents/guardrails.py`):** `guardrail_rate_limiter`, `guardrail_check_obligations`, and `guardrail_check_severity` validate agent outputs and prevent runaway loops.
- **Sample Generated Reports:** View pre-generated compliance PDFs in [`static/`](static/), e.g. [`compliance_report_EU_mock-cra.pdf`](static/compliance_report_EU_mock-cra.pdf).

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
