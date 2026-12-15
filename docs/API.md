# REST & WebSocket API Reference

The React frontend calls endpoints through `/api/*`; NGINX and Vite strip `/api` before forwarding to FastAPI. Authenticated endpoints require `Authorization: Bearer <jwt>`.

## Authentication & Profile

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/register` | Public (rate-limited) | Register user (`role="user"`, password 8–72 chars). Returns `{access_token, user}`. |
| `POST` | `/login` | Public (rate-limited) | Authenticate. Uniform `401 Invalid email or password` on bad email or password. |
| `GET` | `/me` | Any authenticated | Return current user profile (re-fetched from DynamoDB). |
| `PUT` | `/me` | Any authenticated | Update `username` and/or `email_notifications`. |

## Images & Moderation

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/upload` | Any authenticated | Multipart `files` (max 20 files, JPG/PNG/WEBP, <= 10 MB each). Returns per-file moderation result & AI explanation. |
| `GET` | `/images` | Any authenticated | Paginated list. Query params: `q`, `status`, `user`, `label`, `date_from`, `date_to`, `page`, `page_size`. Users see own images; staff see all. |
| `GET` | `/image/{id}` | Owner or Staff | Image details, short-lived presigned `image_url`, labels, explanation, tags, history. Returns `404` for unauthorized non-owners. |
| `PUT` | `/approve/{id}` | Moderator / Admin | Manually approve image with optional `{reason}`. |
| `PUT` | `/reject/{id}` | Moderator / Admin | Manually reject image with optional `{reason}`. |
| `PUT` | `/bulk` | Moderator / Admin | Bulk `{image_ids, action: "approve" \| "reject", reason}`. |
| `DELETE` | `/image/{id}` | Owner or Admin | Delete object from S3 and item from DynamoDB (`404` for non-owner `user`, `403` for non-owner `moderator`). |
| `PUT` | `/image/{id}/tags` | Owner or Staff | Replace `{tags: string[]}` and append history entry. |
| `GET` | `/image/{id}/report` | Owner or Staff | Stream downloadable PDF moderation report (`application/pdf`). |

## Analytics, Notifications & Admin

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/dashboard` | Any authenticated | Totals (`total`, `approved`, `rejected`, `pending`), 7-day trend, confidence `avg`/`min`/`max`, recent images. |
| `GET` | `/analytics` | Any authenticated | 14-day daily uploads, status breakdown, top 10 labels, confidence histogram. |
| `GET` | `/notifications` | Any authenticated | User's notifications list + `unread_count`. |
| `PUT` | `/notifications/read` | Any authenticated | Mark all or specified `notification_ids` as read. |
| `GET` | `/audit` | Admin only | Query monthly partitioned audit logs (`?month=YYYY-MM&limit=200`). |
| `GET` | `/users` | Admin only | List all users (excludes `password_hash`). |
| `PUT` | `/users/{id}/role` | Admin only | Update role (`user`, `moderator`, `admin`); takes effect immediately on next request. |
| `GET` | `/health` | Public | Returns `{"status": "ok", "websocket": true}`. |
| `WS` | `/ws?token=<jwt>` | Authenticated | Real-time `notification` (owner) and `refresh` (owner + staff) JSON events. |

## Standard Error Codes
- `400`: Validation / malformed upload (oversize, spoofed extension, empty, >20 files)
- `401`: Missing, invalid, or expired JWT / invalid login credentials
- `403`: Valid JWT lacking required role (`user` calling `/approve`, `moderator` deleting another user's image)
- `404`: Resource not found or owned by another user (prevents resource enumeration)
- `422`: Pydantic schema validation failure
- `429`: Sliding-window rate limit exceeded (`Retry-After` header included)
