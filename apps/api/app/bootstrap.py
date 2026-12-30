"""First-start setup for hosted deployments (Vercel + Neon), where nobody runs
`python -m app.db.migrate` or `python -m app.ledger.ingest` by hand.

When AUTO_SETUP=true, the API runs this once per server start:
1. apply any new migration files (safe to repeat; see app/db/migrate.py)
2. load the Rule Ledger, but only if it changed since the last load

Both steps hold the same database lock, so two servers starting together
take turns instead of colliding. Locally you keep running the two commands
from the README; AUTO_SETUP stays off.
"""
import hashlib
import logging

from app.db.migrate import apply_pending
from app.db.session import tx
from app.ledger.ingest import RECORDS_DIR, bundle_text, load_bundled, load_files, write_records

log = logging.getLogger("udyamsaathi.bootstrap")


def run() -> None:
    # The YAML folder exists in a full checkout; a Vercel function only has the bundled copy.
    records = load_files(RECORDS_DIR) if RECORDS_DIR.is_dir() else load_bundled()
    fingerprint = hashlib.sha256(bundle_text(records).encode()).hexdigest()
    with tx() as conn:
        applied = apply_pending(conn)
        row = conn.execute("SELECT value FROM app_meta WHERE key = 'ledger_sha256'").fetchone()
        if row and row["value"] == fingerprint:
            log.info("setup: migrations %s, ledger unchanged", applied or "up to date")
            return
        write_records(conn, records)
        conn.execute(
            """INSERT INTO app_meta (key, value) VALUES ('ledger_sha256', %s)
               ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()""",
            (fingerprint,),
        )
    log.info("setup: migrations %s, loaded %d ledger records", applied or "up to date", len(records))
