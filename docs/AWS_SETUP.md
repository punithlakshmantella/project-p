# AWS Setup & Cost Guide

> **Cost Safety Note**: Running CloudFormation or uploading to real AWS incurs usage charges. Local development and automated `pytest` tests use `moto` + `MODERATION_MOCK=true` and make zero real AWS calls.

## 1. Provision Resources via CloudFormation

1. Inspect `aws/cloudformation.yaml` and `aws/iam-policy.json`.
2. Verify your AWS CLI identity and template syntax:
   ```bash
   ./aws/setup.sh
   ```
3. Deploy the stack (creates private S3 bucket with SSE-AES256 & CORS, 4 on-demand DynamoDB tables with GSIs, and EC2 least-privilege IAM Role + InstanceProfile):
   ```bash
   S3_BUCKET_NAME=my-unique-imgmod-bucket \
   FRONTEND_ORIGIN=https://moderation.example.com \
   ./aws/setup.sh --deploy
   ```

## 2. Verify Amazon Rekognition Access

Confirm the attached IAM role/user can call `DetectModerationLabels` in your target region:
```bash
aws rekognition detect-moderation-labels \
  --image-bytes fileb://sample.jpg \
  --min-confidence 50 \
  --region us-east-1
```
If you see `AccessDeniedException`, verify the IAM policy includes `rekognition:DetectModerationLabels` and that Rekognition is enabled in your chosen region (`us-east-1`, `us-west-2`, `eu-west-1`, etc.).

## 3. Optional CloudWatch Logs & SES
- **CloudWatch Logs**: Set `CLOUDWATCH_LOGS_ENABLED=true` and `CLOUDWATCH_LOG_GROUP=/imgmod/backend`.
- **Amazon SES**: Verify your sender address/domain in the SES console, request production access if sending to unverified recipients, and set `SES_ENABLED=true` + `SES_SENDER_EMAIL`.

## 4. Estimated AWS Costs (Pay-As-You-Go, us-east-1)

| Service | Pricing Model | Est. Cost per 1,000 Images (~2 MB avg) |
|---|---|---|
| **Amazon Rekognition (`DetectModerationLabels`)** | \$1.00 per 1,000 images (first 1M/month) | ~\$1.00 |
| **Amazon S3 (Standard)** | \$0.023/GB-month + \$0.005/1,000 PUTs | ~\$0.05/month |
| **Amazon DynamoDB (On-Demand)** | Pay per WCU/RCU (~2 writes + reads per image) | < \$0.02 |
| **CloudWatch Logs** | \$0.50/GB ingested | < \$0.05 |
| **EC2 (`t3.small` or `t3.medium`)** | Compute instance hosting Docker + NGINX | ~\$15–\$30/month |

*Pricing varies by region and AWS Free Tier eligibility.*
