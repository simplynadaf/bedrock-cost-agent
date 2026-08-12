"""AWS Cost Agent - AI Agent that answers questions about your AWS bill.

Built with Amazon Bedrock (Nova Pro) + AWS Cost Explorer.
No frameworks. No LangChain. No CrewAI. Just boto3.

Usage:
    python3 agent.py
    python3 agent.py --ask "How much did I spend this month?"
"""

import boto3
import json
import re
import sys
from datetime import datetime, timedelta

# Clients
bedrock = boto3.client('bedrock-runtime', region_name='us-east-1')
ce = boto3.client('ce', region_name='us-east-1')

MODEL_ID = 'amazon.nova-pro-v1:0'


# ═══════════════════════════════════════════════════════════
# TOOLS - Real AWS Cost Explorer calls
# ═══════════════════════════════════════════════════════════

def get_cost_summary(start_date: str, end_date: str) -> dict:
    """Get total AWS cost for a date range."""
    response = ce.get_cost_and_usage(
        TimePeriod={'Start': start_date, 'End': end_date},
        Granularity='MONTHLY',
        Metrics=['UnblendedCost']
    )
    total = 0.0
    for result in response['ResultsByTime']:
        total += float(result['Total']['UnblendedCost']['Amount'])

    return {
        "total_cost": f"${total:.2f}",
        "currency": "USD",
        "period": f"{start_date} to {end_date}",
    }


def get_service_costs(start_date: str, end_date: str) -> dict:
    """Get cost breakdown by AWS service."""
    response = ce.get_cost_and_usage(
        TimePeriod={'Start': start_date, 'End': end_date},
        Granularity='MONTHLY',
        Metrics=['UnblendedCost'],
        GroupBy=[{'Type': 'DIMENSION', 'Key': 'SERVICE'}]
    )

    services = []
    for result in response['ResultsByTime']:
        for group in result['Groups']:
            cost = float(group['Metrics']['UnblendedCost']['Amount'])
            if cost > 0.01:
                services.append({
                    "service": group['Keys'][0],
                    "cost": f"${cost:.2f}"
                })

    services.sort(key=lambda x: float(x['cost'].replace('$', '')), reverse=True)
    return {"services": services[:10], "period": f"{start_date} to {end_date}"}


def get_daily_costs(start_date: str, end_date: str) -> dict:
    """Get daily cost trend."""
    response = ce.get_cost_and_usage(
        TimePeriod={'Start': start_date, 'End': end_date},
        Granularity='DAILY',
        Metrics=['UnblendedCost']
    )

    days = []
    for result in response['ResultsByTime']:
        days.append({
            "date": result['TimePeriod']['Start'],
            "cost": f"${float(result['Total']['UnblendedCost']['Amount']):.2f}"
        })

    return {"daily_costs": days, "period": f"{start_date} to {end_date}"}


# ═══════════════════════════════════════════════════════════
# TOOL DEFINITIONS (Bedrock format)
# ═══════════════════════════════════════════════════════════

TOOLS = [
    {
        "toolSpec": {
            "name": "get_cost_summary",
            "description": "Get the total AWS cost for a specified date range. Returns the total spend in USD.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "start_date": {
                            "type": "string",
                            "description": "Start date in YYYY-MM-DD format"
                        },
                        "end_date": {
                            "type": "string",
                            "description": "End date in YYYY-MM-DD format"
                        }
                    },
                    "required": ["start_date", "end_date"]
                }
            }
        }
    },
    {
        "toolSpec": {
            "name": "get_service_costs",
            "description": "Get AWS cost breakdown by service for a date range. Shows top 10 services by spend.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "start_date": {
                            "type": "string",
                            "description": "Start date in YYYY-MM-DD format"
                        },
                        "end_date": {
                            "type": "string",
                            "description": "End date in YYYY-MM-DD format"
                        }
                    },
                    "required": ["start_date", "end_date"]
                }
            }
        }
    },
    {
        "toolSpec": {
            "name": "get_daily_costs",
            "description": "Get day-by-day AWS spending trend for a date range. Useful for spotting spikes.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "start_date": {
                            "type": "string",
                            "description": "Start date in YYYY-MM-DD format"
                        },
                        "end_date": {
                            "type": "string",
                            "description": "End date in YYYY-MM-DD format"
                        }
                    },
                    "required": ["start_date", "end_date"]
                }
            }
        }
    }
]


