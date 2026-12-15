# Security Architecture

## 1. Upload Security (Zero Client Trust)
Every uploaded file is validated server-side in `backend/app/core/validation.py`:
- **Bounded Memory Reads**: `read_limited_bytes` reads at most `max_bytes + 1` bytes to prevent memory exhaustion DoS on oversized streams.
- **Extension + MIME + Magic Bytes**: Allows only `.jpg`/`.jpeg`/`image/jpeg` (`\xff\xd8\xff`), `.png`/`image/png` (`\x89PNG\r\n\x1a\n`), and `.webp`/`image/webp` (`RIFF....WEBP`). Mismatches or spoofed extensions are rejected with `400`.
- **Image Integrity Decode**: Every file is decoded and verified with Pillow `Image.verify()`.
- **Filename Sanitization**: Directory traversal (`../`, `\`) and unsafe characters are stripped before metadata storage.
- **Private Storage**: Objects are stored under `uploads/{user_id}/{image_id}.{ext}` in a private S3 bucket with Block Public Access enabled, `SSE-AES256` encryption, and short-lived presigned GET URLs (`S3_PRESIGN_EXPIRY_SECONDS=300`). Raw `s3_key` values are never exposed in API DTOs.

## 2. Authentication, Passwords & RBAC
- **Password Hashing**: Uses `bcrypt` directly (enforcing 8–72 character / 72-byte bounds).
- **JWT Tokens**: HS256 signed tokens (60-minute expiry). Every authenticated request re-fetches the user from DynamoDB so role demotions/promotions take effect immediately.
- **Uniform Auth Errors**: `/login` returns `"Invalid email or password"` for both unknown emails and wrong passwords to prevent account enumeration.
- **Resource Masking**: Non-staff users attempting to access, tag, export, or delete another user's image receive `404 Not Found` (not `403`).
- **Production Secret Guard**: When `APP_ENV=production`, startup aborts if `JWT_SECRET_KEY` matches the example default or is shorter than 32 characters, and `/docs`, `/redoc`, `/openapi.json` are disabled.

## 3. Transport, Rate Limiting & Headers
- **Sliding-Window Rate Limiter**: Enforces stricter limits on `/login` and `/register` (`RATE_LIMIT_AUTH_PER_MINUTE=10`) and general limits on API routes (`120/min`), returning `429` with `Retry-After`.
- **Security Headers**: Responses include `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-XSS-Protection: 1; mode=block`, and `Permissions-Policy`.
- **Strict CORS**: Only origins explicitly listed in `CORS_ALLOW_ORIGINS` / `FRONTEND_ORIGIN` are allowed.

## 4. IAM Least Privilege (`aws/iam-policy.json`)
- S3 object actions are scoped strictly to `arn:aws:s3:::<BUCKET_NAME>/uploads/*` and `ListBucket` to `arn:aws:s3:::<BUCKET_NAME>`.
- DynamoDB permissions are restricted to the exact 4 table ARNs and their 3 GSIs (no `*` table wildcards).
- CloudWatch Logs and SES are scoped to exact log-group and identity ARNs.
- *AWS IAM Note*: `rekognition:DetectModerationLabels` does not support resource-level ARNs in AWS IAM and therefore requires `"Resource": "*"` per AWS documentation.
