# Brasaland AI Platform

**AI and backend platform for Brasaland, a grill restaurant chain with locations in Colombia and Florida.**

It covers a tool-calling inventory agent, a RAG knowledge base with streaming chat, an async job pipeline and real-time operations alerts. Built by [Ricardo Chong](https://github.com/Rickycastro1940) during the 4Geeks Academy AI Engineering program.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Celery](https://img.shields.io/badge/Celery%20%2B%20Redis-37814A?logo=celery&logoColor=white)
![Prefect](https://img.shields.io/badge/Prefect-pipelines-024DFD)
![React](https://img.shields.io/badge/React%20%2F%20Next.js-UIs-61DAFB?logo=react&logoColor=black)
![Tests](https://img.shields.io/badge/tests-166%20passing-brightgreen)

Live public site: **[brasalandrestaurant.com](https://www.brasalandrestaurant.com)** ([source](https://github.com/Rickycastro1940/brasaland-website))

---

## What I built

| Area | What it does | Where |
| --- | --- | --- |
| **Inventory agent** | A tool-calling agent written as a plain-Python loop: observe, think, act, update. No LangChain or other framework. It uses Llama 3.3 70B on Groq to list inventory, add products, update stock and raise low-stock alerts through the company API. Every turn and tool call is logged. | [`agent.py`](agent.py) |
| **Central API** | FastAPI service covering locations, menus (COP and USD prices), sales, customers, suppliers, inventory, users and incidents. JWT auth with bcrypt-hashed passwords, plus validation and safe error handling. | [`services/api/`](services/api) |
| **RAG knowledge base** | Hybrid retrieval: 75% lexical and 25% cosine scoring over hashed embeddings, with Qdrant as an option. Answers come with citations. Without API keys it quotes the cited chunks directly; with OpenAI configured it generates an answer. | [`data/pipelines/rag.py`](data/pipelines/rag.py), [`services/knowledge/`](services/knowledge) |
| **Streaming manager-support chat** | WebSocket chat with token-by-token streaming. Users can interrupt a reply, several sockets can share one session, and the client reconnects with backoff. | [`services/knowledge/`](services/knowledge), [`uis/knowledge/`](uis/knowledge) |
| **Async jobs** | FastAPI enqueues work and returns `202` with a `task_id`. A separate Celery worker on Redis runs it, with retries, a dead-letter queue and a task-status endpoint. Flower shows the queue. | [`services/celery_app.py`](services/celery_app.py), [`services/tasks.py`](services/tasks.py) |
| **Weekly KPI pipeline** | Prefect flow in three stages (extract, transform, load). It computes cost, waste and stockout KPIs for each location each week into a reporting schema, and includes an evaluation subflow. | [`data/pipelines/pipeline.py`](data/pipelines/pipeline.py) |
| **Real-time ops alerts** | Detects locations with no sales and streams alerts to dashboards over Server-Sent Events. | [`services/api/no_sales*.py`](services/api) |
| **Incident manager** | Create, triage, summarize and export operational incidents. | [`services/api/incidents.py`](services/api/incidents.py) |
| **Workflow automation** | n8n workflow that sends the Monday leadership report, with a validation script. | [`workflows/`](workflows) |
| **Front ends** | Back-office dashboard (React + Vite), customer portal (Next.js), knowledge chat UI and the public restaurant site. | [`uis/`](uis) |

## Architecture

```mermaid
flowchart LR
    subgraph Clients
        A[Inventory agent<br/>agent.py · Groq]
        B[Back office · Portal<br/>React / Next.js]
        C[Manager chat<br/>WebSocket]
        D[n8n workflows]
    end

    subgraph API["FastAPI · services/api"]
        E[Central API<br/>JWT auth]
        F[Knowledge / RAG<br/>/knowledge/query · /ws]
        G[Realtime alerts<br/>SSE]
        H[Reporting<br/>202 + task_id]
    end

    A -- tool calls --> E
    B --> E
    B --> G
    C <--> F
    D --> H

    H -- enqueue --> R[(Redis)]
    R --> W[Celery worker<br/>retries · DLQ]
    W --> P[Prefect KPI pipeline]
    P --> DB[(Reporting store)]
    F --> K[(Knowledge index<br/>local or Qdrant)]
    F -. optional .-> L[OpenAI]
```

## Run it

```bash
pip install -r requirements.txt          # or: uv sync

# Terminal 1 — API (docs at http://127.0.0.1:8000/docs)
uvicorn api.app:app --reload

# Terminal 2 — inventory agent (needs GROQ_API_KEY in .env)
python agent.py
```

For the async job stack, see [`services/README.md`](services/README.md):

```bash
docker compose up -d redis flower worker   # Flower at http://localhost:5555
```

Environment variables are listed in [`.env.example`](.env.example). Never commit a real `.env`.

## Tests

```bash
python -m pytest -q        # 166 passing
```

The suite covers the central API domains, auth and users, async endpoints and Celery job control, error handling, knowledge queries, WebSocket chat and reconnects, no-sales alerts, the incident manager, the n8n workflow and the KPI pipeline.

## Docs

- [Central API](docs/central-api.md) · [Knowledge / RAG](docs/knowledge-rag.md) · [Realtime chat](docs/realtime-chat.md) · [Realtime no-sales alerts](docs/realtime-no-sales.md) · [Error-handling audit](docs/error-handling-audit.md)
- Company briefing: [`CONTEXT.md`](CONTEXT.md) · KPI contract: [`CONTEXT-company.md`](CONTEXT-company.md)

## Credits

The project started from the 4Geeks Academy course template, which provided the folder structure, the agent and skill scaffolds, and the original guide (kept in [`docs/TEMPLATE_GUIDE.md`](docs/TEMPLATE_GUIDE.md)). I built the services, agent, pipelines, UIs and tests on top of it.
