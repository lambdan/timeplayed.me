-- force_anonymous is split into what admins actually need to override: the display name
-- (shown by username instead) and the avatar. The user can still turn anonymous on themselves
UPDATE "user"
SET permissions = array_remove(permissions, 'force_anonymous') || ARRAY['force_username', 'hide_avatar']
WHERE 'force_anonymous' = ANY(permissions);
