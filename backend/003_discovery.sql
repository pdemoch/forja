BEGIN;
CREATE TABLE discovery (
 project uuid NOT NULL REFERENCES projects,
 seq integer NOT NULL CHECK(seq>0),
 author uuid NOT NULL REFERENCES accounts,
 created timestamptz NOT NULL DEFAULT now(),
 question text NOT NULL,
 answer text NOT NULL,
 kind text NOT NULL CHECK(kind IN ('requirement','hypothesis','gap','fact')),
 ux_revision integer,
 PRIMARY KEY(project,seq),
 FOREIGN KEY(project,ux_revision) REFERENCES project_experience(project,revision)
);
COMMIT;
