"""Gate test: one Amazon Nova 2 Lite call on Bedrock, shaped like the backend's own calls.

It sends what backend/agents/llm/nova.py sends: reasoning switched on, one tool whose input is the answer, and
the tool choice forced to that tool. AWS's guide does not say whether reasoning and a forced tool choice go
together, so this call is how we find out before a stage runs. It is not product code.

Result on 2026-11-28: stop reason tool_use, one answer ({'word': 'ok', 'letters': 2}), a reasoning block
present, 1,000 input and 149 output tokens. So they do go together.

Run, with AWS credentials in the usual chain, or with a Bedrock API key in AWS_BEARER_TOKEN_BEDROCK (the
Bedrock console makes a short-term one that lasts as long as the console session, 12 hours at most):

  AWS_REGION=us-west-2 uv run --with boto3 python scripts/gates/nova_test_call.py

Cost: a few hundred tokens, far below one cent (Nova 2 Lite: $0.30 per million input tokens, $2.50 per million
output tokens, reasoning billed as output).
"""

import os
import sys

import boto3

REGION = os.environ.get("AWS_REGION", "us-west-2")
MODEL = "global.amazon.nova-2-lite-v1:0"
ANSWER = {
    "name": "answer",
    "description": "Give the answer to the request. The input of this tool is the whole answer.",
    "inputSchema": {
        "json": {
            "type": "object",
            "properties": {"word": {"type": "string"}, "letters": {"type": "integer"}},
            "required": ["word", "letters"],
            "additionalProperties": False,
        }
    },
}


def main() -> int:
    client = boto3.client("bedrock-runtime", region_name=REGION)
    response = client.converse(
        modelId=MODEL,
        system=[{"text": "You answer through the answer tool."}],
        messages=[{"role": "user", "content": [{"text": "Give the word 'ok' and how many letters it has."}]}],
        inferenceConfig={"maxTokens": 2000},
        toolConfig={"tools": [{"toolSpec": ANSWER}], "toolChoice": {"tool": {"name": "answer"}}},
        additionalModelRequestFields={"reasoningConfig": {"type": "enabled", "maxReasoningEffort": "low"}},
    )
    blocks = response["output"]["message"]["content"]
    answers = [block["toolUse"]["input"] for block in blocks if "toolUse" in block]
    usage = response["usage"]
    print(f"model={MODEL} region={REGION} stop_reason={response['stopReason']} answer={answers}")
    print(f"input_tokens={usage['inputTokens']} output_tokens={usage['outputTokens']}")
    print(f"reasoning block present: {any('reasoningContent' in block for block in blocks)}")
    return 0 if response["stopReason"] == "tool_use" and len(answers) == 1 else 1


if __name__ == "__main__":
    sys.exit(main())
