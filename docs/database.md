# The database, in plain words

UdyamSaathi uses one **PostgreSQL** database with the **pgvector** extension.
Most of the schema is in one readable file, [`0001_init.sql`](../apps/api/app/db/migrations/0001_init.sql). The numbered files beside it add later changes.

## Five ideas you need

| Idea | What it means here |
|---|---|
| **Table** | Like a sheet in Excel. `users` has one row per woman, `rule_records` one row per rule. |
| **Primary key** | The unique id of a row. We use random UUIDs, so ids can't be guessed. |
| **Foreign key** (`REFERENCES`) | "This row belongs to that row." A product belongs to a user. |
| **`ON DELETE CASCADE`** | Delete the parent and its children go too. "Delete all my data" is one line: `DELETE FROM users WHERE id = …`. |
| **`CHECK`** | A rule the database enforces itself. Even buggy code can't save a row that breaks it. |

## The tables, grouped by job

**Who she is (private data)**
- `users`: a hash of her phone number (never the number itself), a hash of her PIN, her language, when she consented, and PIN lockout counters.
- `business_profiles`: what she makes, her district, expected sales, how much she can self-fund. One per user. This is what the rules engine reads.
- `interactions`: the text of what she said and what we answered. **Never audio.**

- `otp_requests`: one-time codes sent by SMS, with their expiry and number of tries.

**The Rule Ledger (public facts)**
- `rule_records`: every rule, scheme, procedure and contact, with its official source link, the exact source sentence, when it takes effect, and who checked it, if anyone has.
  - `facts` holds the machine values (for example `registration_max_turnover_inr: 15000000`). The rules engine reads its limits and fees from here.
  - `applicability` holds the conditions the rules engine evaluates.
- `reviewers`: the real people who check records.
- `rule_chunks`: search copies of each record, one per language, with an `embedding` (a meaning-vector, stored by pgvector) and a `tsv` (a keyword index).

**Her business**
- `products`, `calculations`, `catalogues`, `preorders`, `expenses`, `goals`.
- A `calculation` is never edited. A new costing inserts a new row, so any number in a PDF can be reproduced later.
- A pre-order's amount is computed by the server, never sent by the customer's browser.

**Network and documents**
- `network_profiles`, `mentor_requests`, `documents`.

**Audit**
- `ai_events`: one row per AI call: which model, which prompt version, which records were retrieved and cited, and whether the verifier passed. It stores hashes, not her words.
- `ask_gaps`: business questions Ask could not answer, kept without any link to the account.

**Housekeeping**
- `app_meta` (small settings), `spoken_lines` (saved audio of fixed sentences) and `schema_migrations` (which SQL files have run).

## Safety rules the database enforces by itself

1. **No approval without a real reviewer.** `approved_needs_reviewer`: an approved record must have a reviewer and a verification date.
2. **No self-approval.** `reviewer_not_drafter`: whoever drafted a record cannot approve it.
3. **One live version per rule.** The partial unique index `one_approved_per_key` allows only one approved version of, say, the FSSAI threshold at a time. Old versions stay as `retired`, which is how we can say "the old ₹12 lakh limit no longer applies".
4. **No fake people.** `demo_unless_verified` on `network_profiles`: a founder profile must be marked demo unless a real person verified it.
5. **Valid values only.** Languages must be `mr`, `hi` or `en`; money can't be negative; order quantity is 1 to 500.

## How a record gets in

```
data/ledger/records/*.yaml   ->   python -m app.ledger.ingest   ->   rule_records + rule_chunks
   (reviewed in Git)              (validates, fails loudly)
```

Records are YAML files in Git, so every change to a rule is visible in the history.

## Two choices we made on purpose

- **Raw SQL instead of SQLAlchemy + Alembic.** Every query is visible in the code, which is easier to learn and debug. Migrations are numbered `.sql` files applied by `python -m app.db.migrate`, which remembers what it applied in `schema_migrations`.
- **Embeddings are a stand-in.** `HashingEmbedder` compares spelling, not meaning. It keeps search working without an API key. With real AI switched on, Ask does not depend on it: the model reads every record and judges by meaning.
