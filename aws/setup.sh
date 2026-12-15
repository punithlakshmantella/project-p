#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="${STACK_NAME:-imgmod-pipeline}"
AWS_REGION="${AWS_REGION:-us-east-1}"
BUCKET_NAME="${S3_BUCKET_NAME:-}"
TABLE_PREFIX="${DYNAMODB_TABLE_PREFIX:-imgmod_}"
FRONTEND_ORIGIN="${FRONTEND_ORIGIN:-http://localhost:5173}"

echo "1. Verifying AWS caller identity..."
aws sts get-caller-identity --region "$AWS_REGION"

echo "2. Validating CloudFormation template..."
aws cloudformation validate-template \
  --template-body file://aws/cloudformation.yaml \
  --region "$AWS_REGION"

echo "3. Checking Amazon Rekognition service access (dry call check via service API)..."
aws rekognition describe-collection --collection-id non-existent-check --region "$AWS_REGION" 2>&1 \
  | grep -E "ResourceNotFoundException|AccessDeniedException" || true

if [[ -z "$BUCKET_NAME" ]]; then
  echo "Set S3_BUCKET_NAME=<unique-bucket> and run with --deploy to provision AWS resources."
  exit 0
fi

if [[ "${1:-}" == "--deploy" ]]; then
  echo "4. Deploying CloudFormation stack $STACK_NAME..."
  aws cloudformation deploy \
    --stack-name "$STACK_NAME" \
    --template-file aws/cloudformation.yaml \
    --capabilities CAPABILITY_NAMED_IAM \
    --region "$AWS_REGION" \
    --parameter-overrides \
      BucketName="$BUCKET_NAME" \
      TablePrefix="$TABLE_PREFIX" \
      FrontendOrigin="$FRONTEND_ORIGIN"
  echo "Deployment complete."
fi
