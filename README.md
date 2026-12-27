Hash-Based Auto-Deploy System

A lightweight, web-based deployment utility that computes a deterministic SHA-256 fingerprint of an uploaded project archive (.zip) and deploys it only when real content or structural changes are detected.

Key Features

Deterministic Folder Hashing (hasher.py): Recursively hashes file contents and relative paths in sorted order while ignoring OS/system artifacts (.DS_Store, __MACOSX).

Change Detection & Skip Logic: Checks the computed SHA-256 hash against DynamoDB scoped per project name. Unchanged uploads are skipped with a reference to the prior deployment timestamp.

Automated File Classification:

Static assets (.html, .css, .js, images, fonts) → routed to S3.

Server/application code → routed to EC2 via SFTP (paramiko), followed by a service restart command.

Multi-Project Tracking: Supports multiple independent projects via an existing-project dropdown/datalist and displays a Projects Overview dashboard alongside the full Deployment History (DynamoDB) table.

Validation & Security:

Valid .zip archive verification and configurable max upload size (MAX_UPLOAD_SIZE_MB).

Zip-slip (path traversal) protection during extraction.

Externalized configuration (config.py) with environment variable overrides.

Human-readable error messages (no raw stack traces exposed in the UI).

Architecture (Local Development)

Because the LocalStack free tier does not include EC2 emulation, this project uses a Dockerized OpenSSH container (mock-ec2) as a drop-in substitute:

Component

Local Service

Endpoint / Port

Purpose

Web UI & Orchestrator

Flask (app.py)

http://127.0.0.1:5000

File upload, validation, status feedback, dashboards

Static Hosting

LocalStack S3

http://127.0.0.1:4566

Stores static assets under my-project-bucket/<project>/

Deployment History

LocalStack DynamoDB

http://127.0.0.1:4566

Stores project_name, folder_hash, timestamp, counts, status

Target Server (EC2)

Docker (linuxserver/openssh-server)

127.0.0.1:2222

Receives server code via SFTP and logs restarts

Project Structure

auto-deploy/
├── app.py          # Flask web app, upload validation, zip-slip guard, UI
├── config.py       # Externalized configuration & environment variables
├── deployer.py     # Boto3 (S3/DynamoDB) and Paramiko (SFTP/SSH) orchestration
├── hasher.py       # Recursive, sorted SHA-256 folder fingerprinting
└── README.md       # Project documentation

Setup & Run Instructions

1. Start Infrastructure

Ensure LocalStack is running on port 4566, and start the Mock EC2 SSH container:

docker run -d --name mock-ec2 -p 2222:2222 -e PUID=1000 -e PGID=1000 -e PASSWORD_ACCESS=true -e USER_PASSWORD=password -e USER_NAME=ubuntu linuxserver/openssh-server

2. Provision LocalStack Resources (One-Time)

aws --endpoint-url=http://localhost:4566 s3 mb s3://my-project-bucket
aws --endpoint-url=http://localhost:4566 dynamodb create-table --table-name deployments --attribute-definitions AttributeName=project_name,AttributeType=S AttributeName=folder_hash,AttributeType=S --key-schema AttributeName=project_name,KeyType=HASH AttributeName=folder_hash,KeyType=RANGE --billing-mode PAY_PER_REQUEST

3. Run the Flask Application

cd ~/Desktop/auto-deploy
python app.py

Open http://127.0.0.1:5000 in your browser.

Verification & Testing Checklist

Initial Deploy: Upload test-app.zip as demo-app → displays Deployed successfully! and adds a row to both Projects Overview and Deployment History.

Duplicate Skip: Re-upload the exact same test-app.zip → displays Skipped: No changes detected with the previous deployment timestamp.

Content Change Deploy: Modify a file inside test-app/, re-zip, and upload → generates a new SHA-256 hash and deploys.

Multi-Project Isolation: Upload the same zip under a new name (second-app) → tracks independently without colliding with demo-app.

Out of Scope (v1.0)

Per the SRS, the following are deferred for future enhancements:

Deployment rollback

Post-deployment automated health checks

User authentication & role-based access control

Multi-instance / load-balanced EC2 deployments

Email/Slack notifications
