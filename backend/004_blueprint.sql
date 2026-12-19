BEGIN;
CREATE TABLE blueprints (
 project uuid REFERENCES projects NOT NULL,
 version integer NOT NULL CHECK (version>0),
 author uuid REFERENCES accounts NOT NULL,
 created timestamptz NOT NULL DEFAULT now(),
 document jsonb NOT NULL,
 approved_by uuid REFERENCES accounts,
 approved_at timestamptz,
 PRIMARY KEY(project,version),
 CHECK ((approved_by IS NULL) = (approved_at IS NULL))
);
COMMIT;
