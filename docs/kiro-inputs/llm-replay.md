# Spec input: llm-replay

Paste the section below into a new Kiro spec (requirements-first) named `llm-replay`. Background: `docs/research/09-agents-llm.md` §6 and `13-reuse-pipeline.md` §6.

---

Build `backend/agents/llm/`: the one function every stage calls, `llm.run(stage, inputs, output_model, *, replay=False)`, with three providers and a record/replay layer that also covers the tools and lookups in `backend/agents/tools/`. Each stage's `run.py` passes `replay=job.replay`. Replay mode means `LLM_PROVIDER=replay` or `replay=True`. Development, tests and CI run in replay mode and spend nothing.

**Requirements (EARS).**

1. THE module SHALL select the provider from `LLM_PROVIDER`: `bedrock` (Anthropic SDK Bedrock client, AWS credential chain), `anthropic` (first-party API), or `replay`.
2. THE module SHALL call `client.messages.parse()` with the stage's Pydantic model and `max_tokens`, and on a validation error SHALL retry once with the error text appended. It SHALL leave `tool_choice` on auto.
3. THE module SHALL mark the system prompt and tool definitions for prompt caching, and keep one model and effort level per conversation.
4. THE module SHALL compute a canonical request: provider-independent JSON with sorted keys, holding
   - the stage and the prompt version;
   - the logical model name (not the provider's model id, which differs between Bedrock and the first-party API), the effort and thinking settings, and `max_tokens`;
   - the system prompt;
   - the tool definitions and the output schema;
   - the messages, with outside content replaced by its identity, the way frames are:
     - a frame or label crop taken from the user's video: the SHA-256 of (video hash, ffmpeg settings, frame index, and the crop box for a crop);
     - iFixit guide content: its `(guideid, revisionid)`;
     - the result of a tool call or code lookup (`search`, `fetch_page`, `fetch_image`, `reverse_image`, the FCC and UPC lookups), images it fetched included: the SHA-256 of (tool name, canonical arguments);
     - any other image, such as a label photo the user sends: the SHA-256 of its bytes.

   It SHALL leave out timestamps, region, provider and auth. The fixture key is the SHA-256 of that JSON. So a changed guide text, search result or lookup answer does not change the key; a new guide revision does.
5. IN replay mode, THE module SHALL read `fixtures/<stage>/<key>.json` and return its stored output. A missing fixture SHALL raise an error that names the stage and key. A stage that loops over tool calls replays one fixture per model turn.
6. IN `bedrock` or `anthropic` mode with `LLM_RECORD=1`, THE module SHALL write the fixture after a successful call, storing the response, the provider's model id, token usage, and the prompt version, and SHALL write a tool record (requirement 12) for every tool call and lookup in that run.
7. THE module SHALL log `usage` (input, output, cache read and write tokens) for every real call to a table the team can sum per job.
8. THE stored content of a fixture or tool record (the response and its metadata) SHALL be our own wording only: no iFixit text and no full-resolution user frames. The live request may carry guide text to the model; the recorder SHALL refuse to write a fixture or record whose stored content contains text from an iFixit response that the request carried.
9. THE Bedrock client SHALL send images as base64 (at most 5 MB each, 20 blocks per request) and SHALL set the data-retention mode to none where the API allows it.
10. HTTP-level tests of the provider adapters SHALL use vcrpy with pytest-recording; stage-level tests use the fixture layer.
11. WHEN the job has its `replay` flag set (only `POST /api/jobs/demo` sets it, in the `orchestrator` spec input), THE module SHALL use replay mode for that job's model calls and for its tools and lookups (requirement 12), whatever `LLM_PROVIDER` says, and SHALL never record.
12. IN replay mode, every tool and lookup in `backend/agents/tools/` (`search`, `fetch_page`, `fetch_image`, `reverse_image`, the FCC and UPC lookups, the iFixit client) SHALL make no network call. It SHALL return the record in `fixtures/tools/<tool>/<key>.json`, keyed by the SHA-256 of (tool name, canonical arguments), and a missing record SHALL raise an error that names the tool and key. The iFixit record SHALL hold references only: guide id, revision id, authors, license, links, step and line ids, the `tools[]` names, and which lines carry `icon_caution`. It never holds step text. The Teardown's code checks run against those ids in replay.

**Properties for PBT.**

- The canonical request is identical across providers for the same inputs.
- Replaying a recorded fixture returns an object equal to the recorded output.
- Two requests that differ in any keyed field (an image's identity, the output schema, the effort, `max_tokens`) have different keys.
- Two requests that differ only in an unkeyed field (timestamp, region, provider) have the same key.
- A job with the `replay` flag never reaches a real provider, under any `LLM_PROVIDER`.
- Two requests that differ only in the content behind the same tool call, or in the text of the same `(guideid, revisionid)`, have the same key.
- In replay mode, no tool or lookup opens a network connection.
- No stored fixture or tool record contains a line of text from the iFixit responses its request carried.

**Demo fixtures.** Record the complete HDD run (every stage, two ideation rounds, every tool record) and the two backup devices, plus the demo job's recorded pause inputs in `fixtures/demo/inputs.json`. The video uses these fixtures, so it does not depend on Bedrock or the network. On the judges' VM, a judge's own device runs live, and the recorded demo-drive job replays these fixtures with no model or outside calls.
