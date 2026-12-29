-- users and games no longer have colors of their own, only platforms do
ALTER TABLE "user" DROP COLUMN color_primary, DROP COLUMN color_secondary;
ALTER TABLE game DROP COLUMN color_primary, DROP COLUMN color_secondary;
