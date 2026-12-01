# The first live model run: Amazon Nova 2 Lite, 2026-11-28

On 2026-11-28 the demo requests of three model stages were sent to Amazon Nova 2 Lite on Bedrock through the backend's model layer (`llm.run` with `LLM_PROVIDER=nova`). These are the first model calls this project's code has made. The three files here are the fixtures that run recorded. **The demo does not replay them:** it still replays the hand-written examples in `fixtures/`.

## What was sent

- **Model:** `global.amazon.nova-2-lite-v1:0`, Region `us-west-2`, reasoning at "medium", the answer as the input of one forced tool (`backend/agents/llm/nova.py`).
- **Requests:** the request each stage makes in the demo job, the one its seeded fixture is keyed by. Each stage got the hand-written example artifacts of `schemas/examples/hdd_demo/` as its inputs, so no answer here builds on another answer here.
- **How:** `scripts/gates/nova_stage_call.py <stage>`. It checks an answer as the stage's `run.py` does: the stage's rules inside the call, with one repair retry, then the JSON Schema.
- **Not sent:** the Detector's request, because the demo has no video and so no image. No job ran: `manage.py record_stage` needs a job that is not a replay job, and such a job has no frames and no iFixit records yet. No Claude model has been called.

## What came back

| Stage | Call | Input tokens | Output tokens | Seconds | Result |
|---|---|---|---|---|---|
| (test) | `scripts/gates/nova_test_call.py` | 1,000 | 149 | – | Answer through the forced tool, with a reasoning block |
| `teardown` | 1 | 6,015 | 6,219 | 57 | Broke one rule: two access paths left out parts that come off first |
| `teardown` | 2, the repair retry | 6,171 | 9,882 | 52 | **Passed**; recorded as `teardown.json` |
| `manual` | 1 | 6,212 | 31,514 | 172 | **Passed**; recorded as `manual.json` |
| `modeler` | 1 | 8,494 | 12,390 | 87 | Refused: `export` came as a string |
| `modeler` | 2, the repair retry | 8,584 | 6,269 | 48 | Refused: `export` came as the same string |
| `modeler`, after the fix below | 1 | 8,494 | 14,656 | 105 | **Passed**; recorded as `modeler.json` |

Total: 44,970 input tokens and 81,079 output tokens, $0.22 at $0.30 and $2.50 per million.

## What the run showed

- **Reasoning and a forced tool choice work together.** AWS's guide did not say so.
- **A nested object came back as a string, every time.** In all three Modeler answers the ScenePlan's `export` object was the string `{"glb": True, "thumbnail": true, "usdz_exploded": true}`, with Python's `True` in it. The rest of each answer was well formed. `nova.unwrapped` now reads such a string back into the object the schema asks for, and the next call passed. Checked afterwards without a call: with `export` read that way, the first refused answer passes every rule, and the second breaks one (the spindle motor lies outside the drive's envelope).
- **Most of the output is reasoning.** Going by the size of each answer, about nine tenths of the output tokens were reasoning. The Manual's call used 31,514 of its 32,000 tokens and the Modeler's 14,656 of its 16,000. A call that reaches the ceiling has no answer and is still paid for, so these two calls are one long thought away from failing. Nobody has tried reasoning at "low".
- **The rules check structure, not facts.** Read by hand, not measured:
  - `teardown.json` has the template's 11 parts in the example's order. It cites only the category template, because the request carries no guide text (the live iFixit client is not built); the hand-written example cites guide steps.
  - `manual.json` has 14 steps where the example has 16. Three steps say to unscrew "clockwise", which is the wrong way. The lid step tells the reader to undo eight screws, seven around the edge and one under the label, where its input lists seven in all.
  - `modeler.json` has 23 parts where the example has 29: one lid screw instead of six and the hidden one.

## What it does not show

How Nova reads a video's frames, how its answers chain from one stage to the next, or what a second run of the same request returns. One run of each request is one sample.
