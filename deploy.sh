#!/bin/bash
# Deploy the Bedrock Cost Agent to AWS Lambda

set -e

FUNCTION_NAME="bedrock-cost-agent"
ROLE_NAME="bedrock-agent-lambda-role"
REGION="us-east-1"

echo "=== Deploying Bedrock Cost Agent ==="
echo ""

# Package
echo "1. Packaging..."
zip -j agent.zip agent.py
echo "   Done: agent.zip"

# Check if function exists
if aws lambda get-function --function-name $FUNCTION_NAME --region $REGION 2>/dev/null; then
    echo "2. Updating existing function..."
    aws lambda update-function-code \
        --function-name $FUNCTION_NAME \
        --zip-file fileb://agent.zip \
        --region $REGION \
        --query "LastModified" --output text
else
    echo "2. Creating new function..."
    
    # Get role ARN
    ROLE_ARN=$(aws iam get-role --role-name $ROLE_NAME --query "Role.Arn" --output text 2>/dev/null)
    
    if [ -z "$ROLE_ARN" ]; then
        echo "   ERROR: Role $ROLE_NAME not found. Create it first."
        exit 1
    fi
    
    aws lambda create-function \
        --function-name $FUNCTION_NAME \
        --runtime python3.12 \
        --handler agent.handler \
        --role $ROLE_ARN \
        --timeout 30 \
        --memory-size 256 \
        --zip-file fileb://agent.zip \
        --region $REGION
fi

echo ""
echo "3. Testing..."
aws lambda invoke \
    --function-name $FUNCTION_NAME \
    --payload '{"message": "How much did I spend this month?"}' \
    --region $REGION \
    /tmp/response.json

echo "   Response:"
cat /tmp/response.json | python3 -m json.tool

echo ""
echo "=== Deploy complete ==="
