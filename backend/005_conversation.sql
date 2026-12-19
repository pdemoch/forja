BEGIN;
ALTER TABLE projects ADD COLUMN conversation_revision integer NOT NULL DEFAULT 0;
LOCK TABLE discovery IN SHARE ROW EXCLUSIVE MODE;
UPDATE projects p SET conversation_revision = d.last_seq
FROM (SELECT project,max(seq) AS last_seq FROM discovery GROUP BY project) d
WHERE p.id=d.project;
ALTER TABLE discovery DROP CONSTRAINT discovery_kind_check;
ALTER TABLE discovery ADD CONSTRAINT discovery_kind_check
 CHECK (kind IN ('requirement','hypothesis','gap','fact','note'));
CREATE FUNCTION bump_conversation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 UPDATE projects SET conversation_revision=conversation_revision+1
 WHERE id=COALESCE(NEW.project,OLD.project);
 RETURN NULL;
END;
$$;
CREATE TRIGGER conversation_change AFTER INSERT OR UPDATE OR DELETE ON discovery
 FOR EACH ROW EXECUTE FUNCTION bump_conversation();
COMMIT;
