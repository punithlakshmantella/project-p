# Known Limitations & Roadmap

## Current Known Limitations
1. **Scan-Based Staff Search (`images` table)**: Staff multi-filter queries and substring search (`q`) scan `{prefix}images` and filter in application memory. Acceptable up to tens of thousands of items; documented with upgrade path in [SCHEMA.md](../database/SCHEMA.md).
2. **In-Memory Rate Limiter & WebSocket Hub**: `SlidingWindowRateLimiter` and `WebSocketManager` store state in-process. A single backend instance handles this cleanly; multi-instance horizontal scaling requires shared state.
3. **Synchronous Moderation Latency**: Each uploaded image calls Rekognition synchronously during `POST /upload`, keeping UX simple for batches up to 20 files, at the cost of holding the HTTP request open for the batch duration.
4. **No Password Reset / Email Verification Flow**: Registration creates accounts directly without email confirmation tokens or self-service password reset links.
5. **Local Demo Storage**: Without real AWS credentials (`MODERATION_MOCK=true`), data persists in an in-process `moto` instance and resets on container restart.

## Top 5 High-Value Next Improvements
1. **Amazon OpenSearch / DynamoDB Streams Indexing**: Stream `{prefix}images` mutations via DynamoDB Streams + Lambda into OpenSearch Serverless for instant faceted search across millions of images.
2. **Redis Backplane for Rate Limiting & WebSockets**: Replace in-memory `SlidingWindowRateLimiter` and `WebSocketManager` with Redis Pub/Sub + sorted sets so multiple ECS/EC2 backend replicas scale horizontally.
3. **Direct-to-S3 Presigned Uploads + Async Lambda Pipeline**: Let clients upload directly to S3 via presigned POST policies and trigger `aws/lambda/moderation_handler.py` asynchronously, bypassing API Gateway/EC2 payload bottlenecks.
4. **Automated Image Retention & S3 Lifecycle Rules**: Add S3 lifecycle rules (e.g., Glacier Instant Retrieval after 90 days, auto-expire rejected images after 30 days) and DynamoDB TTL on old notifications/audit records.
5. **Custom Moderation Policies & Confidence Thresholds per Tenant**: Store configurable threshold rules (e.g., stricter violence or brand-safety categories) in DynamoDB rather than global constants.
