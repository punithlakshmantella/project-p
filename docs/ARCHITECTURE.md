# System Architecture

## High-Level Architecture

```mermaid
flowchart LR
    U[React 18 + Vite SPA] -->|HTTPS /api/* & WSS /ws| NX[NGINX Reverse Proxy]
    NX -->|/api stripped| API[FastAPI Backend]
    NX -->|/ws upgraded| WS[WebSocket Hub]
    API -->|PutObject / Delete / Presign GET| S3[(Amazon S3 Private Bucket)]
    API -->|DetectModerationLabels <=5MB JPEG/PNG| REK[Amazon Rekognition]
    API -->|Users, Images, Audit, Notifications| DDB[(Amazon DynamoDB On-Demand)]
    API -->|JSON Logs| CW[CloudWatch Logs]
    API -->|Optional Alerts| SES[Amazon SES]
    S3 -.->|Optional S3 ObjectCreated| LMB[AWS Lambda Moderator]
    LMB -.-> REK
    LMB -.-> DDB
```

## Upload & Moderation Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as React Frontend
    participant API as FastAPI Backend
    participant S3 as Amazon S3
    participant Rek as Amazon Rekognition
    participant DDB as DynamoDB
    participant WS as WebSocket Hub

    User->>UI: Drop JPG/PNG/WEBP (<=10MB)
    UI->>API: POST /api/upload (JWT + multipart)
    API->>API: Validate ext, MIME, magic bytes, Pillow verify()
    API->>S3: PutObject uploads/{user_id}/{image_id}.{ext} (AES256)
    API->>API: Convert WEBP->JPEG & downscale >5MB if needed
    API->>Rek: DetectModerationLabels(MinConfidence=50)
    Rek-->>API: ModerationLabels[]
    API->>API: Evaluate thresholds (>90 reject, 70-90 review, <70 approve)
    API->>DDB: PutItem image + audit logs + notifications
    API->>WS: Push notification to owner + refresh to owner & staff
    API-->>UI: 200 OK (per-file status, presigned URL, explanation)
```

## Moderation Decision Flowchart

```mermaid
flowchart TD
    A[Image Bytes Validated] --> B[Prepare Rekognition Payload: WEBP to JPEG, <=5MB]
    B --> C{Call Rekognition DetectModerationLabels}
    C -->|Error / Throttle / Timeout| D[Fail-Safe: status = pending, reason = moderation service unavailable]
    C -->|Success| E{Any Labels Returned?}
    E -->|No| F[status = approved, max_confidence = 0]
    E -->|Yes| G[Compute max_confidence]
    G --> H{max_confidence > 90?}
    H -->|Yes| I[status = rejected]
    H -->|No| J{max_confidence >= 70?}
    J -->|Yes| K[status = pending / Manual Review]
    J -->|No| L[status = approved]
```

## In-API Moderation vs. Optional S3-Triggered Lambda

The repository includes `aws/lambda/moderation_handler.py` sharing the exact decision rules.

- **Use the default in-API moderation path when**: you want immediate synchronous feedback in the upload response (status + AI explanation + label confidence bars right after upload) and simpler single-service deployment on EC2/containers.
- **Prefer the S3-triggered Lambda path when**: clients upload large batches directly to S3 via presigned POST/PUT URLs, you need elastic serverless burst scaling independent of the API server, or you want decoupled asynchronous event processing (e.g., paired with DynamoDB Streams + WebSocket/EventBridge notifications).
