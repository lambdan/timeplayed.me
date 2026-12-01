-- years whose recap is out, released by an admin. The site only links and announces these
CREATE TABLE recap (
    year integer PRIMARY KEY,
    released timestamp with time zone NOT NULL DEFAULT now()
);
-- 2025's recap was out before this table existed
INSERT INTO recap (year, released) VALUES (2025, '2025-12-15 00:00:00+00');
