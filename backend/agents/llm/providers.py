"""The live providers: the Anthropic SDK on Amazon Bedrock (bedrock-runtime) or on the first-party API.

llm-replay requirements 1, 2 and 9. Nothing here runs in replay mode. The SDK is imported inside make_client,
so tests and replay jobs never load a network client. Neither provider has been called over the network yet:
the team's AWS account cannot call a Claude model (docs/deployment.md). Bedrock's data retention is not set
here, because the Messages API of the SDK (anthropic 2.12) has no request field for it.

Why bedrock-runtime and not Mantle (AWS's model cards for the three 5.5 models, read 2026-11-22): the Mantle
endpoint serves Haiku 5.5 and Sonnet 5.5 only in us-gov-west-1, and Opus 5.5 in us-east-1 but not us-west-2.
bedrock-runtime serves all three from us-west-2, through an inference profile only (no in-Region id). The
global profile is used because it costs what Anthropic's own API costs; a geographic one (`us.`) costs 10%
more (docs/research/09-agents-llm.md).

A third live provider, "nova", calls Amazon Nova through another API; call_model hands it to nova.py. It is
the one provider that has answered (2026-11-28).
"""

import base64
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ValidationError

from .blocks import Block, Guide, Image, Text, ToolOutput, canonical_json
from .canonical import Call

if TYPE_CHECKING:
    from anthropic import Anthropic
    from anthropic.lib.bedrock import AnthropicBedrock

LIVE = ("bedrock", "anthropic", "nova")
# The one Amazon model the nova provider calls, whatever Claude model a prompt names (nova.py says why).
NOVA_2_LITE = "global.amazon.nova-2-lite-v1:0"
# Logical model name -> the model id each provider knows it by. The fixture key holds the logical name.
# On Bedrock the id is a global inference profile (see the module's docstring).
MODEL_IDS = {
    "opus-5.5": {
        "anthropic": "claude-opus-5-5",
        "bedrock": "global.anthropic.claude-opus-5-5",
        "nova": NOVA_2_LITE,
    },
    "sonnet-5.5": {
        "anthropic": "claude-sonnet-5-5",
        "bedrock": "global.anthropic.claude-sonnet-5-5",
        "nova": NOVA_2_LITE,
    },
    "haiku-5.5": {
        "anthropic": "claude-haiku-5-5",
        "bedrock": "global.anthropic.claude-haiku-5-5",
        "nova": NOVA_2_LITE,
    },
}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
REPAIR = (
    "Your previous answer to this request did not validate against the output schema:\n{error}\n"
    "Answer again, and follow the schema exactly."
)


class LLMError(RuntimeError):
    """A live call that returned no usable answer."""


@dataclass(frozen=True)
class Answer[M: BaseModel]:
    output: M
    model_id: str
    usage: dict[str, Any]


def api_content(blocks: tuple[Block, ...]) -> list[dict[str, Any]]:
    """The request's content blocks as the Messages API takes them: images as base64, at most 5 MB each."""
    content: list[dict[str, Any]] = []
    for block in blocks:
        match block:
            case Text(text=text):
                content.append({"type": "text", "text": text})
            case Image(identity=identity, media_type=media_type):
                data = block.load()
                if len(data) > MAX_IMAGE_BYTES:
                    raise LLMError(f"image {identity} has {len(data)} bytes; the limit is {MAX_IMAGE_BYTES}")
                encoded = base64.b64encode(data).decode()
                source = {"type": "base64", "media_type": media_type, "data": encoded}
                content.append({"type": "image", "source": source})
            case Guide(guideid=guideid, revisionid=revisionid, text=text):
                heading = f"iFixit guide {guideid}, revision {revisionid}"
                content.append({"type": "text", "text": f"{heading}:\n{text}"})
            case ToolOutput(tool=tool, arguments=arguments, content=result):
                content.append({"type": "text", "text": f"{tool} {canonical_json(arguments)}:\n{result}"})
    return content


def api_params(call: Call, output_model: type[BaseModel]) -> dict[str, Any]:
    """The keyword arguments of `client.messages.parse` for this call and its provider.

    The schema goes in `output_config.format`, as `messages.parse` itself would put it, and `output_format` is
    left out on purpose. With `output_format` the SDK validates the answer text inside `parse` and raises a
    ValidationError before the caller sees the response, so a refusal (stop reason "refusal") or a cut-off
    answer ("max_tokens") would reach us as a validation error and get a pointless repair retry. Without it
    `parse` returns the response untouched, call_model reads the stop reason first and validates after.
    """
    from anthropic import transform_schema

    prompt = call.prompt
    json_schema = {"type": "json_schema", "schema": transform_schema(output_model)}
    params: dict[str, Any] = {
        "model": call.model_id or MODEL_IDS[prompt.model][call.provider],
        "max_tokens": prompt.max_tokens,
        "system": prompt.system,
        "messages": [{"role": "user", "content": api_content(call.blocks)}],
        "thinking": {"type": prompt.thinking},
        "output_config": {"effort": prompt.effort, "format": json_schema},
    }
    # No tool_choice: it stays on auto, because Opus 5.5 rejects a forced tool choice (requirement 2).
    if call.tools:
        params["tools"] = [dict(tool) for tool in call.tools]
    if call.api_version:
        # The SDK's Bedrock client fills in `anthropic_version` only when the body has none, and extra_body is
        # merged into the body last, so this value is the one Bedrock reads.
        params["extra_body"] = {"anthropic_version": call.api_version}
    return params


def make_client(call: Call) -> "Anthropic | AnthropicBedrock":
    if call.provider == "bedrock":
        from anthropic.lib.bedrock import AnthropicBedrock

        # Credentials come from the AWS credential chain (the instance role on the VM), or from a Bedrock API
        # key in AWS_BEARER_TOKEN_BEDROCK, which the SDK reads itself.
        return AnthropicBedrock(aws_region=call.region or None)
    from anthropic import Anthropic

    return Anthropic()


def call_model[M: BaseModel](call: Call, output_model: type[M]) -> Answer[M]:
    """One structured call, and one repair retry with the validation error appended (requirement 2)."""
    if call.provider == "nova":
        from . import nova

        return nova.call_model(call, output_model)
    client = make_client(call)
    params = api_params(call, output_model)
    response = client.messages.parse(**params)
    try:
        output = _validated(call, response, output_model)
    except ValidationError as error:
        content = [*params["messages"][0]["content"], {"type": "text", "text": REPAIR.format(error=error)}]
        retry: dict[str, Any] = {**params, "messages": [{"role": "user", "content": content}]}
        response = client.messages.parse(**retry)
        output = _validated(call, response, output_model)
    return Answer(output=output, model_id=response.model, usage=response.usage.model_dump(mode="json"))


def _validated[M: BaseModel](call: Call, response: Any, output_model: type[M]) -> M:
    """The answer in `response`, or LLMError when the stop reason says there is none.

    The stop reason is read before the text is validated: a refusal or an answer cut off at max_tokens has no
    structured answer, and its text is not worth a repair retry. Only a ValidationError on text from a call
    that ended normally leaves here, and call_model retries it once.
    """
    if response.stop_reason == "refusal":
        raise LLMError(f"stage {call.stage}: the model declined to answer")
    if response.stop_reason not in ("end_turn", "stop_sequence"):
        raise LLMError(f"stage {call.stage}: no structured answer (stop reason {response.stop_reason})")
    text = "".join(block.text for block in response.content if block.type == "text")
    return output_model.model_validate_json(text)
