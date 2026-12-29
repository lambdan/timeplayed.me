-- users are only shown by their Discord username, so there's no display name to override
ALTER TABLE "user" DROP COLUMN display_name;
UPDATE "user"
SET permissions = array_remove(permissions, 'force_username')
WHERE 'force_username' = ANY(permissions);

-- the display names were searchable too. Like User.build_search
UPDATE "user"
SET search = left(lower(concat_ws(' ', id, name, discord_id)), 255);
