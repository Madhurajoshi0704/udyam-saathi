-- Pre-order page safety for real customers.
-- customer_phone_hash: keyed hash of the number (never the number), so limits and
--   duplicate checks run in SQL without decrypting every order.
-- client_hash: keyed hash of the sender's network address, only to slow down floods.
--   The address itself is never stored.
-- ref: a short code the customer can quote when she calls the seller.
ALTER TABLE preorders ADD COLUMN IF NOT EXISTS customer_phone_hash bytea;
ALTER TABLE preorders ADD COLUMN IF NOT EXISTS client_hash bytea;
ALTER TABLE preorders ADD COLUMN IF NOT EXISTS ref text;
CREATE INDEX IF NOT EXISTS preorders_phone_recent ON preorders (catalogue_id, customer_phone_hash, created_at);
CREATE INDEX IF NOT EXISTS preorders_client_recent ON preorders (catalogue_id, client_hash, created_at);
