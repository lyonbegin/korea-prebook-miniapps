#!/usr/bin/env python3
"""Import the already-saved GitHub Pages catalog into the existing UNNI PostgreSQL schema."""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.metadata_ingest import ingest_saved_catalog_snapshot


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--details-dir", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    pool = await asyncpg.create_pool(
        dsn=os.environ["DATABASE_URL"],
        min_size=1,
        max_size=4,
        command_timeout=60,
    )
    try:
        summary = await ingest_saved_catalog_snapshot(
            pool,
            catalog_path=args.catalog,
            details_dir=args.details_dir,
        )
    finally:
        await pool.close()

    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("SAVED_SNAPSHOT_IMPORT", json.dumps(summary, ensure_ascii=False), flush=True)

    if summary["after"]["events"] < summary["processed"]["events"]:
        raise SystemExit("Saved event rows failed PostgreSQL readback")
    if summary["after"]["event_options"] < summary["processed"]["event_options"]:
        raise SystemExit("Saved event options failed PostgreSQL readback")
    if summary["after"]["doctors"] < summary["processed"]["doctors"]:
        raise SystemExit("Saved doctor rows failed PostgreSQL readback")
    if summary["processed"]["events"] == 0 or summary["processed"]["event_options"] == 0:
        raise SystemExit("Saved snapshot import produced no event/option records")


if __name__ == "__main__":
    asyncio.run(main())
