# Development guide

## Prerequisites
Python 3.12+, Node 22+, PostgreSQL 16 with pgvector (or Docker).

## Backend
```bash
cd backend
pip install -e ".[dev]"
export DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/versionproof
alembic upgrade head
python scripts/seed.py            # synthetic corpus + evaluation dataset
uvicorn app.main:app --reload
```
Tests: `pytest -q` (unit) · `TEST_DATABASE_URL=... pytest -q` (unit + integration).
The integration fixture downgrades to base and upgrades to head once per session, then
truncates all tables per test. Lint/format: `ruff check app tests && ruff format app tests`.

## Retrieval latency bench (B vs C)
Measures retrieval-only latency for mode B (hybrid, `enforce_version=False`) and mode C
(hybrid, `enforce_version=True` through `retrieve_with_exclusions`, including the second pass
that builds the excluded list). No LLM is called and no `EvaluationRun` is persisted.

Prerequisites: PostgreSQL+pgvector migrated and seeded (`alembic upgrade head`,
`python scripts/seed.py`), and `EMBEDDING_PROVIDER=hashed`. Missing chunk embeddings are indexed
before timing starts.

```bash
cd backend
EMBEDDING_PROVIDER=hashed python scripts/bench_retrieval.py \
  --dataset data/evaluation/synthetic_v1.json --top-k 5
```

`--dataset` accepts a path or a file name in `data/evaluation` (`synthetic_v1.json` also works as
`synthetic_v1`). The script exits with a clear error when the file is missing or invalid. p95 is
the nearest-rank percentile (`ceil(0.95 * n) - 1` over ascending samples); values are printed in
milliseconds with 2 decimals.

Example output format (`<...>` are placeholder values, not measured results):

```
dataset: /path/to/data/evaluation/synthetic_v1.json (nimbus-synthetic:1, <n> questions)
embedding: model=hashed-bow-v1 (embedded=<n>, skipped=<n>)
mode                               questions   mean_ms    p50_ms    p95_ms    min_ms    max_ms
B hybrid unconstrained                     <n>     <mean>     <p50>     <p95>     <min>     <max>
C hybrid version-constrained               <n>     <mean>     <p50>     <p95>     <min>     <max>
```

This is a local timing measurement on the machine/database it runs on, not an official CI result.

## Frontend
```bash
cd frontend && npm install && npm run dev   # NEXT_PUBLIC_API_URL defaults to http://localhost:8000
```
Server components fetch through `API_INTERNAL_URL` (docker network); client components through
`NEXT_PUBLIC_API_URL`.

## Adding a product or documents
Write a JSON fixture (see `data/synthetic/nimbus-crm/nimbus-docs.json`) or Markdown files with
front matter. Required fields: `product`, `external_id`, `title`. Register releases once per
fixture under `releases`; refer to them by label in `effective_from`/`effective_to`.

## Migrations
`alembic revision --autogenerate -m "..."` then review: add `CREATE EXTENSION IF NOT EXISTS
vector` for fresh databases and `DROP TYPE` statements for enums in `downgrade()`.
