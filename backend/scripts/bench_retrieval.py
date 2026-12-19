"""Measure retrieval-only latency (mean/p50/p95/min/max) for modes B and C.

    EMBEDDING_PROVIDER=hashed python scripts/bench_retrieval.py \\
        --dataset data/evaluation/synthetic_v1.json --top-k 5

Mode B is hybrid retrieval with ``enforce_version=False``. Mode C is hybrid retrieval with
``enforce_version=True`` through ``retrieve_with_exclusions`` (including its second pass).
No LLM is called and no EvaluationRun is persisted.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.embeddings.indexer import build_embeddings
from app.embeddings.providers import get_embedding_provider
from app.evaluation.latency_stats import summarize_latencies_ms
from app.retrieval.factory import build_retriever
from app.retrieval.interfaces import RetrievalFilters
from app.retrieval.service import retrieve_with_exclusions

REPO_ROOT = Path(__file__).resolve().parents[2]
EVALUATION_DIR = REPO_ROOT / "data" / "evaluation"


def resolve_dataset_path(value: str) -> Path:
    """Resolve a dataset path or file name inside ``data/evaluation``."""
    candidates = [Path(value), REPO_ROOT / value, EVALUATION_DIR / value]
    if not value.endswith(".json"):
        candidates.extend([EVALUATION_DIR / f"{value}.json", Path(f"{value}.json")])
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    sys.exit(f"dataset not found: {value!r} (pass a path or a file name in {EVALUATION_DIR})")


def load_dataset(path: Path) -> tuple[dict, list[dict]]:
    """Read and validate an evaluation dataset JSON file."""
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        sys.exit(f"invalid dataset {path}: malformed JSON ({exc})")
    except OSError as exc:
        sys.exit(f"invalid dataset {path}: {exc}")
    if not isinstance(spec, dict):
        sys.exit(f"invalid dataset {path}: top-level JSON value must be an object")
    records = spec.get("records")
    if not isinstance(records, list) or not records:
        sys.exit(f"invalid dataset {path}: 'records' must be a non-empty list")
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            sys.exit(f"invalid dataset {path}: record {index} must be an object")
        for field in ("question", "product"):
            value = record.get(field)
            if not isinstance(value, str) or not value.strip():
                sys.exit(
                    f"invalid dataset {path}: record {index} has invalid or missing {field!r}"
                )
        target = record.get("target_version")
        if target is not None and not isinstance(target, str):
            sys.exit(f"invalid dataset {path}: record {index} has invalid 'target_version'")
    return spec, records


def measure_mode(retriever, records: list[dict], *, enforce_version: bool, top_k: int):
    latencies_ms: list[float] = []
    for record in records:
        filters = RetrievalFilters(
            product_slug=record["product"],
            target_version=record.get("target_version"),
            enforce_version=enforce_version,
        )
        started = time.perf_counter()
        retrieve_with_exclusions(retriever, record["question"], filters, top_k)
        latencies_ms.append((time.perf_counter() - started) * 1000.0)
    return summarize_latencies_ms(latencies_ms)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default="synthetic_v1.json")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    if args.top_k < 1:
        sys.exit("--top-k must be >= 1")

    dataset_path = resolve_dataset_path(args.dataset)
    spec, records = load_dataset(dataset_path)
    label = f"{spec.get('name', dataset_path.stem)}:{spec.get('version', '?')}"
    print(f"dataset: {dataset_path} ({label}, {len(records)} questions)")

    with SessionLocal() as db:
        provider = get_embedding_provider()
        if provider is None:
            sys.exit(
                "modes B and C require an embedding provider; "
                "set EMBEDDING_PROVIDER=hashed (or another configured provider)"
            )
        index = build_embeddings(db, provider)
        print(
            f"embedding: model={index.model_id} "
            f"(embedded={index.embedded}, skipped={index.skipped})"
        )
        retriever = build_retriever(db, "hybrid")
        print(
            f"{'mode':34} {'questions':>9} {'mean_ms':>9} {'p50_ms':>9} "
            f"{'p95_ms':>9} {'min_ms':>9} {'max_ms':>9}"
        )
        for mode_label, enforce_version in (
            ("B hybrid unconstrained", False),
            ("C hybrid version-constrained", True),
        ):
            stats = measure_mode(
                retriever, records, enforce_version=enforce_version, top_k=args.top_k
            )
            print(
                f"{mode_label:34} {stats.count:9d} {stats.mean_ms:9.2f} "
                f"{stats.p50_ms:9.2f} {stats.p95_ms:9.2f} {stats.min_ms:9.2f} "
                f"{stats.max_ms:9.2f}"
            )


if __name__ == "__main__":
    main()
