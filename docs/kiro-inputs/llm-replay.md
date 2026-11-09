# Spec input: llm-replay

Paste the section below into a new Kiro spec (requirements-first) named `llm-replay`. Background: `docs/research/09-agents-llm.md` §6 and `13-reuse-pipeline.md` §6.

---

Build `backend/agents/llm/`: the one function every stage calls, `llm.run(stage, inputs, output_model)`, with three providers and a record/replay layer. Development, tests and CI run in replay mode and spend nothing.

**Requirements (EARS).**

1. THE module SHALL select the provider from `LLM_PROVIDER`: `bedrock` (Anthropic SDK Bedrock client, AWS credential chain), `anthropic` (first-party API), or `replay`.
2. THE module SHALL call `client.messages.parse()` with the stage's Pydantic model and `max_tokens`, and on a validation error SHALL retry once with the error text appended. It SHALL leave `tool_choice` on auto.
3. THE module SHALL mark the system prompt and tool definitions for prompt caching, and keep one model and effort level per conversation.
4. THE module SHALL compute a canonical request: provider-independent JSON of stage, prompt version, model id, system prompt, messages with image blocks replaced by the SHA-256 of their bytes, and tool definitions, with keys sorted. The fixture key is the SHA-256 of that JSON.
5. IN `replay` mode, THE module SHALL read `fixtures/<stage>/<key>.json` and return its stored output. A missing fixture SHALL raise an error that names the stage and key.
6. IN `bedrock` or `anthropic` mode with `LLM_RECORD=1`, THE module SHALL write the fixture after a successful call, storing the response, the model id, token usage, and the prompt version.
7. THE module SHALL log `usage` (input, output, cache read and write tokens) for every real call to a table the team can sum per job.
8. FIXTURES SHALL contain our own wording only: no iFixit text and no full-resolution user frames. The recorder SHALL refuse to write a fixture whose request contains a raw iFixit response.
9. THE Bedrock client SHALL send images as base64 (at most 5 MB each, 20 blocks per request) and SHALL set the data-retention mode to none where the API allows it.
10. HTTP-level tests of the provider adapters SHALL use vcrpy with pytest-recording; stage-level tests use the fixture layer.

**Properties for PBT.**

- The canonical request is identical across providers for the same inputs.
- Replaying a recorded fixture returns an object equal to the recorded output.
- Two requests that differ only in image bytes have different keys.

**Demo fixtures.** Record the complete HDD run (every stage, three ideation rounds) and the two backup devices. The video and the judges' app run from these fixtures.
