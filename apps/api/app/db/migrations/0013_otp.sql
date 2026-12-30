-- One-time codes for a forgotten PIN and for changing a confirmed profile.
-- The code itself is never stored: either the SMS service keeps it (provider_ref), or,
-- for demo accounts only, we keep a hash of it.
ALTER TABLE users ADD COLUMN IF NOT EXISTS is_demo boolean NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS otp_requests (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       uuid REFERENCES users(id) ON DELETE CASCADE,   -- NULL when the number is not registered
    purpose       text NOT NULL CHECK (purpose IN ('reset_pin', 'profile_change')),
    provider      text NOT NULL,                                  -- messagecentral | demo | none
    provider_ref  text,
    code_hash     text,
    attempts      int NOT NULL DEFAULT 0,
    expires_at    timestamptz NOT NULL,
    used_at       timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS otp_requests_user_recent ON otp_requests (user_id, created_at DESC);
