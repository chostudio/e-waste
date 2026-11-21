"""`manage.py ensure_bucket`: create the bucket in S3_BUCKET when the object store does not have it yet.

Run it once per environment, next to `migrate`. The dev object store (SeaweedFS in compose.yaml) starts
empty, and an upload to a bucket that does not exist fails. On Amazon S3 the bucket normally exists already,
and the command then changes nothing.
"""

from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management.base import BaseCommand

from jobs import storage


class Command(BaseCommand):
    help = "Create the bucket named by S3_BUCKET unless it exists."

    def handle(self, *args, **options) -> None:
        client = storage.client()
        try:
            client.head_bucket(Bucket=settings.S3_BUCKET)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") not in ("404", "NoSuchBucket", "NotFound"):
                raise
        else:
            self.stdout.write(f"bucket {settings.S3_BUCKET} exists")
            return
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
