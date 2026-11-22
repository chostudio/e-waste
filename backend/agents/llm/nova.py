"""Amazon Nova on Bedrock, through the Converse API (LLM_PROVIDER=nova).

Why it exists: on 2026-11-22 the team's AWS account could call no Claude model on Bedrock (docs/deployment.md,
"Before the first Claude call on Bedrock"), and Nova 2 Lite answered in the Bedrock playground. No call has
been made through this module yet.

What AWS's pages say, and what this module does about it (the Nova 2 Lite model card and the Nova 2 developer
guide, "Using tools" and "Extended thinking", read 2026-11-22):

- Nova 2 Lite does not support Bedrock's structured outputs (`outputConfig.textFormat`). The guide's way to a
  structured answer is one tool whose input schema is the answer's schema, with the tool choice forced to it.
  That is what a call sends; the answer is the tool call's input.
- Reasoning is off by default and has three levels. With "high" a request must leave out `maxTokens`, and
  the guide says the output can then pass 65,000 tokens. Every call here keeps its token ceiling, so "medium"
  is the highest level asked for (REASONING). Reasoning tokens are billed as output tokens.
- The guide advises tool schemas no deeper than two levels "for best performance". The pipeline's schemas are
  deeper, and nobody has measured what that costs in answer quality.

boto3 is imported inside make_client, so tests and replay jobs load no network client.
"""

from typing import Any

from pydantic import BaseModel, ValidationError

from .blocks import Block, Guide, Image, Text, ToolOutput, canonical_json
from .canonical import Call
from .providers import MAX_IMAGE_BYTES, MODEL_IDS, REPAIR, Answer, LLMError

ANSWER_TOOL = "answer"
ANSWER_TOOL_DESCRIPTION = "Give the answer to the request. The input of this tool is the whole answer."
IMAGE_FORMATS = {"image/jpeg": "jpeg", "image/png": "png", "image/gif": "gif", "image/webp": "webp"}
# The prompt's effort -> Nova's reasoning level; see the module's docstring for why nothing maps to "high".
REASONING = {"low": "low", "medium": "medium", "high": "medium", "xhigh": "medium", "max": "medium"}
# A long answer takes minutes. One retry at most: a request that is sent twice is paid for twice.
READ_TIMEOUT_SECONDS = 900
MAX_ATTEMPTS = 2
DECLINED = ("content_filtered", "guardrail_intervened")


def converse_content(blocks: tuple[Block, ...]) -> list[dict[str, Any]]:
    """The request's content blocks as Converse takes them: images as bytes, everything else as text."""
    content: list[dict[str, Any]] = []
    for block in blocks:
        match block:
            case Text(text=text):
                content.append({"text": text})
            case Image(identity=identity, media_type=media_type):
                if media_type not in IMAGE_FORMATS:
                    raise LLMError(f"image {identity} is {media_type}; Nova reads {', '.join(IMAGE_FORMATS)}")
                data = block.load()
                if len(data) > MAX_IMAGE_BYTES:
                    raise LLMError(f"image {identity} has {len(data)} bytes; the limit is {MAX_IMAGE_BYTES}")
                content.append({"image": {"format": IMAGE_FORMATS[media_type], "source": {"bytes": data}}})
            case Guide(guideid=guideid, revisionid=revisionid, text=text):
                content.append({"text": f"iFixit guide {guideid}, revision {revisionid}:\n{text}"})
            case ToolOutput(tool=tool, arguments=arguments, content=result):
                content.append({"text": f"{tool} {canonical_json(arguments)}:\n{result}"})
    return content


