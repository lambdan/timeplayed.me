-- manual_activity is split into add_playtime, live_playtime and edit_activity. Whoever had it gets all three
UPDATE "user"
SET permissions = array_remove(permissions, 'manual_activity') || ARRAY['add_playtime', 'live_playtime', 'edit_activity']
WHERE 'manual_activity' = ANY(permissions);
