<h1 align="center">
  <img src="https://img.shields.io/badge/AML-Transaction%20Intelligence-5b8cff?style=for-the-badge&logo=shield&logoColor=white" alt="AML" />
</h1>

<p align="center">
  <b>Explainable, human-in-the-loop AML monitoring for the flow<br/>
  <code>E-Wallet → Suspected Online Gambling Operator → E-Commerce Account</code></b>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.12+-blue?logo=python&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white" />
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16+-336791?logo=postgresql&logoColor=white" />
  <img alt="License" src="https://img.shields.io/badge/license-Internal-lightgrey" />
  <img alt="Status" src="https://img.shields.io/badge/status-active-brightgreen" />
</p>

---

## Table of Contents

1. [Overview](#1-overview)
2. [The Problem](#2-the-problem)
3. [Core Design Principles](#3-core-design-principles)
4. [Feature Highlights](#4-feature-highlights)
5. [Architecture](#5-architecture)
6. [Technology Stack](#6-technology-stack)
7. [Repository Layout](#7-repository-layout)
8. [Installation](#8-installation)
9. [Configuration](#9-configuration)
10. [Quick Start](#10-quick-start)
11. [Running the Full Stack](#11-running-the-full-stack)
12. [Detection Rules](#12-detection-rules)
13. [Risk Scoring](#13-risk-scoring)
14. [Data Models](#14-data-models)
15. [REST API](#15-rest-api)
16. [Interactive Dashboard](#16-interactive-dashboard)
17. [MCP Server](#17-mcp-server)
18. [Background Workers](#18-background-workers)
19. [Semantic Evidence Retrieval](#19-semantic-evidence-retrieval)
20. [Authentication & Security](#20-authentication--security)
21. [Observability](#21-observability)
22. [End-to-End Workflow](#22-end-to-end-workflow)
23. [Running Tests](#23-running-tests)
24. [Deployment](#24-deployment)
25. [Compliance Disclaimers](#25-compliance-disclaimers)
26. [Troubleshooting](#26-troubleshooting)
27. [Roadmap](#27-roadmap)
28. [Contributing](#28-contributing)
29. [License](#29-license)

---

## 1. Overview

**`aml-transaction-intelligence`** is a modular, auditable Python application for
detecting suspicious fund flows that may indicate money laundering or unlicensed
online gambling activity. It ingests transaction records from e-wallet providers
and e-commerce payment systems, resolves entities, builds a graph of financial
relationships, runs an explainable rule-based detection engine, scores risk,
and produces compliance-ready reports — all under a human-in-the-loop review
workflow.

The repository ships with:

- A **FastAPI** service exposing the detection, investigation and reporting
  pipeline as HTTP endpoints.
- A **PostgreSQL** schema (with **pgvector** for evidence retrieval).
- A **rule-based detection engine** (`AML-001` → `AML-006`).
- A **weighted, explainable risk scorer**.
- A **NetworkX** fund-flow graph.
- A **Celery + Redis** worker tier.
- A **FastMCP** server exposing read-only tools for LLM agents.
- A **real-time dashboard** with live alerts (SSE), trend charts, drill-downs,
  a force-directed network graph, and a command palette.
- **Pytest** unit, integration and functional coverage.

Everything is designed so that compliance officers — not the system — make
final AML determinations. The engine's outputs are **review findings**, never
guilt classifications.

---

## 2. The Problem

Traditional AML systems (Wong, 2023; FATF, 2024) warn against two failure
modes in transaction monitoring:

1. **Opacity** — the analyst cannot explain why an entity was flagged.
2. **Automation bias** — an algorithmic score is treated as a legal verdict.

E-wallet → gambling operator → e-commerce chains are especially prone to both:
a company that appears to be a legitimate e-commerce merchant may be receiving
inflows from a gambling-linked entity, but the presence of *any* such flow is
**not**, on its own, evidence that the receiving merchant is complicit.

This repository addresses both failure modes:

- Every finding carries **structured evidence** and a `rule_id`.
- Every score has an **explanation block** and a **disclaimer**.
- Suspicion is modelled as a **`REVIEW_REQUIRED`** status, not a classification
  of guilt.

---

## 3. Core Design Principles

| Principle | What it means in this code |
|---|---|
| **Explainability over accuracy** | Rules are named, weighted, and emit evidence. |
| **Human-in-the-loop by design** | The highest severity output is `REVIEW_REQUIRED`, never "guilty". |
| **Auditability** | Every case change writes to `audit_logs`. |
| **Rule-based first, ML later** | Deterministic detectors that compliance officers can read. |
| **Modular monolith** | Layered by domain, not by framework — easier to evolve. |
| **Graph-native** | Accounts, merchants and owners are nodes; fund flows are edges. |
| **Config-driven** | Rules, weights and thresholds live in `configs/*.yaml`. |

---

## 4. Feature Highlights

### Data & Ingestion
- Pluggable loaders for **e-wallet** and **e-commerce** sources.
- **Pydantic** validation of currency codes, amounts, and time fields.
- **PDF / DOCX / HTML** document extraction for supporting evidence.
- **Deterministic demo seeder** — 30 days of baseline plus a suspicious cluster.

### Analysis
- **NetworkX** transaction graph (fund-flow, in/out aggregates).
- **Entity resolution** — shared-ownership detection across companies.
- **Flow summary** per account, with inflow/outflow totals.

### Detection
- 6 rules (`AML-001` → `AML-006`), each returning one of:
  - `REVIEW_REQUIRED`
  - `NO_FINDING`
  - `INSUFFICIENT_DATA`
- All rule outputs include an `evidence` dict.

### Risk
- Configurable **weights** (`risk_weights.yaml`) — no hidden constants.
- **Deduplicated** rule hits (repeated occurrences of the same rule do not
  inflate a score).
- **Classification thresholds** (`MINIMAL` / `LOW` / `MEDIUM` / `HIGH`).
- Every result ships with a `rule_hits` explanation and a `disclaimer`.

### Investigation
- **Case manager** with `create`, `add_notes`, `close`.
- Every mutation is logged to `audit_logs`.

### Reporting
- **STR (Suspicious Transaction Report)** draft — JSON or text.
- Includes risk block, transaction summary, findings and disclaimer.

### API & UI
- **FastAPI** with OpenAPI docs at `/docs`.
- **Dashboard** at `/` — live alerts (SSE), 30-day trends, risk donut, top
  entities, force-directed fund-flow graph, entity drill-down slide-over,
  command palette (`⌘K`), keyboard navigation, dark/light theme.

### Ops
- **Structured logging** via structlog (JSON).
- **Prometheus** metrics at `/metrics`.
- **Celery** workers for the pipeline and STR generation.
- **MCP server** for LLM agents (read-only, no writes).

---

## 5. Architecture

```mermaid
flowchart TB
    A["E-Wallet / E-Commerce Sources"] --> B["Ingestion Layer"]
    B --> C["Validation & Normalization"]
    C --> D["Entity Resolution"]
    D --> E["Transaction Flow Analysis<br/>(NetworkX)"]
    E --> F["Detection Engine<br/>AML-001 → AML-006"]
    F --> G["Risk Scoring<br/>(weighted + explainable)"]
    G --> H["Alert Management"]
    H --> I["Investigation & Case Manager"]
    I --> J["STR Draft Generator"]

    K["Company / Merchant Registry"] --> D
    L["E-Commerce Payment Records"] --> E
    M["Detection & Risk Config"] --> F
    M --> G
    N["Audit Logging"] -.-> H

    subgraph Interfaces
      API["FastAPI /docs"]
      DASH["Interactive Dashboard /"]
      MCP["FastMCP Server"]
      WRK["Celery Workers"]
    end
    G --> API
    G --> DASH
    G --> MCP
    WRK --> F
```

Layers (each is a Python package under src/aml_engine/):

Layer Package Responsibility
Ingestion ingestion/ Load raw records from sources
Validation validation/ Pydantic schema + normalization
Entities entities/ Domain dataclasses
Analysis analysis/ Graph, entity resolution, flow
Detection detection/ Rule engine + individual rules
Risk risk/ Weighted, explainable scoring
Investigation investigation/ Case lifecycle + audit
Reporting reporting/ STR draft generation
Persistence database/ SQLAlchemy models + repositories
Retrieval retrieval/ pgvector embedding + search
Security security/ JWT + bcrypt
Observability observability/ Prometheus middleware
API api/ FastAPI routes + static dashboard
Workers workers/ Celery tasks
MCP mcp_server/ FastMCP tools

---

6. Technology Stack

Concern Package Version pin
Runtime Python 3.12+
Web FastAPI, Starlette, Uvicorn 0.115+, 0.41+, 0.32+
Serialization Pydantic, orjson 2.10+, 3.10+
Database SQLAlchemy, asyncpg, psycopg 2.0.36+, 0.30+, 3.2+
Migrations Alembic 1.14+
Vector search pgvector, pgai 0.3.6
Cache / queue Redis, Celery 5.2.1, 5.4.0
Graph NetworkX 3.2+
Doc ingestion pdfplumber, python-docx, bs4 0.11+, 1.1+, 4.12+
Object storage aioboto3 13.2+
Auth PyJWT, bcrypt 2.10.1, 5.0.0
Observability structlog, prometheus-client 24.4.0, 0.21.1
LLM tooling fastmcp, mcp[cli] 4.0.10, 2.3.0
Config PyYAML, pydantic-settings 6.0.4+, 2.6+
Testing pytest, pytest-asyncio 8.0+, 0.24+

---

7. Repository Layout

```text
aml-transaction-intelligence/
├── README.md                         ← you are here
├── pyproject.toml
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
├── alembic/
│   ├── env.py
│   └── versions/0001_initial.py
│
├── configs/
│   ├── settings.yaml                 # app, detection, reporting config
│   ├── risk_weights.yaml             # AML rule weights + thresholds
│   └── detection_rules.yaml          # per-rule enable/disable
│
├── data/
│   ├── raw/                          # source CSVs (gitignored)
│   ├── processed/                    # normalized outputs
│   ├── reference/                    # company / merchant registry
│   └── reports/                      # STR drafts (JSON / text)
│
├── src/aml_engine/
│   ├── __init__.py
│   ├── core/
│   │   ├── config.py                 # AppConfig + Runtime settings
│   │   ├── exceptions.py
│   │   └── logging.py                # structlog config
│   │
│   ├── entities/
│   │   ├── transaction.py            # Transaction dataclass
│   │   └── company.py                # Company dataclass
│   │
│   ├── ingestion/
│   │   ├── base.py
│   │   ├── ewallet_loader.py
│   │   ├── ecommerce_loader.py
│   │   └── documents.py              # PDF / DOCX / HTML extraction
│   │
│   ├── validation/
│   │   ├── schema.py                 # Pydantic TransactionSchema
│   │   └── validator.py              # validate_and_build()
│   │
│   ├── analysis/
│   │   ├── transaction_flow.py
│   │   └── entity_resolution.py
│   │
│   ├── detection/
│   │   ├── base_rule.py
│   │   ├── gambling_indicators.py    # AML-001
│   │   ├── merchant_mismatch.py      # AML-002
│   │   ├── ownership_link.py         # AML-003
│   │   ├── purpose_consistency.py    # AML-004
│   │   ├── unusual_activity.py       # AML-005
│   │   ├── documentation_completeness.py  # AML-006
│   │   └── engine.py
│   │
│   ├── risk/
│   │   ├── scoring.py                # AMLRiskScorer
│   │   └── classification.py
│   │
│   ├── investigation/
│   │   └── case_manager.py
│   │
│   ├── reporting/
│   │   └── str_generator.py
│   │
│   ├── database/
│   │   ├── models.py                 # SQLAlchemy ORM
│   │   ├── connection.py             # sync engine + session
│   │   ├── async_connection.py       # async engine (asyncpg)
│   │   ├── vector_models.py          # pgvector EvidenceEmbedding
│   │   ├── repositories.py
│   │   └── init.py
│   │
│   ├── retrieval/
│   │   ├── embedder.py               # deterministic + pluggable
│   │   └── service.py                # index + search
│   │
│   ├── security/
│   │   ├── auth.py                   # bcrypt + JWT
│   │   └── models.py                 # UserModel
│   │
│   ├── observability/
│   │   └── metrics.py                # Prometheus middleware
│   │
│   ├── cache/
│   │   └── redis_cache.py
│   │
│   ├── integrations/
│   │   └── s3.py                     # feature-gated aioboto3
│   │
│   ├── workers/
│   │   ├── celery_app.py
│   │   └── tasks.py
│   │
│   ├── mcp_server/
│   │   └── server.py                 # FastMCP tools
│   │
│   └── api/
│       ├── main.py
│       ├── dependencies.py
│       ├── routes/
│       │   ├── health.py
│       │   ├── auth.py
│       │   ├── transactions.py
│       │   ├── alerts.py
│       │   ├── investigations.py
│       │   ├── evidence.py
│       │   ├── jobs.py
│       │   └── dashboard.py
│       ├── schemas/
│       │   ├── transaction.py
│       │   ├── finding.py
│       │   └── case.py
│       └── static/
│           ├── index.html
│           ├── styles.css
│           └── app.js
│
├── scripts/
│   ├── seed.py                       # deterministic demo data
│   └── run_pipeline.py               # end-to-end pipeline
│
├── tests/
│   ├── conftest.py
│   ├── unit/
│   │   ├── test_validation.py
│   │   ├── test_rules.py
│   │   ├── test_risk.py
│   │   ├── test_flow.py
│   │   ├── test_entity_resolution.py
│   │   ├── test_auth.py
│   │   ├── test_embedder.py
│   │   └── test_documents.py
│   ├── integration/
│   │   ├── test_pipeline.py
│   │   ├── test_api.py
│   │   ├── test_api_auth.py
│   │   └── test_dashboard.py
│   └── functional/
│       └── test_scenarios.py
│
└── docs/
    ├── architecture.md
    ├── detection_rules.md
    └── investigation_workflow.md
```

---

8. Installation

Prerequisites

· Python 3.12+
· Docker (for PostgreSQL + Redis; skip if using SQLite-only dev mode)
· (Optional) S3 bucket with write access for evidence uploads

Local development (SQLite)

```bash
git clone <repo-url> aml-transaction-intelligence
cd aml-transaction-intelligence

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install --upgrade pip
pip install -e ".[dev]"
```

Production-style setup (PostgreSQL)

```bash
docker compose up -d db redis

export AML_DATABASE_URL="postgresql+psycopg://aml:aml@localhost:5432/aml"
export AML_ASYNC_DATABASE_URL="postgresql+asyncpg://aml:aml@localhost:5432/aml"
export AML_REDIS_URL="redis://localhost:6379/0"

alembic upgrade head
```

Verify:

```bash
python -c "from aml_engine.core.config import get_config; print(get_config().app.name)"
```

---

9. Configuration

Environment variables

Copy .env.example → .env and adjust.

Variable Default Description
AML_ENV development Free-form environment tag
AML_DATABASE_URL sqlite:///./data/aml.db Sync connection (pipeline, API)
AML_ASYNC_DATABASE_URL postgresql+asyncpg://aml:aml@localhost:5432/aml Async connection (evidence)
AML_REDIS_URL redis://localhost:6379/0 Redis broker + cache
AML_JWT_SECRET change-me Override in any non-dev environment
AML_JWT_ALG HS256 JWT signing algorithm
AML_JWT_TTL_SECONDS 3600 Token lifetime
AML_EMBEDDING_DIM 384 pgvector column width
AML_EMBEDDING_PROVIDER deterministic deterministic \| swap for openai, ollama, …
AML_S3_ENABLED 0 Toggle evidence upload
AML_S3_BUCKET aml-evidence S3 bucket
AML_S3_REGION ap-southeast-1 S3 region
AML_CONFIG_DIR configs Override config directory

configs/settings.yaml

```yaml
app:
  name: aml-transaction-intelligence
  env: development
  database_url: "sqlite:///./data/aml.db"

detection:
  velocity_window_hours: 24
  velocity_amount_threshold: 5000
  velocity_count_threshold: 10
  purpose_business_map:
    groceries: [groceries, retail, supermarket]
    invoice: [e-commerce, wholesale, retail]
    top up: [e-commerce, digital_goods, gaming]
  required_documentation: [transaction_reference, transaction_purpose]

risk:
  weights_file: configs/risk_weights.yaml

reporting:
  output_dir: "data/reports"
```

configs/risk_weights.yaml

All weights are 0.0 – 1.0. Weights are additive across distinct rule hits,
capped at 1.0. Repeat hits do not compound — this is deliberate, so a single
rule firing 100 times does not drown out other signals.

```yaml
factors:
  AML-001: 0.30   # suspected gambling exposure
  AML-002: 0.20   # merchant business purpose mismatch
  AML-003: 0.15   # ownership / relationship linkage
  AML-004: 0.10   # inconsistent payment description
  AML-005: 0.15   # activity anomaly (velocity)
  AML-006: 0.10   # incomplete documentation

thresholds:
  low: 0.30
  medium: 0.55
  high: 0.75
```

configs/detection_rules.yaml

```yaml
rules:
  AML-001: {enabled: true, description: "E-wallet to suspected gambling-linked company"}
  AML-002: {enabled: true, description: "E-commerce merchant business purpose mismatch"}
  AML-003: {enabled: true, description: "Shared ownership with suspected entity"}
  AML-004: {enabled: true, description: "Inconsistent payment description vs. business"}
  AML-005: {enabled: true, description: "Unusual transaction velocity"}
  AML-006: {enabled: true, description: "Incomplete supporting documentation"}
```

---

10. Quick Start

```bash
# 1. seed the database (deterministic)
python -m scripts.seed

# 2. run the end-to-end pipeline
#    (ingest → validate → detect → score → case → STR)
python -m scripts.run_pipeline

# 3. start the API + dashboard
uvicorn aml_engine.api.main:app --reload

# 4. open
#    http://localhost:8000/          — dashboard
#    http://localhost:8000/docs      — interactive API
#    http://localhost:8000/metrics   — Prometheus
```

Expected result after running:

· data/aml.db populated with 3 companies and ~265 transactions
  (30 days of baseline + a suspicious cluster).
· 6 findings per suspicious transaction.
· C-GAMB-001 classified as HIGH.
· One investigation case created.
· One STR draft at data/reports/CASE-XXXXXXXX.json.

---

11. Running the Full Stack

```bash
docker compose up --build
```

Services:

Service Port Purpose
db 5432 PostgreSQL 16 + pgvector
redis 6379 Celery broker + cache
api 8000 FastAPI + dashboard
worker — Celery worker (pipeline + STR tasks)
mcp — FastMCP server (stdio)

The API container auto-seeds the database and runs the pipeline on first boot.

---

12. Detection Rules

Every rule returns one of three statuses: REVIEW_REQUIRED, NO_FINDING,
INSUFFICIENT_DATA. No rule ever returns a guilt classification.

Rule ID Description Signals observed Weight Source file
AML-001 E-wallet → suspected gambling-linked company Destination company has suspected_gambling_link = true 0.30 detection/gambling_indicators.py
AML-002 E-commerce merchant business purpose mismatch Payment purpose contradicts declared business type 0.20 detection/merchant_mismatch.py
AML-003 Shared ownership with suspected gambling-linked entity Same owner_id between a company and a suspected entity 0.15 detection/ownership_link.py
AML-004 Inconsistent payment description Purpose text contradicts source entity role 0.10 detection/purpose_consistency.py
AML-005 Unusual transaction velocity Count or volume breaches configurable threshold within a window 0.15 detection/unusual_activity.py
AML-006 Incomplete supporting documentation Required fields (transaction_reference, transaction_purpose) are missing 0.10 detection/documentation_completeness.py

Evidence shape

Every finding carries a JSON evidence dict. Example (AML-002):

```json
{
  "declared_business": "groceries",
  "payment_purpose": "invoice",
  "allowed_business_for_purpose": ["e-commerce", "wholesale", "retail"]
}
```

Why INSUFFICIENT_DATA is a first-class status

If the engine cannot see enough context (missing company record, absent purpose
field, empty history), it does not silently return NO_FINDING. It returns
INSUFFICIENT_DATA so the gap can be closed upstream. This prevents false
negatives caused by missing enrichment.

---

13. Risk Scoring

Formula

```
score = min(1.0, Σ weight(rule_id) for rule_id in distinct(REVIEW_REQUIRED rules))
```

Classification

Score range Classification
< 0.30 MINIMAL
0.30 – 0.55 LOW
0.55 – 0.75 MEDIUM
≥ 0.75 HIGH

Explanation block

Every RiskResult.explanation contains:

```json
{
  "rule_hits": [
    {"rule_id": "AML-001", "weight": 0.30, "evidence": {...}},
    {"rule_id": "AML-003", "weight": 0.15, "evidence": {...}}
  ],
  "summary": "Score 0.45 from 4 finding(s).",
  "disclaimer": "Review priority only; not a legal determination."
}
```

Worked example (demo seed)

Rule hits for C-GAMB-001 Weight
AML-001 (gambling exposure) 0.30
AML-002 (business mismatch) 0.20
AML-003 (shared ownership) 0.15
AML-004 (purpose inconsistency) 0.10
AML-006 (missing documents) 0.10
Total 0.85 → HIGH

C-ECOM-002 (co-owned, receives funds):

Rule hits Weight
AML-002 0.20
AML-003 0.15
AML-006 0.10
Total 0.45 → LOW

The distinction is critical: C-ECOM-002 is LOW, not HIGH, even though it
receives funds from a HIGH entity — because the shared-ownership signal is only
one factor, not a verdict on the receiving entity.

---

14. Data Models

Transaction (domain)

```python
@dataclass
class Transaction:
    transaction_id: str
    source_account: str
    destination_account: str
    amount: Decimal
    currency: str
    transaction_time: datetime
    payment_channel: str
    transaction_reference: Optional[str] = None
    merchant_id: Optional[str] = None
    transaction_purpose: Optional[str] = None
```

Company (domain)

```python
@dataclass
class Company:
    company_id: str
    company_name: str
    registration_number: Optional[str] = None
    business_type: Optional[str] = None
    merchant_id: Optional[str] = None
    risk_status: str = "UNASSESSED"
    suspected_gambling_link: bool = False
    owner_id: Optional[str] = None
```

Persisted tables

Table Purpose
transactions Normalized transaction records
companies Company / merchant registry
detection_findings Per-rule outputs (JSON evidence)
risk_assessments Score, classification, explanation
investigation_cases Case lifecycle
audit_logs Immutable audit trail
users Auth (bcrypt hash, roles)
evidence_embeddings pgvector embeddings for evidence retrieval

---

15. REST API

Base URL: http://localhost:8000. Full interactive schema at /docs.

Health

Method Path Auth Description
GET /health — Liveness probe

Authentication

Method Path Auth Description
POST /auth/bootstrap?username=&password= — Create first admin (only if no users)
POST /auth/login — Returns access_token

Transactions

Method Path Auth Description
GET /transactions — List all
POST /transactions — Create (validated)
GET /transactions/{id} — Get by ID

Alerts

Method Path Auth Description
GET /alerts — All REVIEW_REQUIRED findings
GET /alerts/entity/{id} — Findings for entity

Investigations

Method Path Auth Description
GET /investigations — List cases
GET /investigations/{id} — Get case
POST /investigations/{id}/notes — Add investigator note
POST /investigations/{id}/close — Close with decision

Evidence

Method Path Auth Description
POST /evidence/{case_id}/upload JWT Upload PDF/DOCX/HTML, extract + embed
GET /evidence/{case_id}/search?q=&k= JWT Semantic search (pgvector)

Jobs (Celery)

Method Path Auth Description
POST /jobs/run-pipeline JWT Enqueue full pipeline
POST /jobs/generate-str?case_id=&entity_id= JWT Enqueue STR generation

Dashboard

Method Path Description
GET /api/dashboard/summary KPI snapshot
GET /api/dashboard/trends?days=30 Daily counts, amounts, alerts
GET /api/dashboard/risk-distribution Counts per classification
GET /api/dashboard/top-entities?limit=8 Ranked risk entities
GET /api/dashboard/recent-alerts?limit=20 Latest REVIEW_REQUIRED
GET /api/dashboard/flow-graph Node/edge graph for network view
GET /api/dashboard/insights Rule-derived narrative panel
GET /api/dashboard/entity/{id} Full drill-down
GET /api/dashboard/stream Server-Sent Events stream (live alerts)

Example: end-to-end via curl

```bash
# Bootstrap admin
curl -X POST "http://localhost:8000/auth/bootstrap?username=admin&password=s3cret"

# Get token
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"s3cret"}' | jq -r .access_token)

# Create a transaction
curl -X POST http://localhost:8000/transactions \
  -H "Content-Type: application/json" \
  -d '{
    "transaction_id": "TX-DEMO-1",
    "source_account": "EWALLET-X",
    "destination_account": "C-GAMB-001",
    "amount": 500,
    "currency": "MYR",
    "transaction_time": "2026-12-09T10:00:00",
    "payment_channel": "ewallet_transfer",
    "transaction_purpose": "top up"
  }'

# Re-run pipeline in the background
curl -X POST http://localhost:8000/jobs/run-pipeline \
  -H "Authorization: Bearer $TOKEN"
```

---

16. Interactive Dashboard

The dashboard is served at http://localhost:8000/ — pure static assets,
no build step.

Panels

Tab Contents
Overview KPI bento (transactions, alerts, avg risk, cases), 30-day trend chart, risk donut, insights, top entities
Alerts Live SSE feed of new REVIEW_REQUIRED findings
Cases Investigation cases with filter-by-entity
Network Force-directed fund-flow graph (drag, zoom, click to drill)

Interactions

Gesture Action
⌘K / Ctrl+K Command palette
G then D Go to Overview
G then A Go to Alerts
G then C Go to Cases
G then N Go to Network
R Refresh all data
⇧T Toggle theme
? Shortcuts help
Esc Close palette / slide-over
Click entity / node Open drill-down slide-over

Live updates

· SSE at /api/dashboard/stream pushes:
  · init — full summary snapshot on connect
  · finding — each new REVIEW_REQUIRED finding
  · tick — refreshed summary every 3 seconds
· A 30-second poll is also active as fallback.

Theme

Dark by default. Respects prefers-color-scheme on first load. Selection
persisted to localStorage under aml-theme.

---

17. MCP Server

Exposes read-only tools to LLM agents via FastMCP.

```bash
python -m aml_engine.mcp_server.server
```

Available tools

Tool Description
list_alerts() All REVIEW_REQUIRED findings
entity_risk(entity_id) Latest risk assessment
search_evidence(case_id, query, top_k) pgvector semantic search
list_cases() All investigation cases
transaction_for_account(account, limit) Recent transactions for account

Example client

```python
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

params = StdioServerParameters(command="python", args=["-m", "aml_engine.mcp_server.server"])
async with stdio_client(params) as (r, w):
    async with ClientSession(r, w) as s:
        await s.initialize()
        alerts = await s.call_tool("list_alerts", {})
        print(alerts)
```

Design note: MCP tools are read-only. Writes (case creation, notes,
STR submission) must go through authenticated API endpoints so that
audit_logs capture the actor.

---

18. Background Workers

```bash
celery -A aml_engine.workers.celery_app.celery_app worker -l info
```

Task Trigger Purpose
aml.run_pipeline POST /jobs/run-pipeline Full ingest → detect → score → case
aml.generate_str POST /jobs/generate-str Regenerate STR draft for a case

Tasks use tenacity retries with exponential backoff (max_retries=3,
countdown=10). Redis is the broker and backend.

---

19. Semantic Evidence Retrieval

Components

· evidence_embeddings table with vector(384) column (pgvector).
· retrieval/embedder.py — default DeterministicEmbedder (hash-based,
  unit-normalized). Pluggable — swap by setting AML_EMBEDDING_PROVIDER.
· retrieval/service.py — index_evidence() + search_evidence() using
  pgvector's cosine_distance.

Usage

```bash
# Upload a PDF as evidence
curl -X POST http://localhost:8000/evidence/CASE-ABC123/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@suspicious_invoice.pdf"

# Semantic search within that case
curl "http://localhost:8000/evidence/CASE-ABC123/search?q=invoice+for+gambling+topup&k=5" \
  -H "Authorization: Bearer $TOKEN"
```

Production embedding

The deterministic embedder is a placeholder for testing and demos — it
produces stable but semantically shallow vectors. For production:

1. Set AML_EMBEDDING_PROVIDER=openai (or ollama, sentence_transformers).
2. Implement a matching class in retrieval/embedder.py exposing
   .embed(text) -> list[float].
3. Update get_embedder() to return it based on the env var.

The search_evidence() interface is unchanged. pgai (ai.embedding(...) in
SQL) can replace the Python embedder entirely if your Postgres has pgai — the
table schema is compatible.

---

20. Authentication & Security

Concern Implementation
Password hashing bcrypt (bcrypt==5.0.0)
Tokens PyJWT HS256, expiry from AML_JWT_TTL_SECONDS
Roles roles column, comma-separated (admin, analyst)
Protected endpoints Depends(require_user)
Audit All case mutations log to audit_logs
SQL injection SQLAlchemy ORM parameterization
Secret rotation AML_JWT_SECRET env var; TTL-limited tokens

Production checklist

☐ Set a strong random AML_JWT_SECRET (≥ 32 bytes).
☐ Set AML_ENV=production (disables verbose logging).
☐ Serve behind TLS termination (reverse proxy / ALB).
☐ Rotate secrets on a schedule.
☐ Enable row-level audit DB (append-only).
☐ Restrict /metrics to internal network.

---

21. Observability

Structured logs

structlog emits JSON to stdout. Every request, detection, and case change is
logged with a consistent schema:

```json
{
  "event": "case_created",
  "case_id": "CASE-9A2F1B",
  "entity_id": "C-GAMB-001",
  "level": "info",
  "timestamp": "2026-12-09T08:14:23.011Z"
}
```

Prometheus metrics

Scraped from /metrics.

Metric Type Labels
aml_http_requests_total Counter method, path, status
aml_http_request_seconds Histogram method, path
aml_findings_total Counter rule_id
aml_cases_created_total Counter —

Suggested alerts

· rate(aml_findings_total[5m]) > 10 — alert surge.
· histogram_quantile(0.95, aml_http_request_seconds) > 1 — slow API.
· rate(aml_http_requests_total{status=~"5.."}[5m]) > 0 — errors.

---

22. End-to-End Workflow

```mermaid
sequenceDiagram
    participant S as E-Wallet / E-Commerce
    participant I as Ingestion
    participant V as Validation
    participant A as Analysis (NetworkX)
    participant D as Detection Engine
    participant R as Risk Engine
    participant C as Case Manager
    participant O as Compliance Officer
    participant API as /api/dashboard

    S->>I: Transaction records
    I->>V: Raw records
    V->>A: Validated transactions
    A->>D: Graph + entity findings
    D->>R: REVIEW_REQUIRED findings
    R->>C: Risk assessment (score + explanation)
    C->>O: Investigation case + STR draft
    O->>C: Review, notes, decision
    C-->>API: Live SSE feed
    API-->>O: Dashboard view
```

Step-by-step

1. Ingest — loaders normalize records to the Transaction dataclass.
2. Validate — Pydantic enforces currency, amount, time.
3. Analyze — NetworkX graph built; entity resolution identifies shared owners.
4. Detect — 6 rules evaluated per transaction; each returns a Finding.
5. Score — weights summed over distinct rule hits; classification assigned.
6. Escalate — HIGH / MEDIUM entities create cases + STR drafts.
7. Review — officer inspects via dashboard / API, adds notes, closes.
8. Audit — every mutation lands in audit_logs.
9. Report — STR draft (JSON / text) available for submission.

---

23. Running Tests

```bash
# All tests
pytest -q

# Unit only
pytest tests/unit -q

# Integration (SQLite, isolated per test)
pytest tests/integration -q

# Functional scenario (wallet → gambling → co-owned e-commerce)
pytest tests/functional -q

# Coverage
pytest --cov=aml_engine --cov-report=term-missing
```

Coverage by area

Area Tests
Validation tests/unit/test_validation.py
Detection rules (all 6) tests/unit/test_rules.py
Risk scoring tests/unit/test_risk.py
Graph analysis tests/unit/test_flow.py
Entity resolution tests/unit/test_entity_resolution.py
Auth (bcrypt + JWT) tests/unit/test_auth.py
Embedder tests/unit/test_embedder.py
Document extraction tests/unit/test_documents.py
Pipeline integration tests/integration/test_pipeline.py
API endpoints tests/integration/test_api.py, test_api_auth.py
Dashboard endpoints + static tests/integration/test_dashboard.py
End-to-end scenario tests/functional/test_scenarios.py

pgvector tests

pgvector integration tests are skipped when SQLite is in use, because
SQLite has no vector type. Run against Postgres:

```bash
export AML_PG_TEST=1
export AML_DATABASE_URL="postgresql+psycopg://aml:aml@localhost:5432/aml"
pytest tests -q
```

---

24. Deployment

Docker (single-node)

```bash
docker compose up --build -d
```

Production considerations

Concern Recommendation
Database Managed Postgres (RDS / Cloud SQL) with automated backups
Secrets AWS Secrets Manager / Vault — not .env in production
TLS Terminate at ALB / Nginx; forward X-Forwarded-*
Reverse proxy Nginx / Caddy in front of uvicorn
Workers Separate Celery deployment; autoscale on queue depth
MCP Run in a private subnet; never publicly exposed
Metrics Scrape /metrics from inside VPC only
Backups Daily + PITR on Postgres; retain audit_logs ≥ 7 years
Logs Ship structured JSON to CloudWatch / Loki
Alerts PagerDuty on error rate and pipeline failures

Health check

```
GET /health → 200 {"status":"ok"}
```

Configure your load balancer to probe this endpoint.

Zero-downtime migrations

```bash
alembic upgrade head   # always forward-only
```

---

25. Compliance Disclaimers

A suspected gambling link is not, by itself, evidence of illegal activity.

A company being linked to a suspected online gambling operator does not
establish that every transaction processed through its e-commerce account
represents gambling proceeds. The system is designed to surface review
signals, not to make legal determinations.

Every risk score is a review priority, not a verdict.
The disclaimer field is embedded in every RiskResult.explanation and
preserved through the STR draft generation pipeline.

Final AML determinations are made by compliance officers.
The system flags, it does not adjudicate. All case close decisions are
recorded with the officer's decision field and are auditable via
audit_logs.

Regulatory alignment

The design follows the FATF Recommendations' emphasis on risk-based
approach, customer due diligence, and record keeping. It supports:

· FATF Rec. 10 — CDD (entity resolution, ownership links).
· FATF Rec. 11 — Record keeping (audit logs, immutable findings).
· FATF Rec. 20 — STR reporting (draft generator).
· BNM AML/CFT Policy — Malaysian STR draft output format.

This repository is not a certified AML product. It is an open engineering
foundation for compliance teams to extend.

---

26. Troubleshooting

ModuleNotFoundError: No module named 'aml_engine'

```bash
pip install -e .
# or explicitly add src to PYTHONPATH
export PYTHONPATH=src:$PYTHONPATH
```

sqlite3.OperationalError: no such table

The engine creates tables on startup via init_db(). If running the pipeline
outside the API, make sure the config points to a writable path:

```bash
export AML_DATABASE_URL="sqlite:///./data/aml.db"
mkdir -p data
```

psycopg.OperationalError: connection refused

```bash
docker compose up -d db
until pg_isready -h localhost -p 5432; do sleep 1; done
alembic upgrade head
```

pgvector extension not found

The pgvector/pgvector:pg16 image is required. If you're on stock
postgres:16, install postgresql-16-pgvector and run:

```sql
CREATE EXTENSION vector;
```

Dashboard shows "reconnecting…"

The SSE stream is behind a proxy. Ensure X-Accel-Buffering: no is forwarded
(the app sets it) and that the proxy doesn't buffer text/event-stream.

Error: invalid token

· Check the token hasn't expired (AML_JWT_TTL_SECONDS).
· Check AML_JWT_SECRET matches between the issuing and verifying processes
  (API and workers share the same secret).

Celery worker sees no tasks

```bash
celery -A aml_engine.workers.celery_app.celery_app inspect registered
```

If empty, verify include=["aml_engine.workers.tasks"] in
workers/celery_app.py and that the worker is pointed at the same Redis.

Tests fail with "unable to open database file"

Ensure the fixture's tmpdir is writable. On some CI runners, /tmp needs
chmod +x. Alternatively, set:

```bash
export TMPDIR=$PWD/.pytest_tmp && mkdir -p $TMPDIR
```

---

27. Roadmap

v0.4 (current — scoped)

☑ Six detection rules (AML-001 → AML-006)
☑ Explainable weighted risk scoring
☑ FastAPI + dashboard + SSE live alerts
☑ pgvector evidence retrieval
☑ JWT auth
☑ Prometheus metrics
☑ FastMCP server
☑ Celery workers
☑ Deterministic seeder with 30-day history

v0.5 (planned)

☐ Real embedding provider (sentence-transformers / Ollama)
☐ PDF STR rendering via reportlab / weasyprint
☐ NetworkX graph export to GEXF / GraphML
☐ Rule configuration UI (hot-reload from detection_rules.yaml)

v0.6

☐ Multi-tenancy (org_id scoping)
☐ Role-based access control enforcement per endpoint
☐ Row-level security in Postgres
☐ Webhook notifications on HIGH alerts
☐ Slack / Teams integration

v1.0

☐ ML-assisted feature scoring (auxiliary, never a final verdict)
☐ Full audit export to S3 with signed manifests
☐ Disaster-recovery playbook + chaos tests
☐ SOC 2 evidence collection

---

28. Contributing

Development workflow

```bash
# Branch from main
git checkout -b feat/aml-007-layering

# Install dev deps
pip install -e ".[dev]"

# Run tests before committing
pytest -q

# Lint (not enforced, but expected)
python -m compileall src/
```

Adding a new detection rule

1. Create src/aml_engine/detection/<rule_name>.py.
2. Subclass BaseAMLRule, set rule_id = "AML-XXX".
3. Implement evaluate(self, transaction, context) -> dict returning
   {"rule_id", "status", "transaction_id", "entity_id", "evidence"}.
4. Register in scripts/run_pipeline.py and any other caller of
   DetectionEngine(rules).
5. Add weight to configs/risk_weights.yaml.
6. Add entry to configs/detection_rules.yaml.
7. Add unit test to tests/unit/test_rules.py.
8. Document in docs/detection_rules.md.

Code style

· Type hints on all public functions.
· dataclasses for domain objects; Pydantic only at boundaries.
· No print() — use get_logger(__name__).
· No bare except: — always name the exception.

Commit messages

feat:, fix:, docs:, test:, refactor: (Conventional Commits).

Before opening a PR

☐ pytest -q passes.
☐ No secrets in diffs (.env, .db).
☐ Docs updated if the public API changes.

---

29. License

Internal. All rights reserved unless separately negotiated.

Contact: (replace with your compliance/engineering POC)

---

<p align="center">
  <sub>Built with discipline, not hand-waving. Every finding is auditable.</sub>
</p>
