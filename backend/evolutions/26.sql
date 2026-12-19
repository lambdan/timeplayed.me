-- a game keeps all its covers (once per image), instead of the old one being deleted when
-- it's replaced. The active one is its cover. Existing covers are all active
ALTER TABLE game_cover DROP CONSTRAINT game_cover_pkey;
ALTER TABLE game_cover ADD COLUMN id serial PRIMARY KEY;
ALTER TABLE game_cover ADD COLUMN active boolean NOT NULL DEFAULT true;
CREATE UNIQUE INDEX game_cover_active ON game_cover (game_id) WHERE active;
CREATE UNIQUE INDEX game_cover_image ON game_cover (game_id, image_id);
-- IGDB covers of an IGDB ID the game doesn't have anymore were fetched again on lookup.
-- Now the active cover is always used, so they're turned off (and fetched again)
UPDATE game_cover
SET active = false
FROM game
WHERE game_cover.game_id = game.id
    AND game_cover.source = 'igdb'
    AND game_cover.igdb_id IS DISTINCT FROM game.igdb_id;
