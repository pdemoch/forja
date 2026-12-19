CREATE TABLE records (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  entity text NOT NULL,
  fields jsonb NOT NULL,
  revision int NOT NULL DEFAULT 1,
  changed timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX records_entity ON records(entity,changed);
