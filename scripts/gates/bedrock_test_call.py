"""Gate test: one Claude Haiku call on Amazon Bedrock, to learn whether the account's AWS credits pay for Claude.

This is the "One Haiku call on Bedrock" row of docs/submission/README.md. It is not product code.

Run, with AWS credentials in the usual chain (environment variables, a profile, or SSO):

  AWS_REGION=us-west-2 uv run --with "anthropic[bedrock]" python scripts/gates/bedrock_test_call.py

Then wait 48 hours and open the AWS Billing console. If the charge for this call was paid by credits, credits
cover Claude. If it sits on the bill as an AWS Marketplace charge, they do not, and the project pays for live
calls directly (D6, option b). Either way the cost of this one call is far below one cent.

If the call is refused, read the error text. A new account may first have to enable the model or describe its
use case in the Bedrock console; the error says which.
"""

import os
import sys

from anthropic import AnthropicBedrockMantle

REGION = os.environ.get("AWS_REGION", "us-west-2")
MODEL = "anthropic.claude-haiku-5-5"  # Bedrock ids carry the "anthropic." prefix (docs/research/09-agents-llm.md)


def main() -> int:
    client = AnthropicBedrockMantle(aws_region=REGION)
    message = client.messages.create(
        model=MODEL,
        max_tokens=512,  # room for the model's own thinking before the one-word reply
        messages=[{"role": "user", "content": "Reply with the single word: ok"}],
    )
    reply = "".join(block.text for block in message.content if block.type == "text")
    print(
        f"model={message.model} region={REGION} stop_reason={message.stop_reason} reply={reply!r}"
    )
    print(
        f"input_tokens={message.usage.input_tokens} output_tokens={message.usage.output_tokens}"
    )
    print(
        "Call succeeded. Check the Billing console in 48 hours and tick the row in docs/submission/README.md."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
