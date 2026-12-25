import os

from ..core.config import ROOT

BUCKET = os.getenv("S3_BUCKET")
if BUCKET:
    import boto3

    client = boto3.client("s3")


def put(key, data):
    if BUCKET:
        client.put_object(
            Bucket=BUCKET, Key=key, Body=data, ServerSideEncryption="AES256"
        )
    else:
        p = ROOT / key
        p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        p.touch(mode=0o600, exist_ok=False)
        p.write_bytes(data)


def read(key):
    return (
        client.get_object(Bucket=BUCKET, Key=key)["Body"].read()
        if BUCKET
        else (ROOT / key).read_bytes()
    )


def remove(key):
    if BUCKET:
        client.delete_object(Bucket=BUCKET, Key=key)
    else:
        (ROOT / key).unlink(missing_ok=True)
