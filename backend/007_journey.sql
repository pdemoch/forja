BEGIN;
CREATE TABLE build_steps (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 project uuid NOT NULL REFERENCES projects ON DELETE CASCADE,
 actor uuid NOT NULL REFERENCES accounts,
 action text NOT NULL,
 seq integer,
 version integer,
 release uuid REFERENCES studio_apps ON DELETE CASCADE,
 created timestamptz NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(project,seq) REFERENCES discovery(project,seq) ON DELETE CASCADE,
 FOREIGN KEY(project,version) REFERENCES studio_designs(project,version) ON DELETE CASCADE
);
CREATE INDEX steps_project ON build_steps(project,id);
CREATE TABLE observations (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 step bigint NOT NULL REFERENCES build_steps ON DELETE CASCADE,
 actor uuid NOT NULL REFERENCES accounts,
 rating text NOT NULL CHECK(rating IN ('easy','unclear','blocked')),
 note text NOT NULL,
 created timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX observations_step ON observations(step);
COMMIT;
