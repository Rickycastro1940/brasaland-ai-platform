# `data/pipelines` folder

This folder groups **all data pipelines in the monorepo** related to the company: ingestion, ETL/ELT, cleaning, transformation, and loading into analytical or production systems.

Each subfolder or file under `data/pipelines/` should represent **one pipeline or job set** (for example `sales-etl`, `telemetry-stream`, `customer-segmentation`) and include the required configuration (scripts, orchestration, connectors, schemas, etc.).

- **Main purpose**: consolidate in one place the data movement and transformation logic that powers the company’s applications and analytics.
- **Recommendation**: document pipelines as you add them—their goal, data sources and sinks, dependencies, and how to run them in development, testing, and production.

## Knowledge retrieval

`rag.py` answers `POST /knowledge/query` from `docs/company-knowledge-base/` (allergens, waste, supplier ordering, Brasa Points). Those are the operational standards location managers search. Indexing is `data/process/rag.py` (collection `brasaland_kb`).

`BRASALAND_RAG_BACKEND=qdrant` runs hybrid search: dense cosine plus a BM25 sparse vector, fused with reciprocal rank fusion, then a cross-encoder re-rank. `COHERE_API_KEY` calls Cohere Rerank. With no key, the local pairwise scorer still returns a ranked shortlist. Design and env vars: [`docs/knowledge-rag.md`](../../docs/knowledge-rag.md).

```bash
python3 -m pytest tests/test_hybrid_retrieval.py tests/test_knowledge_query.py -q
```

## Public site snapshot

`public_site_snapshot.py` reads Brasaland's own static pages on `https://www.brasalandrestaurant.com` (home, menu, locations, Brasa Points, allergens). It writes JSON Lines and SQLite for Marketing's guest copy and a later knowledge load. It does not crawl other sites, log in, or replace `pipeline.py` (the weekly location cost and waste load).

Location ids in this snapshot are the labels printed on the public locations page. They are not the 14 `Location.id` values in `services/api/locations.py`.

## Demand forecast (inventory and loyalty)

`demand_forecast.py` builds 180 days of mocked hourly covers for the 14 Brasaland locations (Colombia in COP, Florida in USD). A scikit-learn `Ridge` model forecasts the next day's peak hour, beef/chicken/pork kilograms, produce kilograms, and expected Brasa Points on the physical stamp card. Local holidays and a simple temperature/rain feature change the forecast. It does not read a live POS or supplier invoice.

The central API exposes the same payload at `GET /forecasts/demand` (Bearer JWT).

```bash
python3 -m data.pipelines.demand_forecast --date 2026-11-09
python3 -m data.pipelines.demand_forecast --date 2026-11-09 --location co-med-centro
```

```bash
python3 -m data.pipelines.public_site_snapshot \
  --jsonl data/raw/public_site_snapshot.jsonl \
  --sqlite data/raw/public_site_snapshot.sqlite3
```

> _Spanish version: [README.es.md](./README.es.md)._
