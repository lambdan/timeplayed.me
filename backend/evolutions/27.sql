-- activities have no length limit anymore, so there's nothing left for long_sessions to lift
UPDATE "user"
SET permissions = array_remove(permissions, 'long_sessions')
WHERE 'long_sessions' = ANY(permissions);
