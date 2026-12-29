-- now playing is only a number, so there's nothing left to hide from
UPDATE "user"
SET permissions = array_remove(permissions, 'hide_playing')
WHERE 'hide_playing' = ANY(permissions);

-- NSFW games are only shown to those who have played them, so there's nothing to opt in to
UPDATE "user"
SET permissions = array_remove(permissions, 'show_nsfw')
WHERE 'show_nsfw' = ANY(permissions);
