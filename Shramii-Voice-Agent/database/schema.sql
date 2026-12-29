CREATE TABLE IF NOT EXISTS customers (
 customer_id text PRIMARY KEY, name text NOT NULL, phone text NOT NULL,
 do_not_call boolean NOT NULL DEFAULT false
);
CREATE TABLE IF NOT EXISTS technicians (
 technician_id text PRIMARY KEY, name text NOT NULL
);
CREATE TABLE IF NOT EXISTS visits (
 visit_id text PRIMARY KEY, customer_id text NOT NULL REFERENCES customers,
 visit_date date NOT NULL, status text NOT NULL, details jsonb NOT NULL DEFAULT '{}', reason text NOT NULL
);
CREATE TABLE IF NOT EXISTS waiting_list (
 waiting_id text PRIMARY KEY, customer_id text NOT NULL REFERENCES customers,
 preferred_slot text, status text NOT NULL, position integer NOT NULL
);
CREATE TABLE IF NOT EXISTS final_schedule (
 visit_date date NOT NULL, technician_id text NOT NULL REFERENCES technicians,
 slot text NOT NULL CHECK (slot ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$'),
 visit_id text NOT NULL UNIQUE REFERENCES visits,
 PRIMARY KEY (visit_date, technician_id, slot)
);
CREATE TABLE IF NOT EXISTS call_responses (
 event_id text PRIMARY KEY, visit_id text NOT NULL REFERENCES visits,
 received_at timestamptz NOT NULL DEFAULT now(), payload jsonb NOT NULL, response jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS call_responses_visit_idx ON call_responses(visit_id);

-- Non-destructive upgrade for projects originally seeded with only four allowed starts.
-- The original unique technician/day/start constraint and records remain intact.
ALTER TABLE final_schedule DROP CONSTRAINT IF EXISTS final_schedule_slot_check;
ALTER TABLE final_schedule ADD CONSTRAINT final_schedule_slot_check
  CHECK (slot ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$');
