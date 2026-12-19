BEGIN;
ALTER TABLE projects
 ADD COLUMN stage text NOT NULL DEFAULT 'discovery' CHECK(stage IN ('discovery','prototype','engineering')),
 ADD COLUMN studio_token uuid NOT NULL DEFAULT gen_random_uuid(),
 ADD COLUMN cycle uuid NOT NULL DEFAULT gen_random_uuid();

ALTER TABLE discovery ADD COLUMN stage text NOT NULL DEFAULT 'discovery',
 ADD COLUMN reply text;

CREATE TABLE studio_designs (
 project uuid NOT NULL REFERENCES projects ON DELETE CASCADE,
 version int NOT NULL CHECK(version>0),
 layout jsonb NOT NULL,
 author uuid NOT NULL REFERENCES accounts,
 created timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(project,version)
);

CREATE TABLE studio_apps (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 project uuid NOT NULL REFERENCES projects ON DELETE CASCADE,
 cycle uuid NOT NULL,
 version int NOT NULL,
 blueprint int NOT NULL,
 layout jsonb NOT NULL,
 work jsonb NOT NULL,
 author uuid NOT NULL REFERENCES accounts,
 created timestamptz NOT NULL DEFAULT now(),
 UNIQUE(project,cycle,version)
);

CREATE TABLE app_records (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 project uuid NOT NULL REFERENCES projects ON DELETE CASCADE,
 cycle uuid NOT NULL,
 entity text NOT NULL,
 fields jsonb NOT NULL,
 revision int NOT NULL DEFAULT 1,
 changed timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX app_records_scope ON app_records(project,cycle,entity,changed);

CREATE FUNCTION stamp_studio() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 UPDATE projects SET studio_token=gen_random_uuid() WHERE id=COALESCE(NEW.project,OLD.project);
 RETURN NULL;
END;
$$;
CREATE TRIGGER stamp_message AFTER INSERT OR UPDATE OR DELETE ON discovery
 FOR EACH ROW EXECUTE FUNCTION stamp_studio();
CREATE TRIGGER stamp_experience AFTER INSERT OR DELETE ON project_experience
 FOR EACH ROW EXECUTE FUNCTION stamp_studio();
CREATE TRIGGER stamp_blueprint AFTER INSERT OR UPDATE OR DELETE ON blueprints
 FOR EACH ROW EXECUTE FUNCTION stamp_studio();
COMMIT;
