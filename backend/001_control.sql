BEGIN;
CREATE TABLE organizations(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name text NOT NULL);
CREATE TABLE accounts(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), email text UNIQUE NOT NULL,
 password_hash text NOT NULL, org uuid NOT NULL REFERENCES organizations,
 role text NOT NULL CHECK(role IN ('owner','reader')), UNIQUE(org,id));
CREATE TABLE sessions(token bytea PRIMARY KEY, account uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
 expires timestamptz NOT NULL DEFAULT now()+interval '8 hours');
CREATE INDEX sessions_account ON sessions(account);
CREATE TABLE projects(id uuid PRIMARY KEY DEFAULT gen_random_uuid(), org uuid NOT NULL REFERENCES organizations,
 name text NOT NULL, goal text NOT NULL, created timestamptz NOT NULL DEFAULT now());
CREATE UNIQUE INDEX project_names ON projects(org, lower(name));
CREATE TABLE events(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, org uuid NOT NULL,
 actor uuid NOT NULL, action text NOT NULL, target uuid NOT NULL, created timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(org,actor) REFERENCES accounts(org,id));
CREATE INDEX org_events ON events(org,created);
COMMIT;