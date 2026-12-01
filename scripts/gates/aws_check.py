"""Gate check: what the AWS credentials on this machine may do, before the first live model call.

It only reads: who the credentials are, which Claude models Bedrock lists in the region, and whether the
bucket can be reached. It calls no model, creates nothing and costs nothing. It is not product code.

Run, with AWS credentials in the usual chain (environment variables, a profile, or SSO):

  AWS_REGION=us-west-2 S3_BUCKET=<bucket> uv run --with boto3 python scripts/gates/aws_check.py

Each line says OK or names the error code AWS answered with, so a missing permission can be reported to the
account's owner by its name. A line that says DENIED for `bedrock:ListFoundationModels` does not mean that a
model call would fail: calling a model needs `bedrock:InvokeModel`, which only a call can prove
(scripts/gates/bedrock_test_call.py, far below one cent).
"""

import os
import sys

import boto3
from botocore.exceptions import BotoCoreError, ClientError

REGION = os.environ.get("AWS_REGION", "us-west-2")
BUCKET = os.environ.get("S3_BUCKET", "")
# What the backend's logical model names map to on Bedrock (backend/agents/llm/providers.py).
WANTED = (
    "anthropic.claude-opus-5-5",
    "anthropic.claude-sonnet-5-5",
    "anthropic.claude-haiku-5-5",
)


def attempt(label: str, call) -> dict | None:
    """Run one read-only call and print one line about it; None when AWS refused or could not be reached."""
    try:
        result = call()
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "unknown")
        print(f"DENIED  {label}: {code}")
        return None
    except BotoCoreError as error:
        print(f"FAILED  {label}: {type(error).__name__}: {error}")
        return None
    print(f"OK      {label}")
    return result


def main() -> int:
    session = boto3.session.Session(region_name=REGION)
    if session.get_credentials() is None:
        print("No AWS credentials were found in the environment, in ~/.aws or in an SSO session.")
        if os.environ.get("AWS_BEARER_TOKEN_BEDROCK"):
            print(
                "A Bedrock API key is set. It cannot answer these checks; run bedrock_test_call.py instead."
            )
        return 2

    identity = attempt("sts:GetCallerIdentity", session.client("sts").get_caller_identity)
    if identity:
        # The account id and the user's name are not secrets, but they are private: do not paste them into
        # the repository or a public issue.
        print(f"        account {identity['Account']}, {identity['Arn'].split(':', 5)[-1]}")

    listed = attempt(
        f"bedrock:ListFoundationModels in {REGION}",
        lambda: session.client("bedrock").list_foundation_models(byProvider="Anthropic"),
    )
    if listed:
        ids = sorted(model["modelId"] for model in listed.get("modelSummaries", []))
        for wanted in WANTED:
            found = [model_id for model_id in ids if model_id.startswith(wanted)]
            answer = "listed as " + ", ".join(found) if found else "NOT listed in this region"
            print(f"        {wanted}: {answer}")

    s3 = session.client("s3")
    if BUCKET:
        attempt(
            f"s3:ListBucket on {BUCKET}",
            lambda: s3.list_objects_v2(Bucket=BUCKET, MaxKeys=1),
        )
        attempt(f"s3:GetBucketCors on {BUCKET}", lambda: s3.get_bucket_cors(Bucket=BUCKET))
    else:
        print("SKIPPED the bucket checks: set S3_BUCKET to the bucket's name")

    print(
        "Next: scripts/gates/bedrock_test_call.py makes the one cheap call that proves bedrock:InvokeModel."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
