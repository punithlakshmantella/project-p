# Production Deployment Guide (EC2 + NGINX + HTTPS)

## 1. Launch EC2 Instance with Least-Privilege IAM Profile
1. Deploy `aws/cloudformation.yaml` (see [AWS Setup](AWS_SETUP.md)).
2. Launch an Ubuntu 22.04/24.04 EC2 instance (`t3.small`+) and attach `BackendInstanceProfile` from the CloudFormation stack outputs.
3. Configure Security Group inbound rules:
   - `443/TCP` (HTTPS from `0.0.0.0/0`)
   - `80/TCP` (HTTP for ACME challenge & HTTPS redirect)
   - `22/TCP` (SSH restricted to your admin IP)
   - Do **not** expose port `8000` publicly.

## 2. Configure Production `.env`
```bash
cp .env.example .env
```
Set mandatory production values:
- `APP_ENV=production` (disables `/docs`, `/redoc`, `/openapi.json` and enforces JWT secret guard)
- `JWT_SECRET_KEY=<64-char-cryptographic-random-secret>` (backend refuses to start with default/short key)
- `MODERATION_MOCK=false`
- `AUTO_CREATE_RESOURCES=false` (resources managed by CloudFormation)
- `FRONTEND_ORIGIN=https://moderation.example.com`
- `CORS_ALLOW_ORIGINS=https://moderation.example.com`
- `S3_BUCKET_NAME=<your-cloudformation-bucket>`
- `CLOUDWATCH_LOGS_ENABLED=true`
- Leave `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` empty so Boto3 uses the EC2 IAM Instance Role automatically.

## 3. Start Containers & Host NGINX TLS Proxy
1. On EC2, run:
   ```bash
   docker compose up -d --build
   ```
   Bind frontend container to `127.0.0.1:8080` and backend to `127.0.0.1:8000` behind host NGINX.
2. Install NGINX and Certbot on the EC2 host:
   ```bash
   sudo apt-get update && sudo apt-get install -y nginx certbot python3-certbot-nginx
   sudo cp docker/ec2-nginx-tls.conf /etc/nginx/sites-available/imgmod
   sudo sed -i 's/example.com/moderation.example.com/g' /etc/nginx/sites-available/imgmod
   sudo ln -s /etc/nginx/sites-available/imgmod /etc/nginx/sites-enabled/
   sudo certbot --nginx -d moderation.example.com
   sudo nginx -t && sudo systemctl reload nginx
   ```

## 4. Optional API Gateway Fronting
If deploying behind Amazon API Gateway (HTTP API or REST API with VPC Link to ALB/NLB):
- Enable binary media types (`multipart/form-data`, `application/pdf`, `image/*`) and configure payload limits (API Gateway REST/HTTP API caps payloads at **10 MB**, so multi-file batches >10 MB should either go directly via NGINX/ALB or upload directly to S3 via presigned PUT + optional S3 Lambda `aws/lambda/moderation_handler.py`).

## 5. Deploying on Vercel (Vercel Services — Beta)
The root [vercel.json](../vercel.json) configures `backend` (FastAPI) and `frontend` (Vite SPA) as a single multi-service Vercel project:
- **Public ingress**: `/api/(.*)` routes to `backend` (which strips `/api` via a service-scoped rewrite) and `/(.*)` routes to `frontend` (which falls back to `/index.html` for SPA deep links).
- **Local multi-service dev**: Run `vercel dev` from the repository root.
- **Required Vercel Environment Variables (Production / Preview)**:
  - `APP_ENV=production`, `JWT_SECRET_KEY=<32+ char secret>`, `MODERATION_MOCK=false`, `AUTO_CREATE_RESOURCES=false`
  - `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `S3_BUCKET_NAME`, `DYNAMODB_TABLE_PREFIX`
  - `MAX_UPLOAD_SIZE_MB=4` (recommended on Vercel Functions due to Vercel's 4.5 MB request body limit; for larger files, use EC2/Docker or direct-to-S3 presigned PUT).
- **Real-time fallback**: When Vercel Serverless Functions disable inbound WebSocket upgrades, the frontend automatically falls back to 15-second `/api/notifications` polling.
