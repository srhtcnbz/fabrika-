"""Cloudflare R2 (S3 uyumlu): videolar + kuyruk durumu. PC'ye hiç bağlı değil."""
import os, json, tempfile, boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"],
                  aws_access_key_id=os.environ["R2_KEY_ID"],
                  aws_secret_access_key=os.environ["R2_SECRET"])
BUCKET = os.environ["R2_BUCKET"]
QKEY = "state/queue.json"


def load_queue():
    try:
        return json.loads(s3.get_object(Bucket=BUCKET, Key=QKEY)["Body"].read())
    except ClientError:
        return []


def save_queue(q):
    s3.put_object(Bucket=BUCKET, Key=QKEY, Body=json.dumps(q, ensure_ascii=False, indent=1).encode())


def put_file(path, key):
    s3.upload_file(path, BUCKET, key)


def get_file(key):
    p = tempfile.mktemp(suffix=".mp4")
    s3.download_file(BUCKET, key, p)
    return p


def presigned_url(key, hours=48):
    return s3.generate_presigned_url("get_object", Params={"Bucket": BUCKET, "Key": key},
                                     ExpiresIn=hours * 3600)
