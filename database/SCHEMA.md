# DynamoDB Schema & Access Patterns

All tables use **On-Demand (`PAY_PER_REQUEST`)** billing and a configurable prefix (`DYNAMODB_TABLE_PREFIX`, default `imgmod_`). Python `float` values are converted to `Decimal` before writes (`to_dynamo`) and decoded back on reads (`from_dynamo`).

---

## 1. Tables & Global Secondary Indexes

### `{prefix}users`
- **Primary Key**: `user_id` (String, Partition Key)
- **GSI `email-index`**: `email` (String, Partition Key), Projection `ALL`
- **Attributes**: `user_id`, `email`, `username`, `password_hash`, `role` (`user` | `moderator` | `admin`), `email_notifications` (Bool), `created_at`, `updated_at`

### `{prefix}images`
- **Primary Key**: `image_id` (String, Partition Key)
- **GSI `user-index`**: `user_id` (PK) + `uploaded_at` (SK, ISO-8601 UTC), Projection `ALL`
- **GSI `status-index`**: `status` (PK) + `uploaded_at` (SK, ISO-8601 UTC), Projection `ALL`
- **Attributes**:
  - `image_id`, `user_id`, `username`, `filename`, `s3_key` (never returned in API responses)
  - `content_type`, `size_bytes`, `width`, `height`
  - `labels` (`[{name, parent, confidence}]`), `max_confidence`, `status` (`approved` | `pending` | `rejected`)
  - `decision_reason`, `explanation`, `tags` (`list[str]`), `history` (`[{action, actor_id, actor_email, timestamp, details}]`)
  - `uploaded_at`, `updated_at`, `reviewed_by`

### `{prefix}audit`
- **Primary Key**:
  - Partition Key `pk`: `AUDIT#YYYY-MM` (monthly bucketing prevents hot partitions on write-heavy workloads)
  - Sort Key `sk`: `{timestamp}#{audit_id}`
- **Events**: `register`, `login`, `login_failed`, `upload`, `auto_approved`, `auto_pending`, `auto_rejected`, `approval`, `rejection`, `delete`, `role_change`

### `{prefix}notifications`
- **Primary Key**:
  - Partition Key `user_id` (String)
  - Sort Key `sk`: `{timestamp}#{notification_id}`
- **Attributes**: `notification_id`, `kind`, `title`, `message`, `image_id`, `read` (Bool), `created_at`

---

## 2. Access Patterns Matrix

| Operation | Table / Index | DynamoDB Call |
|---|---|---|
| Per-request JWT user verification | `{prefix}users` | `GetItem(user_id)` |
| Login / duplicate email check | `{prefix}users` (`email-index`) | `Query(email = :e)` |
| Admin user management list | `{prefix}users` | `Scan` (low-cardinality table) |
| Single image detail / review / delete | `{prefix}images` | `GetItem(image_id)` |
| Non-staff gallery (`GET /images`) | `{prefix}images` (`user-index`) | `Query(user_id = :uid, ScanIndexForward=False)` |
| Staff moderation queue (`status=pending`) | `{prefix}images` (`status-index`) | `Query(status = 'pending', ScanIndexForward=False)` |
| Staff multi-filter gallery & search | `{prefix}images` | `Scan` + application-layer filtering |
| Append immutable audit event | `{prefix}audit` | `PutItem(pk = AUDIT#YYYY-MM)` |
| Admin monthly audit log view | `{prefix}audit` | `Query(pk = AUDIT#YYYY-MM, ScanIndexForward=False)` |
| Fetch / mark-read user notifications | `{prefix}notifications` | `Query(user_id = :uid)` + `UpdateItem` |

---

## 3. Known Scaling Trade-Off: Scan-Based Staff Image Listing & Search

When moderators or admins browse **All Images** without a single `status` filter (or run free-text multi-field search `q` across `filename`, `username`, `tags`, and `labels[].name`), `ImagesRepository.list_all()` performs a paginated `Scan` across `{prefix}images` and applies filters/sorting in memory.

- **Why this trade-off was chosen**: DynamoDB does not natively support full-text substring search across nested arrays (`labels`, `tags`) or arbitrary combinations of 5 optional query filters without external indexing infrastructure. For small-to-medium moderation queues (up to tens of thousands of images), `Scan` keeps operational cost and infrastructure footprint minimal.
- **Upgrade Path for High Scale (>100k images)**:
  1. Enable **DynamoDB Streams** on `{prefix}images` feeding an **AWS Lambda** indexer into **Amazon OpenSearch Service** (or Serverless) for sub-second full-text search, faceted label filtering, and paginated sorting.
  2. Alternatively, introduce a write-sharded GSI (`gsi_shard_pk` `IMG#0..9` + `uploaded_at` SK) for time-ordered staff pagination without a full-table scan.
