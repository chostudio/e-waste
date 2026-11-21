"""`manage.py ensure_bucket`: create the bucket in S3_BUCKET when the object store does not have it yet, and
give it the CORS rule the browser's upload needs.

Run it once per environment, next to `migrate`. The dev object store (SeaweedFS in compose.yaml) starts
empty, and an upload to a bucket that does not exist fails. On Amazon S3 the bucket normally exists already,
and the command then only sets the CORS rule: without it the browser blocks the presigned PUT, which goes
from the site's origin to the bucket's.
"""

from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.management.base import BaseCommand

from jobs import storage


class Command(BaseCommand):
    help = "Create the bucket named by S3_BUCKET unless it exists, and set its CORS rule for uploads."

    def handle(self, *args, **options) -> None:
        client = storage.client()
        try:
            client.head_bucket(Bucket=settings.S3_BUCKET)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") not in ("404", "NoSuchBucket", "NotFound"):
                raise
            self.create(client)
        else:
            self.stdout.write(f"bucket {settings.S3_BUCKET} exists")
        self.set_cors(client)

    def create(self, client) -> None:
        # Amazon S3 wants the region spelled out everywhere but us-east-1; SeaweedFS ignores it.
        if settings.AWS_REGION == "us-east-1":
            client.create_bucket(Bucket=settings.S3_BUCKET)
        else:
            client.create_bucket(
                Bucket=settings.S3_BUCKET,
                # The stubs list every region name; ours comes from the environment as a plain string.
                CreateBucketConfiguration={"LocationConstraint": settings.AWS_REGION},  # pyright: ignore[reportArgumentType]
            )
        self.stdout.write(f"bucket {settings.S3_BUCKET} created")

    def set_cors(self, client) -> None:
        """PUT with a Content-Type header from the upload origins. A store that refuses is a warning only."""
        origins = settings.UPLOAD_CORS_ORIGINS
        rule = {"AllowedMethods": ["PUT"], "AllowedHeaders": ["Content-Type"], "AllowedOrigins": origins}
        try:
            client.put_bucket_cors(Bucket=settings.S3_BUCKET, CORSConfiguration={"CORSRules": [rule]})
        except (ClientError, BotoCoreError) as error:
            self.stderr.write(
                f"warning: the object store refused the CORS rule ({error}). Browser uploads from "
                f"{', '.join(origins)} stay blocked until the bucket's CORS allows PUT with Content-Type."
            )
            return
        self.stdout.write(f"CORS: PUT with Content-Type from {', '.join(origins)}")
