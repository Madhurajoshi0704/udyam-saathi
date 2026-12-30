-- Migration 0003: her savings goal for Proof-of-Demand.
-- "Buy the oven once pre-orders have earned its price." One goal per user for now.
-- Progress is never stored: it is recomputed from preorders and the latest
-- Number Guard calculation each time, so it can never drift out of date.
CREATE TABLE goals (
    user_id    uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    label      text NOT NULL CHECK (length(label) BETWEEN 1 AND 60),
    cost_inr   numeric(12,2) NOT NULL CHECK (cost_inr > 0),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- Her orders inbox lists by catalogue and date; the public page counts recent orders.
CREATE INDEX preorders_catalogue_created ON preorders (catalogue_id, created_at DESC);
CREATE INDEX expenses_user_spent ON expenses (user_id, spent_on DESC);
