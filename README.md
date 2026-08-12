# AWS Cost Agent

AI Agent that queries your AWS costs in plain English. Built with Amazon Bedrock (Nova Pro) and AWS Cost Explorer.

**150 lines of Python. Zero frameworks. Pure AWS.**

## What It Does

Ask your AWS bill anything:

```
$ python3 agent.py --ask "How much did I spend this month?"

  Agent: Your total AWS spend for August 2026 is $47.23 USD.
  Top services: EC2 ($28.40), S3 ($9.15), Lambda ($5.82)
```

## Architecture

```
User Question
     |
     v
[Amazon Bedrock - Nova Pro]
     |
     v (tool_use)
[Agent Loop]
     |
     +---> get_cost_summary()
     +---> get_service_costs()
     +---> get_daily_costs()
     |
     v
[AWS Cost Explorer API]
     |
     v
Plain English Answer
```

## How It Works

1. User asks a question about AWS costs
2. Bedrock Nova Pro decides which tool to call
3. Agent executes the tool (real Cost Explorer API)
4. Result sent back to Bedrock
5. Bedrock forms a natural language answer
6. Repeat if more data needed

The core is a simple `while True` loop:

```python
while True:
    response = bedrock.converse(
        modelId=MODEL_ID,
        messages=messages,
        toolConfig={"tools": TOOLS}
    )
    
    if stop_reason == "tool_use":
        result = execute_tool(name, input)
        messages.append(result)
    elif stop_reason == "end_turn":
        return final_answer
```

## Setup

### Prerequisites

- AWS account with Bedrock access (Nova Pro enabled)
- IAM role/user with permissions:
  - `bedrock:InvokeModel`
  - `ce:GetCostAndUsage`
- Python 3.9+
- boto3 (included in Lambda runtime)

### Run Locally

```bash
git clone https://github.com/SimplyNadaf/bedrock-cost-agent.git
cd bedrock-cost-agent

# Configure AWS credentials
aws configure

# Run the agent
python3 agent.py

# Ask a specific question
python3 agent.py --ask "Which service costs the most?"
```

### Deploy to Lambda

```bash
# Package
zip agent.zip agent.py

# Create function
aws lambda create-function \
  --function-name bedrock-cost-agent \
  --runtime python3.12 \
  --handler agent.handler \
  --role arn:aws:iam::YOUR_ACCOUNT:role/bedrock-agent-role \
  --timeout 30 \
  --memory-size 256 \
  --zip-file fileb://agent.zip

# Test
aws lambda invoke \
  --function-name bedrock-cost-agent \
  --payload '{"message": "How much did I spend this month?"}' \
  response.json

cat response.json
```

### IAM Policy Required

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream"
      ],
      "Resource": "arn:aws:bedrock:*::foundation-model/amazon.nova-*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ce:GetCostAndUsage",
        "ce:GetCostForecast"
      ],
      "Resource": "*"
    }
  ]
}
```

## Tools

| Tool | Description |
|------|-------------|
| `get_cost_summary` | Total spend for a date range |
| `get_service_costs` | Top 10 services by cost |
| `get_daily_costs` | Day-by-day spending trend |

## Cost

- ~$0.003 per agent request (Nova Pro pricing)
- Cost Explorer API: free for the first 10 requests/day

## Video Demo

Watch the full build: [YouTube - Tech with Sarvar](https://youtube.com/@TechwithSarvar)

## Author

**Sarvar Nadaf** - Cloud Architect | 7x AWS Certified

- LinkedIn: [sarvar04](https://linkedin.com/in/sarvar04)
- Dev.to: [sarvar_04](https://dev.to/sarvar_04)
- Web: [sarvarnadaf.com](https://sarvarnadaf.com)

## License

MIT
