"""Gate test: send one model stage's demo request to Amazon Nova and keep what comes back, outside fixtures/.

Why not `manage.py record_stage`: it runs a stage of a job that is not a replay job, and such a job has no
frames (no video is filmed) and no iFixit records (the live iFixit client is not built). The demo's own
requests need neither. This script builds the request a stage makes in the demo job, the one its seeded
fixture is keyed by, sends it through llm.run with LLM_PROVIDER=nova, checks the answer as the stage's run.py
does, and writes the recorded fixture, every raw response and the checked artifact under --out. It moves
settings.FIXTURES_ROOT there first, so the repository's seeded fixtures stay as they are. It is not product
code, and it reads the stages' private names to set what their run() sets.

Each stage gets the hand-written example artifacts as its inputs, so the answers of two stages do not build
on each other. The Detector is left out: its demo request carries no image.

Run from backend/, with AWS credentials in the usual chain or a Bedrock API key in AWS_BEARER_TOKEN_BEDROCK:

  LLM_PROVIDER=nova LLM_RECORD=1 AWS_REGION=us-west-2 \
    uv run python ../scripts/gates/nova_stage_call.py <teardown|manual|modeler> [--dry] [--out DIR]

--dry sends nothing: it prints the request's size and its fixture key. --out defaults to work/nova-run/ at
the repository root, which git ignores.

Cost: one call is at most the stage's max_tokens of output, $0.04 at 16,000 tokens and $0.08 at 32,000 (Nova 2
Lite: $0.30 per million input tokens, $2.50 per million output tokens, reasoning billed as output), and a
repair retry doubles it. The first run, on 2026-11-28, is in docs/research/nova-run-2026-11-28/.
"""

# ruff: noqa: E402 - Django is set up before the backend's modules are imported.
import argparse
import json
import os
import sys
import time
from importlib import import_module
from pathlib import Path
from typing import Any

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.conf import settings
from pydantic import ValidationError

from agents import llm
from agents.llm import nova
from jobs import demo
from jobs.models import Kind
from jobs.pipeline import STAGES
from jobs.validation import validate

PRICE_IN, PRICE_OUT = 0.30, 2.50  # dollars per million tokens, Nova 2 Lite on the global profile
STAGE_NAMES = ("teardown", "manual", "modeler")


def prepare(name: str) -> tuple[Any, list[Any], Any, Any, Any]:
    """(the stage's run module, its demo request's blocks, the context variable its run() sets, the value,
    the step its run() applies to the answer)."""
    stage = import_module(f"agents.{name}.run")
    inputs = {str(kind): demo.recorded_output(kind) for kind in STAGES[name].reads}
    if name == "teardown":
        verified = inputs[Kind.VERIFIED_PRODUCT]
        found = stage.find(demo.demo_job(), verified)
        blocks = stage.request.blocks(verified, found)
        return stage, blocks, stage._found, found, lambda answer: stage.rules.settle(answer, found)
    checked = stage._inputs(inputs)
    return stage, stage.request.blocks(checked), stage._INPUTS, checked, stage.rules.tidy


class Logged:
    """The Bedrock client, with every response written to a file before anything reads it."""

    def __init__(self, client: Any, name: str, out: Path) -> None:
        self.client, self.name, self.out, self.attempts = client, name, out, 0

    def converse(self, **params: Any) -> dict[str, Any]:
        self.attempts += 1
        stem = f"{self.name}.attempt{self.attempts}"
        if self.attempts > 1:
            repair = params["messages"][0]["content"][-1]["text"]
            (self.out / f"{stem}.repair.txt").write_text(repair, encoding="utf-8")
        started = time.monotonic()
        response = self.client.converse(**params)
        seconds = round(time.monotonic() - started, 1)
        usage = response["usage"]
        record = {
            "attempt": self.attempts,
            "seconds": seconds,
            "modelId": params["modelId"],
            "stopReason": response["stopReason"],
            "usage": usage,
            "content": response["output"]["message"]["content"],
        }
        text = json.dumps(record, indent=2, default=repr, ensure_ascii=False)
        (self.out / f"{stem}.raw.json").write_text(text, encoding="utf-8")
        cost = usage["inputTokens"] * PRICE_IN / 1e6 + usage["outputTokens"] * PRICE_OUT / 1e6
        print(
            f"attempt {self.attempts}: stop={response['stopReason']} in={usage['inputTokens']} "
            f"out={usage['outputTokens']} seconds={seconds} cost=${cost:.4f}",
            flush=True,
        )
        return response


def sizes(name: str, stage: Any, blocks: list[Any]) -> None:
    call = llm.make_call(name, blocks, stage.OUTPUT)
    params = nova.converse_params(call)
    system = len(params["system"][0]["text"])
    user = sum(len(block.get("text", "")) for block in params["messages"][0]["content"])
    schema = len(json.dumps(params["toolConfig"]["tools"][0]["toolSpec"]["inputSchema"]))
    example = len(json.dumps(demo.recorded_output(STAGES[name].writes[0])))
    key = llm.call_key(call)
    committed = (Path(settings.FIXTURES_ROOT) / name / f"{key}.json").is_file()
    print(
        f"{name}: system={system} user={user} schema={schema} chars; example answer={example} chars; "
        f"maxTokens={params['inferenceConfig']['maxTokens']} "
        f"reasoning={params['additionalModelRequestFields']['reasoningConfig']['maxReasoningEffort']}"
    )
    print(f"{name}: key={key}; the repository has a fixture under this key: {committed}")


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("stage", choices=STAGE_NAMES)
    parser.add_argument("--dry", action="store_true", help="send nothing; print the request's size and key")
    parser.add_argument("--out", type=Path, default=Path(settings.DATA_ROOT) / "work" / "nova-run")
    options = parser.parse_args()
    name, out = options.stage, options.out.resolve()
    stage, blocks, variable, value, finish = prepare(name)
    if options.dry:
        sizes(name, stage, blocks)
        return 0
    if settings.LLM_PROVIDER != "nova" or not settings.LLM_RECORD:
        raise SystemExit("set LLM_PROVIDER=nova and LLM_RECORD=1")
    out.mkdir(parents=True, exist_ok=True)
    make_client = nova.make_client
    nova.make_client = lambda call: Logged(make_client(call), name, out)
    # The request is built. From here on a fixture is written under --out, never into the repository's.
    settings.FIXTURES_ROOT = out / "fixtures"
    token = variable.set(value)
    try:
        with llm.recording():
            answer = llm.run(name, blocks, stage.OUTPUT, replay=False)
    except ValidationError as error:
        (out / f"{name}.failed.txt").write_text(str(error), encoding="utf-8")
        print(f"{name}: the answer broke the stage's rules, and so did the repair retry's")
        return 1
    except llm.LLMError as error:
        print(f"{name}: {error}")
        return 1
    finally:
        variable.reset(token)
    payload = finish(answer.model_dump(mode="json", by_alias=True, exclude_unset=True))
    kind = STAGES[name].writes[0]
    validate(kind, payload)
    path = out / f"{name}.{kind}.json"
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"{name}: the answer passed the stage's rules and the JSON Schema; stored {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
