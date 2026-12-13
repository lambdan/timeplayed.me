-- files are kept in S3 buckets now, not in the database. New files go to the bucket in the
-- S3_* settings, older ones stay where they are, so each file says which bucket it's in
CREATE TABLE s3_bucket (
    id serial PRIMARY KEY,
    endpoint text NOT NULL,
    region text NOT NULL,
    name text NOT NULL,
    UNIQUE (endpoint, name)
);
-- an object in a bucket, and what's in it (moved here from imagefile)
CREATE TABLE s3_file (
    id uuid PRIMARY KEY,
    bucket_id integer NOT NULL REFERENCES s3_bucket (id),
    key text NOT NULL,
    content_type varchar(255) NOT NULL,
    size integer NOT NULL,
    sha256 varchar(64) NOT NULL,
    created timestamp with time zone NOT NULL DEFAULT now(),
    UNIQUE (bucket_id, key)
);
-- images aren't copied over: IGDB covers are fetched again, uploaded covers are uploaded
-- again by hand. This removes the game_cover rows too
DELETE FROM imagefile;
DROP TABLE imagefile_data;
ALTER TABLE imagefile
    DROP COLUMN content_type,
    DROP COLUMN size,
    DROP COLUMN sha256,
    ADD COLUMN s3_file_id uuid NOT NULL REFERENCES s3_file (id);
