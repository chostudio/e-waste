# Agents and models: provider, cost and orchestration

Lane 09. Researched 2026-11-08. Prices are USD per million tokens (MTok).

## TL;DR

- Claude Opus 5.5, Sonnet 5.5 and Haiku 5.5 are on Bedrock as `anthropic.claude-*-5-5`. Bedrock's global endpoint costs the same as Anthropic's own API. Regional endpoints cost 10% more.
- Credits are the main risk. Claude on Bedrock is billed as an AWS Marketplace purchase, and AWS's credit terms leave Marketplace out unless AWS allows it. Activate credits do cover third-party Bedrock models. Test with one cheap call.
- Bedrock has no server-side web search or fetch, no Files API, no batch API and no image URLs.
- One full job costs about $0.45 (cached) to $0.76 (uncached) on the docs' model mix. 100 development runs without replay cost $45 to $76, or $140 if everything ran on Opus.
- Use `client.messages.parse()` with a Pydantic model for each stage, plus one repair retry. Opus 5.5 rejects forced `tool_choice`.
- Keep Celery: one chain per automatic segment, stopping at each human pause, with progress sent through Django Channels.
- Record and replay at the stage level, keyed by a SHA-256 of the canonical request. Use VCR.py only for tests of the provider adapter.

## Findings

### 1. Claude on Bedrock

**IDs and access.** Bedrock serves Claude through a Messages API endpoint called Mantle (`https://bedrock-mantle.{region}.api.aws/anthropic/v1/messages`). Model IDs there start with `anthropic.` [1], and requests use the Claude API's body shape [2]. On the older `bedrock-runtime` endpoint, Opus 5.5 needs a `us.` or `global.` inference profile outside London [3]. The 5.5 models are not on Anthropic's list of models open to every Bedrock customer [4], so check access on day one.

