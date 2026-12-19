BEGIN;
CREATE TABLE project_experience (
 project uuid NOT NULL REFERENCES projects(id),
 revision integer NOT NULL CHECK (revision > 0),
 author uuid NOT NULL REFERENCES accounts(id),
 recorded_at timestamptz NOT NULL DEFAULT now(),
 profile jsonb NOT NULL,
 PRIMARY KEY(project,revision)
);
COMMIT;
