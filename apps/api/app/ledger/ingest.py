"""Load data/ledger/records/*.yaml into Postgres and (re)build search chunks.

Run:  python -m app.ledger.ingest
- validates each file against LedgerRecord (fails loudly)
- upserts into rule_records by (record_key, version)
- rebuilds one rule_chunk per language for each usable record
"""
import json
import sys
from pathlib import Path

import yaml
from psycopg import Connection
from pydantic import ValidationError

from app.db.session import close_pool, tx
from app.ledger.models import LedgerRecord
from app.services.embeddings import get_embedder

ROOT = Path(__file__).resolve().parents[4]
RECORDS_DIR = ROOT / "data" / "ledger" / "records"

COLUMNS = [
    "record_key", "version", "kind", "topic", "jurisdiction", "status",
    "title_en", "title_mr", "title_hi", "summary_en", "summary_mr", "summary_hi",
    "facts", "applicability", "source_url", "source_title", "source_issuer", "source_doc_ref",
    "source_published_on", "source_excerpt", "source_sha256", "effective_from", "effective_to",
    "last_verified_on", "meta",
]


# A JSON copy of the YAML records that ships inside the API package. Hosts that deploy
# only apps/api (Vercel) cannot see data/ at runtime, so app/bootstrap.py loads this
# copy. Regenerate it with:  python -m app.ledger.ingest --bundle
# (tests/test_ledger_bundle.py fails if you forget).
BUNDLED = Path(__file__).parent / "bundled_records.json"


class LedgerError(Exception):
    pass


def load_files(directory: Path = RECORDS_DIR) -> list[LedgerRecord]:
    records, errors = [], []
    for f in sorted(directory.glob("*.yaml")):
        try:
            records.append(LedgerRecord.model_validate(yaml.safe_load(f.read_text(encoding="utf-8"))))
        except (ValidationError, ValueError) as e:
            errors.append(f"{f.name}: {e}")
    if errors:
        raise LedgerError("Ledger validation failed:\n" + "\n".join(errors))
    return records


def bundle_text(records: list[LedgerRecord]) -> str:
    return json.dumps([r.model_dump(mode="json") for r in records], ensure_ascii=False, indent=1) + "\n"


def load_bundled() -> list[LedgerRecord]:
    return [LedgerRecord.model_validate(d) for d in json.loads(BUNDLED.read_text(encoding="utf-8"))]


def chunk_text(rec: dict, lang: str) -> str:
    return f"{rec[f'title_{lang}']}. {rec[f'summary_{lang}']} {rec['source_title']}."


def ingest(directory: Path = RECORDS_DIR) -> int:
    records = load_files(directory)
    with tx() as conn:
        write_records(conn, records)
    return len(records)


def write_records(conn: Connection, records: list[LedgerRecord]) -> None:
    """Upsert each record and rebuild its search chunks, inside the caller's transaction.

    Everything goes in a few batches. The live API and its database are on different
    continents, so one query per row made the first start slower than Vercel's 30 s limit."""
    embedder = get_embedder()
    reviewers = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM reviewers").fetchall()}
    rows = []
    for r in records:
        if r.reviewer_name and r.reviewer_name not in reviewers:
            raise LedgerError(f"{r.record_key}: reviewer '{r.reviewer_name}' is not in the reviewers table")
        row = r.model_dump(mode="json")
        rows.append([json.dumps(row[c]) if c in ("facts", "applicability", "meta") else row[c] for c in COLUMNS]
                    + [reviewers.get(r.reviewer_name)])
    cols = ", ".join(COLUMNS + ["reviewer_id"])
    ph = ", ".join(["%s"] * (len(COLUMNS) + 1))
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in COLUMNS[2:] + ["reviewer_id"])
    with conn.cursor() as cur:
        cur.executemany(
            f"INSERT INTO rule_records ({cols}) VALUES ({ph}) "
            f"ON CONFLICT (record_key, version) DO UPDATE SET {updates}, updated_at = now()",
            rows,
        )
        ids = {(x["record_key"], x["version"]): x["id"]
               for x in cur.execute("SELECT id, record_key, version FROM rule_records").fetchall()}
        cur.execute("DELETE FROM rule_chunks WHERE record_id = ANY(%s)", ([ids[r.record_key, r.version] for r in records],))
        chunks = []
        for r in records:
            if r.status in ("approved", "in_review"):
                for lang in ("en", "mr", "hi"):
                    text = chunk_text(r.model_dump(), lang)
                    chunks.append((ids[r.record_key, r.version], lang, text, embedder.embed(text)))
        cur.executemany("INSERT INTO rule_chunks (record_id, lang, text, embedding) VALUES (%s, %s, %s, %s)", chunks)


if __name__ == "__main__":
    import psycopg

    if sys.argv[1:] == ["--bundle"]:
        BUNDLED.write_text(bundle_text(load_files()), encoding="utf-8")
        raise SystemExit(f"wrote {BUNDLED.name}")

    from app.core.config import get_settings

    try:
        psycopg.connect(get_settings().database_url, connect_timeout=3).close()
    except psycopg.OperationalError as e:
        raise SystemExit(f"Could not connect to the database at DATABASE_URL.\n{e}")
    try:
        n = ingest(Path(sys.argv[1]) if len(sys.argv) > 1 else RECORDS_DIR)
    except LedgerError as e:
        raise SystemExit(str(e))
    close_pool()
    print(f"ingested {n} records")
