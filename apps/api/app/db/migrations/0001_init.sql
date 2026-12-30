-- =====================================================================
-- UdyamSaathi database schema (migration 0001)
-- =====================================================================
-- How to read this file:
--   * A TABLE is like a spreadsheet: each row is one thing (a user, a rule...).
--   * PRIMARY KEY = the unique id of a row. We use random UUIDs.
--   * REFERENCES x(id) = a FOREIGN KEY: "this row belongs to that row in x".
--   * ON DELETE CASCADE = when the parent row is deleted, delete this row too.
--     This is how "Delete all my data" becomes ONE statement: DELETE FROM users.
--   * CHECK (...) = a rule the database itself enforces. Even buggy code
--     cannot save a row that breaks it.
--   * jsonb = a JSON document stored in a column (flexible, but still queryable).
--   * numeric(12,2) = exact money with 2 decimals. Never use float for money.
-- See docs/database.md for a plain-language walkthrough.
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS vector;     -- pgvector: stores embeddings
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()

-- ---------------------------------------------------------------------
-- 1. users: who she is, with the minimum personal data.
--    We never store her raw phone number, only a salted hash of it.
-- ---------------------------------------------------------------------
CREATE TABLE users (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    phone_hash       text NOT NULL UNIQUE,
    pin_hash         text NOT NULL,                       -- argon2 hash of the 4-digit PIN
    preferred_lang   text NOT NULL CHECK (preferred_lang IN ('mr','hi','en')),
    consent_at       timestamptz NOT NULL,
    failed_pin_count int NOT NULL DEFAULT 0,
    locked_until     timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 2. business_profiles: one per user (1:1). Input to every rule check.
-- ---------------------------------------------------------------------
CREATE TABLE business_profiles (
    user_id                      uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    display_name                 text,
    product_summary              text,
    sector                       text NOT NULL DEFAULT 'home_food' CHECK (sector IN ('home_food')),
    state                        text NOT NULL DEFAULT 'MH' CHECK (state IN ('MH')),
    district                     text,
    sells_from_home              boolean,
    channels                     text[] NOT NULL DEFAULT '{}',
    expected_monthly_units       int CHECK (expected_monthly_units >= 0),
    expected_annual_turnover_inr numeric(14,2) CHECK (expected_annual_turnover_inr >= 0),
    has_employees                boolean,
    stage                        text NOT NULL DEFAULT 'idea' CHECK (stage IN ('idea','testing','selling')),
    age_years                    int CHECK (age_years BETWEEN 14 AND 100),
    self_fund_inr                numeric(12,2) CHECK (self_fund_inr >= 0),  -- what SHE says she can put in
    plan_state                   jsonb NOT NULL DEFAULT '{}',
    confirmed_at                 timestamptz,
    updated_at                   timestamptz NOT NULL DEFAULT now(),
    created_at                   timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 3. interactions: the conversation (text only, NEVER audio).
-- ---------------------------------------------------------------------
CREATE TABLE interactions (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role       text NOT NULL CHECK (role IN ('user','assistant')),
    modality   text NOT NULL CHECK (modality IN ('voice','text')),
    lang       text NOT NULL CHECK (lang IN ('mr','hi','en')),
    text       text NOT NULL,
    screen     text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX interactions_user_idx ON interactions (user_id, created_at);

-- ---------------------------------------------------------------------
-- 4. reviewers: the REAL people who check ledger records.
--    Never insert a person who did not actually review. (Principle 10)
-- ---------------------------------------------------------------------
CREATE TABLE reviewers (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name       text NOT NULL,
    role       text NOT NULL,                 -- e.g. 'team member'. 'CA' only if a real CA.
    email      text,
    is_active  boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 5. rule_records: the Rule Ledger. Rules, schemes, procedures, contacts.
--    Every record carries its official source and its dates.
-- ---------------------------------------------------------------------
CREATE TABLE rule_records (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    record_key           text NOT NULL,         -- e.g. fssai.registration.turnover_threshold
    version              int  NOT NULL DEFAULT 1,
    kind                 text NOT NULL CHECK (kind IN ('rule','scheme','procedure','contact')),
    topic                text NOT NULL,         -- fssai, udyam, gst, mudra ... (for retrieval boost + handoff)
    jurisdiction         text NOT NULL CHECK (jurisdiction IN ('IN','IN-MH','IN-MH-KOP')),
    title_en text NOT NULL, title_mr text NOT NULL, title_hi text NOT NULL,
    summary_en text NOT NULL, summary_mr text NOT NULL, summary_hi text NOT NULL,
    facts                jsonb NOT NULL DEFAULT '{}',   -- machine values the verifier checks against
    applicability        jsonb NOT NULL DEFAULT '{}',   -- conditions the rules engine evaluates
    source_url           text NOT NULL,
    source_title         text NOT NULL,
    source_issuer        text NOT NULL,
    source_doc_ref       text,
    source_published_on  date,
    source_excerpt       text NOT NULL,                 -- the exact official sentence(s)
    source_sha256        text,
    effective_from       date NOT NULL,
    effective_to         date,
    last_verified_on     date,
    drafted_by_id        uuid REFERENCES reviewers(id),
    reviewer_id          uuid REFERENCES reviewers(id),
    status               text NOT NULL DEFAULT 'draft'
                         CHECK (status IN ('draft','in_review','approved','retired')),
    supersedes_id        uuid REFERENCES rule_records(id),
    meta                 jsonb NOT NULL DEFAULT '{}',   -- extraction method, translation status, notes
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    UNIQUE (record_key, version),
    -- An approved record MUST name a real reviewer and a verification date.
    CONSTRAINT approved_needs_reviewer CHECK (
        status <> 'approved' OR (reviewer_id IS NOT NULL AND last_verified_on IS NOT NULL)
    ),
    -- The person who drafted a record cannot be the one who approves it.
    CONSTRAINT reviewer_not_drafter CHECK (reviewer_id IS DISTINCT FROM drafted_by_id OR reviewer_id IS NULL),
    CONSTRAINT effective_range CHECK (effective_to IS NULL OR effective_to >= effective_from)
);
-- At most ONE approved version of each rule at a time (a "partial unique index").
CREATE UNIQUE INDEX one_approved_per_key ON rule_records (record_key) WHERE status = 'approved';

-- ---------------------------------------------------------------------
-- 6. rule_chunks: search units for the "Ask" box. One per record per language.
--    embedding = meaning-vector (pgvector); tsv = keyword index (full-text search).
-- ---------------------------------------------------------------------
CREATE TABLE rule_chunks (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    record_id  uuid NOT NULL REFERENCES rule_records(id) ON DELETE CASCADE,
    lang       text NOT NULL CHECK (lang IN ('mr','hi','en')),
    text       text NOT NULL,
    embedding  vector(768) NOT NULL,
    tsv        tsvector GENERATED ALWAYS AS (to_tsvector('simple', text)) STORED,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (record_id, lang)
);
CREATE INDEX rule_chunks_embedding_idx ON rule_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX rule_chunks_tsv_idx ON rule_chunks USING gin (tsv);

-- ---------------------------------------------------------------------
-- 7. ai_events: audit trail. Every AI output is traceable to its inputs,
--    prompt version and verifier result. Hashes, never raw personal data.
-- ---------------------------------------------------------------------
CREATE TABLE ai_events (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          uuid REFERENCES users(id) ON DELETE CASCADE,
    task             text NOT NULL CHECK (task IN ('extract','ask','explain','catalogue','doc','intro')),
    provider         text NOT NULL,
    model            text NOT NULL,
    prompt_version   text NOT NULL,
    input_hash       text NOT NULL,
    retrieved_ids    uuid[] NOT NULL DEFAULT '{}',
    cited_ids        uuid[] NOT NULL DEFAULT '{}',
    output           jsonb NOT NULL DEFAULT '{}',
    verifier_status  text NOT NULL DEFAULT 'n/a' CHECK (verifier_status IN ('pass','fail','n/a')),
    verifier_reasons text[] NOT NULL DEFAULT '{}',
    abstained        boolean NOT NULL DEFAULT false,
    latency_ms       int,
    tokens_in        int,
    tokens_out       int,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ai_events_task_idx ON ai_events (task, created_at);

-- ---------------------------------------------------------------------
-- 8-10. products, calculations, catalogues: what she sells and its maths.
-- ---------------------------------------------------------------------
CREATE TABLE products (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id               uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name_mr text, name_en text, description_mr text, description_en text,
    unit                  text NOT NULL DEFAULT 'piece' CHECK (unit IN ('piece','box')),
    pack_size             int NOT NULL DEFAULT 1 CHECK (pack_size > 0),
    price_inr             numeric(12,2) CHECK (price_inr > 0),
    photo_url             text,
    is_available          boolean NOT NULL DEFAULT true,
    latest_calculation_id uuid,
    created_at            timestamptz NOT NULL DEFAULT now()
);

-- A calculation is IMMUTABLE: we never UPDATE it, we insert a new one.
-- So any number shown in a PDF can be reproduced later from its inputs.
CREATE TABLE calculations (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id     uuid NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    inputs         jsonb NOT NULL,
    outputs        jsonb NOT NULL,
    engine_version text NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE products ADD CONSTRAINT products_latest_calc_fk
    FOREIGN KEY (latest_calculation_id) REFERENCES calculations(id) ON DELETE SET NULL;

CREATE TABLE catalogues (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      uuid NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,  -- one per user
    slug         text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9]{8}$'),
    title        text NOT NULL,
    is_published boolean NOT NULL DEFAULT false,
    published_at timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 11-12. preorders and expenses: proof of demand + her transaction history.
-- ---------------------------------------------------------------------
CREATE TABLE preorders (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    catalogue_id       uuid NOT NULL REFERENCES catalogues(id) ON DELETE CASCADE,
    product_id         uuid NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    customer_name      text NOT NULL,
    customer_phone_enc bytea NOT NULL,                 -- encrypted by the app (Fernet)
    quantity           int NOT NULL CHECK (quantity BETWEEN 1 AND 500),
    pickup_date        date NOT NULL,
    note               text,
    amount_inr         numeric(12,2) NOT NULL CHECK (amount_inr >= 0),   -- computed by server only
    status             text NOT NULL DEFAULT 'new' CHECK (status IN ('new','confirmed','fulfilled','cancelled')),
    is_test            boolean NOT NULL DEFAULT false,
    created_at         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE expenses (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    spent_on   date NOT NULL,
    category   text NOT NULL CHECK (category IN ('ingredients','packaging','equipment','fuel','other')),
    amount_inr numeric(12,2) NOT NULL CHECK (amount_inr > 0),
    note       text,
    source     text NOT NULL DEFAULT 'manual' CHECK (source IN ('voice','manual')),
    created_at timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 13-14. Didi Network. The CHECK makes fabrication impossible:
--        a profile must be labelled demo unless a real person verified it.
-- ---------------------------------------------------------------------
CREATE TABLE network_profiles (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind           text NOT NULL CHECK (kind IN ('institution','founder','mentor','shg','buyer')),
    name           text NOT NULL,
    district       text,
    sectors        text[] NOT NULL DEFAULT '{}',
    languages      text[] NOT NULL DEFAULT '{}',
    bio_mr text, bio_en text,
    official_url   text,
    contact_method text,
    is_demo        boolean NOT NULL DEFAULT true,
    verified_by    text,
    verified_on    date,
    created_at     timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT demo_unless_verified CHECK (is_demo OR verified_by IS NOT NULL)
);

CREATE TABLE mentor_requests (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id            uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    network_profile_id uuid NOT NULL REFERENCES network_profiles(id) ON DELETE CASCADE,
    intro_text         text NOT NULL,
    status             text NOT NULL DEFAULT 'drafted' CHECK (status IN ('drafted','shared')),
    created_at         timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 15. documents: generated PDFs, with a snapshot of the facts used.
-- ---------------------------------------------------------------------
CREATE TABLE documents (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind            text NOT NULL CHECK (kind IN ('launch_plan','family_brief')),
    lang            text NOT NULL CHECK (lang IN ('mr','hi','en')),
    version         int NOT NULL DEFAULT 1,
    facts_snapshot  jsonb NOT NULL,
    calculation_id  uuid REFERENCES calculations(id) ON DELETE SET NULL,
    rule_record_ids uuid[] NOT NULL DEFAULT '{}',
    pdf             bytea,
    created_at      timestamptz NOT NULL DEFAULT now()
);
