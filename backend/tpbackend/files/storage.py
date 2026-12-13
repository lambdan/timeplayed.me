"""
Where the bytes of files are kept: S3 buckets that browsers load them from directly.
New files go to the bucket in the S3_* settings, each object is an S3File row saying which
S3Bucket it's in, so older ones are still found when that changes. Objects are never changed or deleted
"""

import hashlib
import logging
import threading
import time

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from tpbackend import globals
from tpbackend.storage import S3Bucket, S3File

logger = logging.getLogger("s3")

# an object never changes, so browsers can keep it forever
CACHE_FOREVER = "public, max-age=31536000, immutable"

REQUIRED = {
    "S3_ENDPOINT": globals.S3_ENDPOINT,
    "S3_REGION": globals.S3_REGION,
    "S3_BUCKET": globals.S3_BUCKET,
    "S3_ACCESS_KEY": globals.S3_ACCESS_KEY,
    "S3_SECRET_KEY": globals.S3_SECRET_KEY,
}


def missing_settings() -> list[str]:
    return [name for name, value in REQUIRED.items() if not value]


class S3Storage:
    def __init__(self):
        self.__clients = {}
        # buckets by id, they're asked for with every URL and hardly ever change
        # (a change to a bucket's row needs a restart)
        self.__buckets: dict[int, S3Bucket] = {}
        self.__lock = threading.Lock()

    def client(self, endpoint: str, region: str):
        # made on first use, so importing this needs no S3 settings (like in unit tests).
        # every bucket is reached with the same keys
        with self.__lock:
            if (endpoint, region) not in self.__clients:
                self.__clients[endpoint, region] = boto3.client(
                    "s3",
                    endpoint_url=endpoint,
                    region_name=region,
                    aws_access_key_id=globals.S3_ACCESS_KEY,
                    aws_secret_access_key=globals.S3_SECRET_KEY,
                    # Hetzner (and SeaweedFS) don't take the newer checksums boto3 sends by default
                    config=Config(
                        request_checksum_calculation="when_required",
                        response_checksum_validation="when_required",
                    ),
                )
            return self.__clients[endpoint, region]

    def bucket(self, bucket_id: int) -> S3Bucket:
        with self.__lock:
            if bucket_id not in self.__buckets:
                self.__buckets[bucket_id] = S3Bucket.get_by_id(bucket_id)
            return self.__buckets[bucket_id]

    def __client_for(self, s3_file: S3File):
        bucket = self.bucket(s3_file.get_bucket_id())
        return self.client(bucket.get_endpoint(), bucket.get_region())

    def current_bucket(self) -> S3Bucket:
        """the bucket in the S3_* settings, added the first time it's used"""
        S3Bucket.insert(
            endpoint=globals.S3_ENDPOINT,
            region=globals.S3_REGION,
            name=globals.S3_BUCKET,
        ).on_conflict_ignore().execute()
        return S3Bucket.get(
            (S3Bucket.endpoint == globals.S3_ENDPOINT)
            & (S3Bucket.name == globals.S3_BUCKET)
        )

    def new_file(self, key: str, data: bytes, content_type: str) -> S3File:
        """the row for a new object in the current bucket, saved before it's uploaded"""
        return S3File.create(
            bucket=self.current_bucket(),
            key=key,
            content_type=content_type,
            size=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
        )

    def public_url(self, s3_file: S3File) -> str:
        """where browsers load it from (path-style, so it works on any S3)"""
        bucket = self.bucket(s3_file.get_bucket_id())
        return f"{bucket.get_endpoint()}/{bucket.get_name()}/{s3_file.get_key()}"

    def upload(self, s3_file: S3File, data: bytes):
        started = time.monotonic()
        try:
            self.__client_for(s3_file).put_object(
                Bucket=self.bucket(s3_file.get_bucket_id()).get_name(),
                Key=s3_file.get_key(),
                Body=data,
                ContentType=s3_file.get_content_type(),
                CacheControl=CACHE_FOREVER,
            )
        except Exception as e:
            logger.error("Could not upload %s: %s", self.public_url(s3_file), e)
            raise
        logger.info(
            "Uploaded %s, %d bytes, %.2fs",
            self.public_url(s3_file),
            len(data),
            time.monotonic() - started,
        )

    def download(self, s3_file: S3File) -> bytes | None:
        started = time.monotonic()
        try:
            response = self.__client_for(s3_file).get_object(
                Bucket=self.bucket(s3_file.get_bucket_id()).get_name(),
                Key=s3_file.get_key(),
            )
            data = response["Body"].read()
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") == "NoSuchKey":
                logger.error("%s is not in the bucket", self.public_url(s3_file))
                return None
            logger.error("Could not download %s: %s", self.public_url(s3_file), e)
            raise
        logger.info(
            "Downloaded %s, %d bytes, %.2fs",
            self.public_url(s3_file),
            len(data),
            time.monotonic() - started,
        )
        return data


storage = S3Storage()
