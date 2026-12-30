from app.ledger.ingest import BUNDLED, RECORDS_DIR, bundle_text, load_files


def test_bundled_copy_matches_yaml():
    # Vercel deploys only apps/api, so the API ships a JSON copy of data/ledger/records.
    expected = bundle_text(load_files(RECORDS_DIR))
    assert BUNDLED.read_text(encoding="utf-8") == expected, "run: python -m app.ledger.ingest --bundle"
