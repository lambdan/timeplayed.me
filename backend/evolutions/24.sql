-- games are approved by an admin, the site shows unapproved ones as pending.
-- existing games have been on the site already, so they start approved
ALTER TABLE game ADD COLUMN approved boolean NOT NULL DEFAULT true;
ALTER TABLE game ALTER COLUMN approved SET DEFAULT false;
