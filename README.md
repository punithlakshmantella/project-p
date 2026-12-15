# Cloud-Based Automated Image Moderation Pipeline (GuardVision AI)

Production-grade automated image moderation platform built with **FastAPI**, **React 18 + Tailwind CSS**, **Amazon S3**, **Amazon Rekognition**, **Amazon DynamoDB**, **CloudWatch Logs**, and **WebSockets**.

## Key Features
- **Automated AI Classification**: Pure decision engine (`> 90%` rejected, `70–90%` manual review, `< 70%` approved) with fail-safe queuing (`pending`: `"moderation service unavailable"`) on Rekognition errors.
- **Format-Safe Rekognition Prep**: Converts `WEBP` to `JPEG` and downscales `> 5 MB` payloads in memory for Rekognition while storing the original image in private S3.
- **Defense-in-Depth Upload Security**: Server-side extension, MIME, magic-byte, Pillow `verify()`, `limit + 1` bounded reads, filename sanitization, private SSE-AES256 S3, and short-lived presigned GET URLs.
- **RBAC & Auditability**: `user`, `moderator`, `admin` roles with per-request DynamoDB re-fetch, monthly-partitioned audit logs (`AUDIT#YYYY-MM`), custom tags, per-image history timelines, and downloadable PDF moderation reports.
- **Real-Time Console**: WebSocket push notifications + auto-refresh across connected owners and staff, dark/light theme, and responsive Chart.js analytics.

## Quick Start (Local Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

Open `http://localhost` (with `MODERATION_MOCK=true`, no AWS account is required locally).

## Documentation
- [Architecture & Flowcharts](docs/ARCHITECTURE.md)
- [Database Schema & Access Patterns](database/SCHEMA.md)
- [REST & WebSocket API Reference](docs/API.md)
- [Local Installation Guide](docs/INSTALLATION.md)
- [AWS Setup & Cost Guide](docs/AWS_SETUP.md)
- [EC2 & NGINX HTTPS Deployment](docs/DEPLOYMENT.md)
- [Security Architecture](docs/SECURITY.md)
- [Limitations & Roadmap](docs/LIMITATIONS_ROADMAP.md)
