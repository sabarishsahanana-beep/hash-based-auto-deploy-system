import os
from datetime import datetime, timezone
import boto3
import paramiko
import config

s3 = boto3.client(
    "s3",
    endpoint_url=config.ENDPOINT_URL,
    region_name=config.REGION,
    aws_access_key_id=config.AWS_ACCESS_KEY,
    aws_secret_access_key=config.AWS_SECRET_KEY,
)
dynamodb = boto3.resource(
    "dynamodb",
    endpoint_url=config.ENDPOINT_URL,
    region_name=config.REGION,
    aws_access_key_id=config.AWS_ACCESS_KEY,
    aws_secret_access_key=config.AWS_SECRET_KEY,
)
table = dynamodb.Table(config.TABLE_NAME)


def check_hash_exists(project_name, folder_hash):
    resp = table.get_item(Key={"project_name": project_name, "folder_hash": folder_hash})
    return resp.get("Item")


def save_deployment(project_name, folder_hash, static_count, server_count):
    table.put_item(Item={
        "project_name": project_name,
        "folder_hash": folder_hash,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "success",
        "static_file_count": static_count,
        "server_file_count": server_count,
    })


def get_deployment_history():
    resp = table.scan()
    items = resp.get("Items", [])
    items.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return items


def get_project_summaries(history):
    summaries = {}
    for item in history:
        p = item["project_name"]
        if p not in summaries:
            summaries[p] = item
    return list(summaries.values())


def deploy_project(project_name, folder_path):
    static_files = []
    server_files = []

    for root, _, files in os.walk(folder_path):
        for f in files:
            if f in config.IGNORE_NAMES:
                continue
            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(full_path, folder_path).replace("\\", "/")
            ext = os.path.splitext(f)[1].lower()
            if ext in config.STATIC_EXTS:
                static_files.append((rel_path, full_path))
            else:
                server_files.append((rel_path, full_path))

    # 1. Upload static files to S3 (if this fails, stop before EC2)
    try:
        for rel_path, full_path in static_files:
            s3.upload_file(full_path, config.BUCKET_NAME, f"{project_name}/{rel_path}")
    except Exception as e:
        raise RuntimeError("Could not upload static files to S3. Please ensure LocalStack is running.") from e

    # 2. Upload server files to Mock EC2 via SFTP
    if server_files:
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            ssh.connect(
                config.EC2_HOST,
                port=config.EC2_PORT,
                username=config.EC2_USER,
                password=config.EC2_PASS,
                timeout=10,
            )
            sftp = ssh.open_sftp()
            base_remote = f"{config.REMOTE_BASE_DIR}/{project_name}"
            ssh.exec_command(f"mkdir -p {base_remote}")
            for rel_path, full_path in server_files:
                remote_path = f"{base_remote}/{rel_path}"
                remote_dir = os.path.dirname(remote_path)
                ssh.exec_command(f"mkdir -p {remote_dir}")
                sftp.put(full_path, remote_path)
            sftp.close()
            ssh.exec_command(f"echo 'Restarted {project_name} at $(date)' >> {base_remote}/restart.log")
            ssh.close()
        except Exception as e:
            raise RuntimeError("Could not connect to the target server (EC2). Please verify the SSH container is running.") from e

    return len(static_files), len(server_files)