# ═══════════════════════════════════════════════════════════
# TOOL EXECUTOR
# ═══════════════════════════════════════════════════════════

def execute_tool(tool_name: str, tool_input: dict) -> dict:
    """Execute a tool and return the result."""
    if tool_name == "get_cost_summary":
        return get_cost_summary(tool_input["start_date"], tool_input["end_date"])
    elif tool_name == "get_service_costs":
        return get_service_costs(tool_input["start_date"], tool_input["end_date"])
    elif tool_name == "get_daily_costs":
        return get_daily_costs(tool_input["start_date"], tool_input["end_date"])
    else:
        return {"error": f"Unknown tool: {tool_name}"}


# ═══════════════════════════════════════════════════════════
# AGENT LOOP
# ═══════════════════════════════════════════════════════════

def run_agent(user_message: str) -> str:
    """Run the agent loop until it produces a final answer."""

    messages = [{"role": "user", "content": [{"text": user_message}]}]

    system_prompt = [{"text": """You are an AWS Cost Analyst agent. You help users understand their AWS spending.
You have access to AWS Cost Explorer tools. Use them to answer questions about costs.
Today's date is """ + datetime.now().strftime("%Y-%m-%d") + """.
When users ask about costs without specifying dates, default to the current month or last 30 days.
Always provide specific numbers and be concise."""}]

    print(f"\n{'='*60}")
    print(f"  User: {user_message}")
    print(f"{'='*60}")

    iteration = 0
    max_iterations = 5

    while iteration < max_iterations:
        iteration += 1

        response = bedrock.converse(
            modelId=MODEL_ID,
            messages=messages,
            system=system_prompt,
            toolConfig={"tools": TOOLS}
        )

        output = response["output"]["message"]
        messages.append(output)

        stop_reason = response["stopReason"]

        if stop_reason == "tool_use":
            # Agent wants to use tools
            tool_results = []
            for block in output["content"]:
                if "toolUse" in block:
                    tool = block["toolUse"]
                    print(f"  Tool: {tool['name']}({json.dumps(tool['input'])})")

                    result = execute_tool(tool["name"], tool["input"])
                    print(f"  Result: {json.dumps(result, indent=2)[:200]}")

                    tool_results.append({
                        "toolResult": {
                            "toolUseId": tool["toolUseId"],
                            "content": [{"json": result}]
                        }
                    })

            messages.append({"role": "user", "content": tool_results})

        elif stop_reason == "end_turn":
            # Agent is done - extract final text
            final_text = ""
            for block in output["content"]:
                if "text" in block:
                    final_text += block["text"]

            # Strip <thinking> tags from Nova Pro
            final_text = re.sub(r'<thinking>.*?</thinking>\s*', '', final_text, flags=re.DOTALL)
            final_text = final_text.strip()

            print(f"\n  Agent: {final_text}")
            print(f"{'='*60}\n")
            return final_text

    return "Agent reached max iterations without a final answer."


# ═══════════════════════════════════════════════════════════
# LAMBDA HANDLER (for deployment)
# ═══════════════════════════════════════════════════════════

def handler(event, context):
    """Lambda handler for API Gateway integration."""
    user_message = event.get("message", "What is my total AWS spend this month?")
    response = run_agent(user_message)
    return {
        "statusCode": 200,
        "body": json.dumps({"response": response})
    }


# ═══════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--ask":
        question = " ".join(sys.argv[2:])
        run_agent(question)
    else:
        # Default demo questions
        questions = [
            "How much have I spent on AWS this month?",
            "Which services are costing me the most?",
            "Show me my daily spending for the last 7 days.",
        ]
        for q in questions:
            run_agent(q)
