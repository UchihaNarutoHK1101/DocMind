"""Index a local folder (default: the sample corpus) into Postgres + Qdrant.

    uv run python scripts/ingest_folder.py                      # in-process, prints a summary
    uv run python scripts/ingest_folder.py --enqueue            # one `sync` job for the worker
    uv run python scripts/ingest_folder.py --root data/sample_corpus --config configs/hybrid.yaml

Idempotent: a second run reports every file as "unchanged". Files removed from the folder are
deleted from the index.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from docmind.config import get_settings, load_config
from docmind.db.models import JobType
from docmind.db.session import get_sessionmaker
from docmind.ingestion.local_sync import get_or_create_local_source, plan_local_sync
from docmind.ingestion.pipeline import IngestRequest, build_pipeline_factory
from docmind.worker.jobs import SyncPayload, enqueue


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("data/sample_corpus"))
    parser.add_argument("--config", default=None, help="configs/<name>.yaml (default: env)")
    parser.add_argument("--enqueue", action="store_true", help="enqueue a sync job instead")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    settings = get_settings()
    config = load_config(args.config or settings.docmind_config)
    sessions = get_sessionmaker()

    with sessions() as session:
        source = get_or_create_local_source(session, args.root)
        if args.enqueue:
            job = enqueue(session, JobType.SYNC, SyncPayload(source_id=source.id))
            session.commit()
            print(f"enqueued sync job {job.id} for source {source.id} ({args.root})")
            return 0
        plan = plan_local_sync(session, source, args.root)
        source_id = source.id
        session.commit()

    factory = build_pipeline_factory(config, settings)
    counts = {"indexed": 0, "unchanged": 0, "failed": 0}
    chunks = 0
    started = time.perf_counter()
    for f in plan.files:
        with sessions() as session:
            t0 = time.perf_counter()
            try:
                res = factory(session).ingest(
                    IngestRequest(
                        source_id=source_id,
                        external_id=f.file.external_id,
                        filename=f.file.path.name,
                        data=f.file.path.read_bytes(),
                        department_id=f.department_id,
                        visibility=f.file.visibility,
                        title=f.title,
                        series=f.series,
                    )
                )
            except Exception as exc:
                counts["failed"] += 1
                print(f"FAILED    {f.file.external_id}: {exc}")
                continue
            counts[res.status] += 1
            chunks += res.chunk_count
            ms = (time.perf_counter() - t0) * 1000
            print(
                f"{res.status:<9} v{res.version} {res.chunk_count:>3} chunks {ms:6.0f} ms  "
                f"{f.file.external_id}"
            )
    for doc_id in plan.removed:
        with sessions() as session:
            factory(session).delete(doc_id)
            print(f"deleted   {doc_id}")
    took = time.perf_counter() - started
    print(
        f"\n{len(plan.files)} files -> {counts['indexed']} indexed, {counts['unchanged']} "
        f"unchanged, {counts['failed']} failed, {len(plan.removed)} deleted; {chunks} chunks "
        f"in {config.collection_name}; {took:.1f}s"
    )
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
