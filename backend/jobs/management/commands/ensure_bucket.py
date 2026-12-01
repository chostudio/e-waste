"""`manage.py ensure_bucket`: create the bucket in S3_BUCKET when the object store does not have it yet, and
give it the CORS rule the browser's upload and the 3D viewer need.

Run it once per environment, next to `migrate`, and again after a release that changes the rule. The dev
object store (SeaweedFS in compose.yaml) starts empty, and an upload to a bucket that does not exist fails.
On Amazon S3 the bucket normally exists already, and the command then only sets the CORS rule: without it the
browser blocks the presigned PUT of the video and the viewer's GET of a stored model, which both go from the
site's origin to the bucket's.
"""

from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.management.base import BaseCommand

from jobs import storage


class Command(BaseCommand):
    help = (
        "Create the bucket named by S3_BUCKET unless it exists, and set its CORS rule (uploads, 3D viewer)."
    )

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
        """GET, and PUT with a Content-Type header, from the upload origins. A store that refuses is a
        warning only.

        PUT is the video upload. GET is the viewer loading a stored model's GLB with fetch() from its
        presigned URL (the status document's `files`); the thumbnail image and the AR links need no CORS.
        """
        origins = settings.UPLOAD_CORS_ORIGINS
        rule = {
            "AllowedMethods": ["GET", "PUT"],
            "AllowedHeaders": ["Content-Type"],
            "AllowedOrigins": origins,
        }
        try:
            client.put_bucket_cors(Bucket=settings.S3_BUCKET, CORSConfiguration={"CORSRules": [rule]})
        except (ClientError, BotoCoreError) as error:
            self.stderr.write(
                f"warning: the object store refused the CORS rule ({error}). Browser uploads and the 3D "
                f"viewer's downloads from {', '.join(origins)} stay blocked until the bucket's CORS allows "
                "GET, and PUT with Content-Type."
            )
            return
        self.stdout.write(f"CORS: GET, and PUT with Content-Type, from {', '.join(origins)}")
