"""Gate test: one Claude Haiku call on Amazon Bedrock, to learn whether the account's credits pay for Claude.

This is the "One Haiku call on Bedrock" row of docs/submission/README.md. It is not product code.

Run, with AWS credentials in the usual chain (environment variables, a profile, or SSO), or with a Bedrock API
key in AWS_BEARER_TOKEN_BEDROCK (the Bedrock console makes a short-term one that lasts as long as the console
session, 12 hours at most):

  AWS_REGION=us-west-2 uv run --with "anthropic[bedrock]" python scripts/gates/bedrock_test_call.py

It calls the bedrock-runtime endpoint through the global inference profile, as the backend does
(backend/agents/llm/providers.py says why it is not Mantle).

Then wait 48 hours and open the AWS Billing console. If the charge for this call was paid by credits, credits
cover Claude. If it sits on the bill as an AWS Marketplace charge, they do not, and the project pays for live
calls directly (D6, option b). Either way the cost of this one call is far below one cent.

If the call is refused, read the error text. Three things can stand in the way, and the error says which
(docs/deployment.md, "Before the first Claude call on Bedrock"): Anthropic's use case form was never sent for
the account, the account's token quota for the model is 0, or the caller may not invoke the model.
"""

import os
import sys

from anthropic import AnthropicBedrock

REGION = os.environ.get("AWS_REGION", "us-west-2")
MODEL = "global.anthropic.claude-haiku-5-5"  # the global inference profile; there is no in-Region id


def main() -> int:
    client = AnthropicBedrock(aws_region=REGION)
    message = client.messages.create(
        model=MODEL,
        max_tokens=512,  # room for the model's own thinking before the one-word reply
        messages=[{"role": "user", "content": "Reply with the single word: ok"}],
    )
    reply = "".join(block.text for block in message.content if block.type == "text")
    print(f"model={message.model} region={REGION} stop_reason={message.stop_reason} reply={reply!r}")
    print(f"input_tokens={message.usage.input_tokens} output_tokens={message.usage.output_tokens}")
    print(
        "Call succeeded. Check the Billing console in 48 hours and tick the row in docs/submission/README.md."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
