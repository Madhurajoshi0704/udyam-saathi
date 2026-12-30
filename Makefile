.PHONY: db migrate ingest api test web
db:        ; docker compose up -d db
migrate:   ; cd apps/api && python -m app.db.migrate
ingest:    ; cd apps/api && python -m app.ledger.ingest
api:       ; cd apps/api && uvicorn app.main:app --reload --port 8000
test:      ; cd apps/api && python -m pytest -q
web:       ; cd apps/web && npm run dev
