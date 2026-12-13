-- when the user last did something: used the API (the website), messaged the bot or their
-- Discord presence changed.
-- NULL for users not seen since this was added
ALTER TABLE "user" ADD COLUMN last_active timestamp with time zone;