def inlined(schema: dict[str, Any]) -> dict[str, Any]:
    """`schema` with every `$ref` replaced by the definition it names, and `$defs` gone.

    The Nova guide shows no tool schema with a reference in it, so none is sent. A schema that refers to
    itself cannot be written out this way and is refused.
    """
    definitions = schema.get("$defs", {})

    def walk(node: Any, open_refs: tuple[str, ...]) -> Any:
        if isinstance(node, list):
            return [walk(item, open_refs) for item in node]
        if not isinstance(node, dict):
            return node
        rest = {key: walk(value, open_refs) for key, value in node.items() if key not in ("$ref", "$defs")}
        if "$ref" not in node:
            return rest
        name = node["$ref"].removeprefix("#/$defs/")
        if name in open_refs:
            raise LLMError(f"the output schema refers to itself through {name}; Nova cannot take it")
        if name not in definitions:
            raise LLMError(f"the output schema has a reference this provider cannot follow: {node['$ref']}")
        return {**walk(definitions[name], (*open_refs, name)), **rest}

    return walk(schema, ())


def converse_params(call: Call) -> dict[str, Any]:
    """The keyword arguments of `client.converse` for this call."""
    prompt = call.prompt
    answer_tool = {
        "name": ANSWER_TOOL,
        "description": ANSWER_TOOL_DESCRIPTION,
        "inputSchema": {"json": inlined(dict(call.output_schema))},
    }
    reasoning = {"type": "enabled", "maxReasoningEffort": REASONING[prompt.effort]}
    return {
        "modelId": MODEL_IDS[prompt.model]["nova"],
        "system": [{"text": prompt.system}],
        "messages": [{"role": "user", "content": converse_content(call.blocks)}],
        "inferenceConfig": {"maxTokens": prompt.max_tokens},
        "toolConfig": {"tools": [{"toolSpec": answer_tool}], "toolChoice": {"tool": {"name": ANSWER_TOOL}}},
        "additionalModelRequestFields": {"reasoningConfig": reasoning},
    }


def make_client(call: Call) -> Any:
    import boto3
    from botocore.config import Config

    # Credentials come from the AWS credential chain, or from a Bedrock API key in AWS_BEARER_TOKEN_BEDROCK,
    # which botocore reads itself.
    config = Config(
        read_timeout=READ_TIMEOUT_SECONDS, retries={"total_max_attempts": MAX_ATTEMPTS, "mode": "standard"}
    )
    return boto3.client("bedrock-runtime", region_name=call.region or None, config=config)


def validated[M: BaseModel](call: Call, response: dict[str, Any], output_model: type[M]) -> M:
    """The answer in `response`, or LLMError when the stop reason says there is none.

    As in providers._validated, the stop reason is read first: an answer that was declined or cut off is not
    worth a repair retry. Only a ValidationError on a complete answer leaves here, and call_model retries it.
    """
    stop = response["stopReason"]
    if stop in DECLINED:
        raise LLMError(f"stage {call.stage}: the model declined to answer (stop reason {stop})")
    if stop != "tool_use":
        raise LLMError(f"stage {call.stage}: no structured answer (stop reason {stop})")
    tool_calls = [
        block["toolUse"] for block in response["output"]["message"]["content"] if "toolUse" in block
    ]
    answers = [tool_call["input"] for tool_call in tool_calls if tool_call["name"] == ANSWER_TOOL]
    if len(answers) != 1:
        raise LLMError(f"stage {call.stage}: the response holds no answer ({len(answers)} answer tool calls)")
    return output_model.model_validate(answers[0])


def call_model[M: BaseModel](call: Call, output_model: type[M]) -> Answer[M]:
    """One structured call, and one repair retry with the validation error appended (requirement 2)."""
    if call.tools:
        raise LLMError(f"stage {call.stage}: the Nova provider sends no tools besides the answer's own")
    params = converse_params(call)
    client = make_client(call)
    response = client.converse(**params)
    try:
        output = validated(call, response, output_model)
    except ValidationError as error:
        content = [*params["messages"][0]["content"], {"text": REPAIR.format(error=error)}]
        response = client.converse(**{**params, "messages": [{"role": "user", "content": content}]})
        output = validated(call, response, output_model)
    usage = response["usage"]
    counts = {"input_tokens": usage["inputTokens"], "output_tokens": usage["outputTokens"]}
    return Answer(output=output, model_id=params["modelId"], usage=counts)
