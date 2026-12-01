---
title: RegulatorCockpit
emoji: 🐢
colorFrom: green
colorTo: indigo
sdk: docker
pinned: false
license: mit
---

# RegulatorCockpit — AI Regulatory & Compliance Intelligence Dashboard

**Live Deployment (Hugging Face Spaces):** https://huggingface.co/spaces/viki45101/RegulatorCockpit

**RegulatorCockpit** is a full-stack AI-powered regulatory monitoring and compliance intelligence platform built with **FastAPI** (`backend_api.py`), an interactive **HTML/CSS/JS** cockpit UI (`index.html`, `app.js`, `style.css`), scheduled monitoring (`scheduler_config.json`), and containerized **Docker** deployment.

---

## Project Structure

```text
regulator-cockpit/
├── backend_api.py          # FastAPI backend, API routes & regulatory analysis engine
├── index.html              # Cockpit dashboard UI
├── app.js                  # Frontend logic, charts, and API integration
├── style.css               # Dashboard styling & responsive layout
├── scheduler_config.json   # Automated regulatory monitoring schedule config
├── Dockerfile              # Docker configuration (port 7860 for HF Spaces)
├── requirements.txt        # Python dependencies
├── static/                 # Generated reports / static assets
└── README.md
```

---

## Quick Start

### Run Locally

```bash
git clone https://github.com/Vignesh253/regulator-cockpit.git
cd regulator-cockpit
pip install -r requirements.txt
uvicorn backend_api:app --host 0.0.0.0 --port 7860
```

### Run with Docker

```bash
docker build -t regulator-cockpit .
docker run -p 7860:7860 regulator-cockpit
```

Then open `http://localhost:7860` in your browser.

---

## Author

**Vignesh Sivaguru**  
GitHub: [@Vignesh253](https://github.com/Vignesh253)
