# Researcher live check, 2026-12-03

One run of `scripts/gates/researcher_live_check.py` on the demo's DetectionResult (WD5000AAKX): live searches (DuckDuckGo lite, then Bing), four page fetches, three image fetches, one model call.

- Model: Amazon Nova 2 Lite (`LLM_PROVIDER=nova`). Claude Sonnet 4.6 was refused first: `aws bedrock-runtime converse --model-id global.anthropic.claude-sonnet-4-6` and the SDK's `AnthropicBedrock` both answered `ResourceNotFoundException: Model use case details have not been submitted for this account. Fill out the Anthropic use case details form before using the model.` The same refusal came from `global.anthropic.claude-haiku-4-5-20251001-v1:0`, `us.anthropic.claude-sonnet-4-6` and `global.anthropic.claude-sonnet-4-5-20250929-v1:0`. Only a person with console access can send that form.
- Cost of this run: see `usage.json` ($0.09). Two earlier runs the same day, while the prompt and rules were still changing (about $0.12 together), are not kept.
- Files: `evidence.json` (what the tools found), `model_answer.json` (the model's answer before code settled it), `verified_product.json` (after `rules.settle`), `usage.json`.
- The demo has no recorded frames, so the model had nothing to compare: all four features are `unclear` and the confidence is 0.5 (the OCR agreement alone). An earlier run of the same day, before the rule "no frame, no visual claim" existed, had the model describe frames 3, 4 and 6 that it was never shown, and score all four features `match`. The rule (`researcher` requirement 8.1) is what caught it.
- The page and search text the model read is not stored here. `fixtures/tools/` holds the tool records of this run.