**US regions.** The global endpoint serves all three 5.5 models [5]. Anthropic's table lists global routing in us-east-1, us-east-2, us-west-1 and us-west-2, and in-region routing in us-west-2 (Oregon) as well [6]. Regional endpoints cost 10% more [7]. The two vendors disagree on the endpoint. Anthropic recommends Mantle for new projects [8], and AWS recommends `bedrock-runtime` [9]. AWS's Opus 5.5 card also lists Mantle for that model as in-region only, and in the US only in us-east-1 (unverified: a table I couldn't quote). If so, Mantle would bill at the regional price.

**Prices (global endpoint):**

| Model | Input | Output | 5-min cache write | Cache read |
|---|---|---|---|---|
| Opus 5.5 | $4 | $20 | $5 | $0.20 |
| Sonnet 5.5 | $2 | $10 | $2.50 | $0.10 |
| Haiku 5.5 (prompt up to 100k) | $0.10 | $0.50 | $0.125 | $0.01 |

These are Anthropic's own list prices [10]. Cache reads cost 5% of input on Opus and Sonnet 5.5 [11], and a 5-minute cache write costs 1.25x input [12]. Haiku 5.5 costs more for prompts over 100,000 tokens [13]. A third-party aggregator gives the same global Bedrock price for Opus 5.5 [14]. I checked the rest against AWS's Price List API (us-east-1, published 2026-10-12): the "Standard, Global" rows match the table and the regional rows are 10% higher (my own parse). AWS labels these rows as Marketplace software usage [15]. **This contradicts `docs/deployment.md` ("How much a job costs"), which says Bedrock prices differ from Anthropic's. On the global endpoint they don't.**

**Caching, images, quotas.** Prompt caching works on Bedrock [16]. Bedrock takes only base64 images, up to 5 MB each [17]. A 1920x1080 frame costs 2,691 visual tokens, or 1,560 if you shrink it to 1456x819 first [18]. The default quota is 2M input tokens per minute, and you can ask for up to 5M input and 500k output without Anthropic's approval [19]. A new account may start lower (inference).

**Billing and credits.** AWS bills Opus 5.5 on Bedrock through AWS Marketplace and lists it under Anthropic, not Bedrock [20]. AWS's promotional credit terms list AWS Marketplace among the charges they don't cover [21]. Activate credits, though, can be spent on third-party Bedrock models [22]. Amazon's own models (Nova) are not sold through Marketplace [23], so ordinary credits more likely cover them (inference). `docs/deployment.md` says only "some" Claude models are billed through Marketplace. Every Claude row in the price list I parsed was Marketplace usage (inference).

**Checked 2026-11-22.** AWS's model cards settle the endpoint question against Mantle for this project. They list Mantle for Haiku 5.5 and Sonnet 5.5 only in us-gov-west-1, and for Opus 5.5 in us-east-1, ap-southeast-4 and us-gov-west-1 (https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html, and the cards for Sonnet 5.5 and Opus 5.5 beside it; the tables were read from the pages, not quoted into the evidence file). On `bedrock-runtime`, us-west-2 has no in-Region id for any of the three: only geographic (`us.anthropic.claude-*-5-5`) and global (`global.anthropic.claude-*-5-5`) inference profiles. The backend now uses `AnthropicBedrock` with the global profile, so the advice in section 2 to use `AnthropicBedrockMantle`, and the Mantle permission named there, no longer apply to these models. No call has been made on either endpoint.

### 2. SDK clients and feature parity

The current SDK exports both `AnthropicBedrock` and `AnthropicBedrockMantle` [24]. Use `AnthropicBedrockMantle` for new projects. `AnthropicBedrock` is for Bedrock's `InvokeModel` API [8]. So `docs/deployment.md` names the right class. The client looks for credentials in this order: what you pass in, then `AWS_BEARER_TOKEN_BEDROCK`, then the standard AWS credential chain [25]. ROSA's STS pod identity reaches it through that chain (inference). The IAM permission for Mantle is `bedrock-mantle:CreateInference` [26]. Only the first call to a model needs AWS Marketplace subscribe permissions [27].

| Feature | Claude API | Bedrock |
|---|---|---|
| Structured outputs, strict tools | yes | yes [28] |
| Prompt caching | yes | yes [16] |
| Web search, web fetch (server-side) | yes | no [29] |
| Files API, image URLs | yes | no [30] |
| Message Batches | yes | no [31] |

Claude Platform on AWS is a separate service that Anthropic runs and AWS bills. It has the full Claude API feature set [32]. It is also billed through Marketplace, so it has the same credit question.

### 3. Valid JSON from every stage

Opus 5.5 rejects forced `tool_choice`. Use `auto` with strict tools, or structured outputs [33].

1. Define each contract as a Pydantic model and call `client.messages.parse(output_format=Model)`. The SDK checks the response and returns `parsed_output` [34].
2. Unsupported schema features return a 400 [35]. Put range checks (for example, `confidence` between 0 and 1) in Pydantic validators instead.
3. Check `stop_reason` first. Output cut off at `max_tokens` [36], or a refusal [37], may not match the schema. If validation fails, add the error as a new user turn and retry once with a larger `max_tokens`. If it fails again, mark the stage failed.
4. For the Ideator, build each job's schema with an enum of `PartsList` IDs (inference), and keep the validator.

### 4. Orchestration

| Option | Human pause | Fit for 2 people in 2 to 4 weeks |
|---|---|---|
| Celery chains | Chain ends at `awaiting_*`; the API starts the next chain | Already planned |
| Temporal | Signals [38] | One more cluster to run (inference) |
| LangGraph | `interrupt()` re-runs earlier node code on resume [39] | A second state machine |
| Claude Agent SDK | Embeds Claude Code's agent [40] | Built for file and command agents |

**Pick: Celery.** A chain passes each task's result to the next [41]. Chain 1 runs detect and research and stops at `awaiting_product_confirm`. Chain 2 runs teardown, safety and ideation and stops at `awaiting_build_choice`. Chain 3 runs the manual and the model. The confirm endpoint saves the decision and starts the next chain, so no worker waits on the user. With `acks_late`, a task can run twice after a crash [42]. So each stage skips the model call if an artifact for (job, stage, input hash) already exists. For progress, tasks send events to a `job_<id>` group. Channel layers only have async methods [43], so wrap the call in `async_to_sync(group_send)`. Store events in Postgres too, so a phone that reconnects can catch up.

### 5. What a job costs

Assumptions (mine): 90% input, 10% output. With caching, 70% of input is a cache read, 10% a cache write and 20% uncached.

- Uncached blended rate: Haiku 0.9×0.10 + 0.1×0.50 = **$0.14**. Sonnet 0.9×2 + 0.1×10 = **$2.80**. Opus 0.9×4 + 0.1×20 = **$5.60**.
- Cached input rate = 0.7×read + 0.1×write + 0.2×input: Haiku 0.0395, Sonnet 0.72, Opus 1.44. Blended: **$0.0856**, **$1.648**, **$3.296**.

| Plan | 150k | 150k cached | 250k | 250k cached |
|---|---|---|---|---|
| All Haiku | $0.021 | $0.013 | $0.035 | $0.021 |
| All Sonnet | $0.42 | $0.25 | $0.70 | $0.41 |
| All Opus | $0.84 | $0.49 | $1.40 | $0.82 |
| Docs' mix (6% H, 80% S, 14% O) | $0.45 | $0.27 | $0.76 | $0.45 |

How the 250k mix is worked out: 15k×0.14 + 200k×2.80 + 35k×5.60 = $0.002 + $0.560 + $0.196 = **$0.758**. Cached: $0.001 + $0.330 + $0.115 = **$0.446**. **100 dev runs** at 250k: $76 uncached, $45 cached, ×1.1 on a regional endpoint, $140 all-Opus.

What can raise it: thinking tokens bill as output [44]. At 25% output, the mix is 0.06×0.20 + 0.8×4 + 0.14×8 = $4.33/MTok, or $1.08 per job. Changing `effort` mid-conversation clears the cache [45]. Twelve 1920x1080 frames add 12 × 2,691 = 32,292 tokens every time they're sent [18]. Anthropic's web search costs $10 per 1,000 searches [46], so 10 per job adds $0.10.

### 6. Record and replay

- **Stage fixtures** (the `docs/deployment.md` plan). Key them on a SHA-256 of canonical JSON built from: the logical model name, effort and thinking settings, `max_tokens`, the system prompt and its version, the tools, the output schema, and the messages, with each image replaced by its SHA-256. Leave out timestamps, region, provider and auth. Hash frames as (video hash, ffmpeg settings, index), because JPEG bytes vary between ffmpeg versions (inference).
- **Adapter tests: VCR.py with pytest-recording.** VCR's default matching ignores the request body [47], so add body matching. Use `filter_headers` [48] to drop `authorization`, `x-amz-date` and `x-amz-security-token`. pytest-recording defaults to record mode `none` [49].
- **Problems to expect.** The SDK sends requests through `httpx2`, so `respx` and `pytest-httpx` miss them by default [50]. Model output differs on every run, so record once and freeze the fixture. Tool loops need one fixture per turn. A replayed stream arrives all at once, so add fake delays for the demo.

### 7. Fallbacks

- **Anthropic's own API**: the same prices, and no training on API data by default [51]. Anthropic's startup program is closed to new applications [52]. I couldn't verify any student credit program.
- **Amazon Nova 2 Lite**: $0.30 input [53] and $2.50 output [54] on the global endpoint. Nova isn't billed through Marketplace.
- **Gemini free tier**: human reviewers may read your inputs and outputs [55]. Groq, GitHub Models and OpenRouter were not researched.

## Implications for e-waste

- **Keep** Claude on Bedrock first (`docs/deployment.md` "Options, best first"). Keep the Celery task per stage (`docs/architecture.md` "Components") and `llm.run` replay (`docs/deployment.md` "Record and replay").
- **Change** `docs/deployment.md` "How much a job costs": Bedrock global equals Anthropic's pricing, plus 10% for regional. Add the cost table. Haiku costs "cents per million tokens" only for prompts up to 100k.
- **Change** the Bedrock row in `docs/deployment.md` "Options": Claude 5.x is billed through Marketplace. Add a row for Claude Platform on AWS.
- **Change** the least-privilege list in `docs/deployment.md` "AWS account conventions": add `bedrock-mantle:CreateInference`, and have an admin make the first call to each model with `aws-marketplace:Subscribe`.
- **Change** `docs/architecture.md` "2 · Researcher": build search and fetch as client tools. Bedrock has no server-side versions.
- **Change** `docs/architecture.md` "1 · Detector": send base64 frames no larger than 1456 px and 5 MB each, not presigned URLs.
- **Change** `docs/architecture.md` "Design principles": use `messages.parse` with the repair loop, and never force `tool_choice`.
- **Answer** `docs/architecture.md` "Open questions → Cost of the ideation loop": three Opus turns cost about $0.11. Keep one model and one effort level per conversation so the cache survives.
- **Drop** free tiers for judging day, and vLLM for the agents (`docs/deployment.md` "Options"). At $0.45 to $0.76 a job, self-hosting saves nothing.

## Risks and open questions

- **Credit eligibility.** Make one Haiku call, then check Billing → Credits for the Marketplace line within 48 hours.
- **Mantle vs `bedrock-runtime` pricing.** Check whether a test call bills at the global or the regional rate.
- **Access gating** for the 5.5 models [4].
- **The token estimate isn't measured yet.** Log `usage`, including thinking tokens, for every stage.
- **Haiku prompts over 100k tokens** cost five times as much [13]. Keep triage requests small.

## Sources

n.d. = no date shown on the page. All pages were accessed 2026-11-08.

1. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
2. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
3. Opus 5.5 model card, Bedrock docs. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5-5.html (2026-09-22)
4. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
5. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
6. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
7. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
8. Python SDK, Anthropic docs. https://platform.claude.com/docs/en/api/sdks/python.md (n.d.)
9. Opus 5.5 model card, Bedrock docs. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5-5.html (2026-09-22)
10. Models overview, Anthropic docs. https://platform.claude.com/docs/en/about-claude/models/overview.md (n.d.)
11. Pricing, Anthropic docs. https://platform.claude.com/docs/en/about-claude/pricing.md (n.d.)
12. Pricing, Anthropic docs. https://platform.claude.com/docs/en/about-claude/pricing.md (n.d.)
13. Pricing, Anthropic docs. https://platform.claude.com/docs/en/about-claude/pricing.md (n.d.)
14. TypingMind cost estimator: Claude Opus 5.5 (Global) on Amazon Bedrock (aggregator). https://custom.typingmind.com/tools/estimate-llm-usage-costs/amazon-bedrock/global-anthropic-claude-opus-5-5 (2026-09-22)
15. AWS Price List JSON (foundation models), us-east-1. https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrockFoundationModels/current/us-east-1/index.json (2026-10-12)
16. Prompt caching, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/prompt-caching.md (n.d.)
17. Vision, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/vision.md (n.d.)
18. Vision, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/vision.md (n.d.)
19. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
20. Opus 5.5 model card, Bedrock docs. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5-5.html (2026-09-22)
21. AWS Promotional Credit Terms and Conditions. https://aws.amazon.com/awscredits/ (last updated 2026-09-24)
22. Everything you need to know about AWS Activate credits, AWS Startups. https://aws.amazon.com/aws-startups/learn/everything-you-need-to-know-about-aws-activate-credits/ (2026-06-03)
23. Model access, Bedrock docs. https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html (n.d.)
24. anthropic-sdk-python, src/anthropic/lib/bedrock/__init__.py (main branch). https://raw.githubusercontent.com/anthropics/anthropic-sdk-python/main/src/anthropic/lib/bedrock/__init__.py (n.d.)
25. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
26. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
27. Model access, Bedrock docs. https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html (n.d.)
28. Structured outputs, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/structured-outputs.md (n.d.)
29. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
30. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
31. Claude in Amazon Bedrock, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock.md (n.d.)
32. Claude Platform on AWS, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/claude-platform-on-aws.md (n.d.)
33. Claude Opus 5.5 migration guide, Anthropic docs. https://platform.claude.com/docs/en/models/opus-5-5/migration-guide.md (n.d.)
34. Structured outputs, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/structured-outputs.md (n.d.)
35. Structured outputs, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/structured-outputs.md (n.d.)
36. Structured outputs, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/structured-outputs.md (n.d.)
37. Structured outputs, Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/structured-outputs.md (n.d.)
38. Workflow message passing, Temporal Python SDK docs. https://docs.temporal.io/develop/python/message-passing (n.d.)
39. Interrupts, LangGraph docs. https://docs.langchain.com/oss/python/langgraph/interrupts (n.d.)
40. Agent SDK overview, Claude Code Docs. https://code.claude.com/docs/en/agent-sdk/overview (n.d.)
41. Canvas: Designing Work-flows, Celery stable docs. https://docs.celeryq.dev/en/stable/userguide/canvas.html (n.d.)
42. Tasks, Celery stable docs. https://docs.celeryq.dev/en/stable/userguide/tasks.html (n.d.)
43. Channel Layers, Django Channels docs (latest). https://channels.readthedocs.io/en/latest/topics/channel_layers.html (n.d.)
44. Steering thinking (adaptive thinking), Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/adaptive-thinking.md (n.d.)
45. Steering thinking (adaptive thinking), Anthropic docs. https://platform.claude.com/docs/en/build-with-claude/adaptive-thinking.md (n.d.)
46. Pricing, Anthropic docs. https://platform.claude.com/docs/en/about-claude/pricing.md (n.d.)
47. Configuration, VCR.py docs. https://vcrpy.readthedocs.io/en/latest/configuration.html (n.d.)
48. Advanced Features, VCR.py docs. https://vcrpy.readthedocs.io/en/latest/advanced.html (n.d.)
49. kiwicom/pytest-recording README, GitHub. https://github.com/kiwicom/pytest-recording (n.d.)
50. Python SDK, Anthropic docs. https://platform.claude.com/docs/en/api/sdks/python.md (n.d.)
51. Is my data used for model training?, Anthropic Privacy Center. https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training (n.d.)
52. Claude Startups program page, Anthropic. https://claude.com/programs/startups (n.d.)
53. AWS Price List JSON (Bedrock), us-east-1. https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-east-1/index.json (2026-11-06)
54. AWS Price List JSON (Bedrock), us-east-1. https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-east-1/index.json (2026-11-06)
55. Gemini API Additional Terms of Service, Google AI Studio. https://aistudio.google.com/docs/terms (effective 2026-03-23)
