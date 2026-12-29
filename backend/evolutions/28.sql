-- now playing is only a number, so there's nothing left to hide from
UPDATE "user"
SET permissions = array_remove(permissions, 'hide_playing')
WHERE 'hide_playing' = ANY(permissions);
