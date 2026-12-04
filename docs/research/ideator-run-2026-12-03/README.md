# Ideator live run, 2026-12-03

One live call of the Ideator's demo request (the demo's PartsList, SafetyReport and UserInventory, round 1),
through `agents/llm/providers.call_model` with `LLM_PROVIDER=nova`. Nothing was recorded under `fixtures/`:
the committed demo fixture stays the seeded one, because the Manual's fixture is keyed on the demo's `idea_2`.

- `nova_demo_request.json`: the model id, the token usage, the raw proposals (`answer`) and what the validator
  made of them (`validated`).
- Model: `global.amazon.nova-2-lite-v1:0`. Usage: 5,173 input and 6,946 output tokens, about $0.02.
- Result: 5 proposals in tiers 0, 0, 0, 1 and 2, all accepted, no rejection, every `hazard_flags` empty. The
  answer passed the output model, so no repair retry was needed.
- Claude Sonnet 4.6 (`global.anthropic.claude-sonnet-4-6`) could not be called: both it and Haiku 4.5 answered
  `ResourceNotFoundException: Model use case details have not been submitted for this account` from
  us-west-2 (Converse API, account 009160029345). Someone with console access must submit the Anthropic use
  case form; then rerun with `LLM_PROVIDER=bedrock`, `BEDROCK_MODEL_IDS=sonnet-5.5=global.anthropic.claude-sonnet-4-6`
  and `BEDROCK_STANDIN_API_VERSION=bedrock-2023-05-31`.
