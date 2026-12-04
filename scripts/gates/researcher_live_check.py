"""Gate test: run the Researcher once, live, on the demo's DetectionResult, and keep the raw output.

What goes live: the web tools (search, page and image fetches behind the SSRF guard, the FCC and UPC lookups)
and one Claude call through llm.run's provider layer. What gets recorded: the tool records only, under
fixtures/tools/ (the demo job replays them). The model answer is NOT written as a fixture: the demo's
downstream stages are keyed by the example VerifiedProduct, so the demo keeps a seeded answer
(`manage.py seed_fixture researcher`). The raw answer, the settled VerifiedProduct, the evidence summary and the
token usage go to --out.

Run from backend/, with AWS credentials (profile or role) and Bedrock access to Claude Sonnet 4.6:

  LLM_PROVIDER=bedrock LLM_RECORD=1 AWS_REGION=us-west-2 \
    BEDROCK_MODEL_IDS=sonnet-5.5=global.anthropic.claude-sonnet-4-6 \
    BEDROCK_STANDIN_API_VERSION=bedrock-2023-05-31 \
    uv run python ../scripts/gates/researcher_live_check.py [--dry] [--out DIR]

--dry gathers the evidence live (tool records are written) and prints the request's size, but sends nothing to
the model. Cost: about $0.05 to $0.20 a call (Sonnet 4.6, $3 per million input tokens and $15 per million output
tokens, images about 1,600 input tokens each); a repair retry doubles it.
"""

# ruff: noqa: E402 - Django is set up before the backend's modules are imported.
import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from agents import llm
from agents.llm import providers
from agents.researcher import rules
from agents.researcher import run as researcher
from jobs import demo
from jobs.models import Job
from jobs.validation import ContractError, validate

PRICE_IN, PRICE_OUT = 3.0, 15.0  # dollars per million tokens, Claude Sonnet 4.6


def summary(evidence) -> dict:
    return {
        "candidates": [
            {
                "index": found.index,
                "searches": [{"query": query, "results": len(record.get("results", [])), "error": record.get("error")} for query, record in found.searches],
                "fetches": [{"url": url, "error": record.get("error")} for url, record in found.fetches],
                "pages": [{"id": page.source_id, "kind": page.kind, "url": page.final_url, "images": [image.pointer for image in page.images]} for page in found.pages],
                "image_failures": [list(item) for item in found.image_failures],
            }
            for found in evidence.candidates
        ],
        "lookups": [{"tool": item.tool, "arguments": item.arguments, "validated": item.validated} for item in evidence.lookups],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "work" / "researcher-live"))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    from agents.researcher import gather

    gather._store = lambda *_: None  # no job storage here: the images are read, not copied
    researcher.media_index = lambda job: None  # and no frames: the demo's video is not filmed yet
    detection = demo.recorded_output("detection_result")
    job = Job(id=uuid.uuid4(), replay=False)
    started = time.time()
    with llm.recording():  # the tool records are written here, and only the tool records
        content, offered, evidence = researcher._blocks(job, detection)
    (out / "evidence.json").write_text(json.dumps(summary(evidence), indent=2))
    print(f"gathered in {time.time() - started:.0f}s: {json.dumps(summary(evidence))[:1500]}")
    call = llm.make_call(researcher.STAGE, content, researcher.Verification)
    print(f"request key {llm.call_key(call)}, {len(call.blocks)} blocks, provider {call.provider}")
    if args.dry:
        return
    token = researcher._OFFERED.set(offered)
    try:
        answer = providers.call_model(call, researcher.Verification)
    finally:
        researcher._OFFERED.reset(token)
    raw = answer.output.model_dump(mode="json", by_alias=True, exclude_unset=True)
    settled = rules.settle(raw, offered)
    (out / "model_answer.json").write_text(json.dumps(raw, indent=2))
    (out / "verified_product.json").write_text(json.dumps(settled, indent=2))
    usage = answer.usage
    cost = (usage.get("input_tokens", 0) * PRICE_IN + usage.get("output_tokens", 0) * PRICE_OUT) / 1e6
    (out / "usage.json").write_text(json.dumps({"model_id": answer.model_id, "usage": usage, "cost_usd": round(cost, 4)}, indent=2))
    try:
        validate("verified_product", settled)
        print("settled answer fits the JSON Schema")
    except ContractError as error:
        print("SCHEMA ERROR", error)
    print(f"model {answer.model_id}, usage {usage}, cost about ${cost:.3f}; output in {out}")
    print(json.dumps(settled, indent=2))


if __name__ == "__main__":
    main()
