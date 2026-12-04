# Design: Researcher

## Overview

The Researcher is a code-planned research run followed by one model call. Code decides what to search and which pages to read; the model reads the evidence and reports; code settles the numbers and checks every pointer. The model never picks a URL and never writes the confidence.

```
DetectionResult
   │
   ▼  plan.py        queries per candidate (≤6), best pages (≤4), images (≤5 tries, ≤3 kept)
   ▼  gather.py      tools in agents/tools/web.py ── ssrf.get (guarded) or fixtures/tools/<tool>/ in replay
   ▼  request.py     blocks: candidates, user frames, per-candidate searches/pages/images, lookups
   ▼  llm.run        Verification = generated VerifiedProduct + rules.problems (repair retry on failure)
   ▼  rules.settle   confidence_basis, confidence, source kind/url, s3_key of reference images
   ▼  jobs.validation.validate  (JSON Schema, with the if/then the generated model drops)
VerifiedProduct
```

## Why code plans the research

`agents/llm/` has no multi-turn tool loop, and the tools must run in our code (Bedrock has no server-side web tools). A model-driven loop needs the loop, the replay of every turn and a way to key each turn's fixture. Code planning gives the same evidence with one model call and one fixture, so replay stays a single hash. The cost is that the model cannot ask for a page the plan skipped. The plan is a pure module (`plan.py`) so that this limit is visible and testable. Upgrade path: a planner call that returns extra queries, keyed like any other stage.

## Components

| Module | Role | Requirements |
|---|---|---|
| `agents/tools/ssrf.py` | guarded GET: scheme and port allow-list, every resolved address public, connection to the checked address, redirects re-checked, size and time limits | 5.1, 5.2, 5.3, 5.4 |
| `agents/tools/htmltext.py` | HTML to title, text and image links | 1.1 |
| `agents/tools/web.py` | `search`, `fetch_page`, `fetch_image`, `fcc_lookup`, `upc_lookup`; replay and record; iFixit refusal; 7-day search cache; DuckDuckGo then Bing, or Brave | 5.5, 6.1, 6.2, 6.5, 9.1, 9.2, 10.1, 11.1, 11.2, 11.3 |
| `agents/researcher/plan.py` | queries, page ranking, image ranking, `Budget` | 1.1, 2.1, 2.2, 2.3, 2.4 |
| `agents/researcher/gather.py` | runs the plan, assigns source ids and image pointers, stores copies of images under `jobs/<id>/reference/` | 1.1, 2.4, 7.2, 9.3 |
| `agents/researcher/request.py` | the model request, outside content by identity | 1.2, 6.3, 7.4 |
| `agents/researcher/rules.py` | `problems`, `basis_of`, `confidence`, `settle`; pure | 1.3, 1.4, 1.5, 3.1, 3.2, 4.1 to 4.6, 7.1, 7.3, 8.1, 8.2 |
| `agents/researcher/run.py` | `run(job, inputs)`, `prompt_inputs`, `Verification`, `OUTPUT` | 6.4, 6.5, 10.2, 10.3 |

## Data flow details

- **Sources and pointers.** Each fetched page gets the next id `S<n>` in candidate order; a validated FCC lookup gets the next id after the pages. A reference image is `S<n>#photo<k>`. `Offered` (in `rules.py`) holds what the model was shown: candidates, identifiers, sources, image pointers, lookups, and how many user frames were sent. Every cross-check reads `Offered`.
- **Replay key.** Text blocks hold our own words, ids and the Detector's answer. A search or page is `ToolOutput(tool, arguments, content)`, keyed by `(tool, arguments)`; a reference image is keyed by the SHA-256 in its record. A page's text, a title or a snippet never reaches the key.
- **Validation context.** `rules.problems` runs inside `Verification` as a Pydantic validator, so a live answer that breaks a rule gets the repair retry. Rules that compare with `Offered` read it from a context variable that `run` sets around `llm.run`; `seed_fixture` validates without it, so only the rules that read the answer alone run there.
- **Demo job.** Its inputs are the example DetectionResult. `fixtures/tools/` holds the search, page and image records of one live run (2026-12-03). `fixtures/researcher/<key>.json` is seeded from `schemas/examples/hdd_demo/verified_product.json`, whose `product` stays the hand-written block that the Teardown's and the Modeler's demo fixtures are keyed by. The seeded fixture is hand-written and the status document counts it as seeded.
- **Failure.** A tool returns `{"error": ...}`; the model sees the error text; the stage continues. With no pages and no images, rule 1.4 forbids `match`.

## Correctness properties

These are the property-based tests (`agents/researcher/tests/`, `agents/tools/tests/`).

1. **Confidence range.** For every list of basis items, `confidence` lies in [0, 1], and repeating an item does not change it. _Validates: Requirements 4.6_
2. **Confidence is code's.** For every answer the model could write, `settle` ignores its confidence and basis except `conflicting_identifier`. _Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5_
3. **Budget.** For every set of search results, the plan spends at most 6 searches and 4 page fetches per candidate, and keeps at most 3 images. _Validates: Requirements 2.1, 2.2, 2.3, 2.4_
4. **SSRF.** Every address in 10/8, 172.16/12, 192.168/16, 127/8, 169.254/16, 100.64/10 and ::1, and every IPv4-mapped IPv6 form of them, is refused; a host with one bad address among several is refused. _Validates: Requirements 5.2_
5. **No instruction reaches a key.** The canonical request of a stage is the same for any page text. _Validates: Requirements 6.3, 7.4_
6. **Grounding.** For every answer that cites a source id, pointer or URL the tools did not produce, `problems` is non-empty. _Validates: Requirements 7.1, 7.2, 7.3_
7. **No frames, no match on features.** With no frame sent, any feature that is not `unclear` is a problem. _Validates: Requirements 8.1, 8.2_

Example-based tests cover Requirements 1.1 to 1.5, 3.1, 3.2, 5.1, 5.3 to 5.5, 6.1, 6.2, 6.4, 6.5, 9.1 to 9.3, 10.1 to 10.3 and 11.1 to 11.3.

## Decisions and limits

- **Search.** DuckDuckGo's lite page needs no key and answers 200 for the first search, then 202 (a challenge) after a few quick ones from one address on 2026-12-03. Bing's results page then answered 10 results for each of three quick searches. Both are scraped, so their markup can change. Brave Search needs a key the team does not have. Tavily is not built. `SEARCH_PROVIDER=brave` is the upgrade.
- **Claude on Bedrock.** The prompt names the logical model `sonnet-5.5`; a live run takes `BEDROCK_MODEL_IDS=sonnet-5.5=global.anthropic.claude-sonnet-4-6` and `BEDROCK_STANDIN_API_VERSION=bedrock-2023-05-31`. On 2026-12-03 the account's Bedrock refused every Claude model with "Model use case details have not been submitted for this account", so the one live check used Amazon Nova 2 Lite (`LLM_PROVIDER=nova`). `docs/research/researcher-live-2026-12-03/` has the raw output.
- **Dimensions.** The page gives them; the model copies them. No unit conversion happens in code. A wrong `w`, `h`, `d` order would reach the Modeler's envelope; the prompt says which side is which, and no code checks it.
- **Webp and other images.** JPEG, PNG and WebP are read; GIF, SVG and AVIF are skipped.
