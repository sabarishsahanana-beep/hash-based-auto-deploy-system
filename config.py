import os

# AWS / LocalStack Config
ENDPOINT_URL = os.getenv("AWS_ENDPOINT_URL", "http://127.0.0.1:4566")
REGION = os.getenv("AWS_REGION", "us-east-1")
BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "my-project-bucket")
TABLE_NAME = os.getenv("DYNAMODB_TABLE_NAME", "deployments")
AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY_ID", "test")
AWS_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "test")

# Mock EC2 (SSH/SFTP) Config
EC2_HOST = os.getenv("EC2_HOST", "127.0.0.1")
EC2_PORT = int(os.getenv("EC2_PORT", "2222"))
EC2_USER = os.getenv("EC2_USER", "ubuntu")
EC2_PASS = os.getenv("EC2_PASS", "password")
REMOTE_BASE_DIR = os.getenv("REMOTE_BASE_DIR", "/config/apps")

# Upload & Classification Config
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "16"))
STATIC_EXTS = {
    ".html", ".css", ".js", ".png", ".jpg", ".jpeg",
    ".gif", ".svg", ".ico", ".woff", ".woff2"
}
IGNORE_NAMES = {".DS_Store", "__MACOSX"}
