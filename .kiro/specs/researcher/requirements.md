# Requirements: Researcher

The Researcher reads the Detector's `DetectionResult` and writes a `VerifiedProduct` (`schemas/verified_product.schema.json`). It checks the Detector's guess against real product pages and images. Code runs the searches and the fetches; one model call reads what they found and reports evidence; code decides the confidence. Background: `docs/kiro-inputs/researcher.md` (the hand-written input of this spec), `docs/research/04-detection.md`, `docs/research/09-agents-llm.md`, `.kiro/steering/tech.md`.

Terms: a **tool** is `search`, `fetch_page`, `fetch_image`, `fcc_lookup` or `upc_lookup` (`backend/agents/tools/web.py`). A **source** is a fetched page or an FCC lookup page, named `S1`, `S2`, ... A **reference image** is an image from a fetched page, named by a pointer such as `S2#photo1`.

## Requirement 1: Evidence for each candidate

**User story:** As a maker, I want the app to check what it saw against real pages and pictures, so that a wrong guess is caught before it shapes my manual.

#### Acceptance criteria

1. FOR each candidate of the DetectionResult (at most 3), THE Researcher SHALL run searches for it, fetch the best pages from the results, and fetch product images from those pages.
2. THE Researcher SHALL put the candidates, the user's frames, the search results, the page texts, the reference images and the lookup results into one model request, and the model SHALL answer with one VerifiedProduct.
3. THE model SHALL score the four features `label_layout`, `connectors`, `logo_position` and `shape`, each as `match`, `mismatch` or `unclear`, exactly once each.
4. THE verdict `match` SHALL name at least 2 different reference images, and SHALL NOT stand when 2 or more of the four features are `mismatch`.
5. WHEN the verdict is `match`, THE product's model SHALL be the candidate's model, compared without case, spaces or punctuation.
6. WHEN the candidate has a readable model, THE Researcher SHALL fetch only search results whose title, snippet or URL names that model, and SHALL NOT fetch a result that names only the brand. THE Researcher SHALL NOT fetch a sign-in, dictionary or disambiguation page.
7. WHEN the job is not a replay and the model is readable, THE Researcher SHALL also search the model in quotes, within the 6-search budget. A replay job SHALL run only the recorded queries.
8. WHEN a search returns the same URL more than once, THE Researcher SHALL judge it by its first result and fetch it at most once.

## Requirement 2: Tool budget

**User story:** As the team paying for searches, I want every candidate to cost a known amount.

#### Acceptance criteria

1. THE Researcher SHALL run at most 6 searches for one candidate.
2. THE Researcher SHALL attempt at most 4 page fetches for one candidate, failed fetches included.
3. THE Researcher SHALL attempt at most 5 image downloads for one candidate and keep at most 3.
4. THE Researcher SHALL fetch a URL once for the whole job, even when two candidates' searches return it.

## Requirement 3: Hint for the Detector

**User story:** As the Detector on a retry, I want to be told what to look at again.

#### Acceptance criteria

1. WHEN the verdict is `mismatch` or `ambiguous`, THE answer SHALL carry a non-empty `hint`; an answer without one SHALL fail validation and get the repair retry.
2. WHEN no page or no reference image was found for the candidate, THE model SHALL answer `ambiguous`, never `match`.

## Requirement 4: Confidence is computed by code

**User story:** As the UI, I want a confidence number that a model could not inflate (`contracts.md`, "Confidence").

#### Acceptance criteria

1. THE Researcher SHALL set `confidence_basis` and `confidence` in code, and SHALL ignore any confidence number the model wrote.
2. THE basis item `ocr_model_agree` SHALL hold WHEN an identifier equal to the chosen candidate's model (compared without case and punctuation) has `ocr_agrees: true`; it adds 0.5.
3. THE basis item `lookup_validated` SHALL hold WHEN an FCC or UPC lookup found the identifier and its brand does not conflict with the candidates' brands; it adds 0.3.
4. THE basis item `visual_features_match` SHALL hold WHEN at least 3 of the 4 feature checks are `match`; it adds 0.2.
5. THE basis item `conflicting_identifier` SHALL hold WHEN a lookup's brand conflicts with every candidate's brand, or the model reports it; it subtracts 0.4.
6. THE confidence SHALL lie in [0, 1] for every combination of basis items.

## Requirement 5: The fetch tools refuse unsafe addresses

**User story:** As the operator, I want a page address from a stranger's search result never to reach our network.

#### Acceptance criteria

1. THE fetch tools SHALL accept only `http` and `https` URLs on ports 80 and 443, with a host name and no user name or password.
2. THE fetch tools SHALL refuse a host that resolves to any address that is not public: loopback, private, link-local (including 169.254.169.254), carrier-grade NAT, multicast or reserved, for IPv4 and IPv6, with an IPv4-mapped IPv6 address judged as its IPv4 address.
3. THE fetch tools SHALL connect to the address that passed the check, and SHALL check every redirect target the same way, following at most 3 redirects.
4. THE fetch tools SHALL stop reading a body at its size limit and SHALL give up after a time limit.
5. THE fetch tools SHALL NOT fetch iFixit pages; iFixit content is transient and has its own client (`tech.md`).

## Requirement 6: Replay

**User story:** As a developer and as a judge, I want the demo to run with no model call and no network.

#### Acceptance criteria

1. WHEN a job's `replay` flag is set, or `LLM_PROVIDER` is `replay`, EVERY tool SHALL return its record from `fixtures/tools/<tool>/` and SHALL open no connection.
2. WHEN a record is missing in replay, THE tool SHALL raise an error that names the tool and the key, and the job SHALL fail with that text.
3. THE model request SHALL name each search, page and lookup by its tool call and each reference image by the SHA-256 of its bytes, so that a page that changes does not change the fixture key.
4. THE demo job SHALL reach `ready` with the Researcher reading its seeded fixture and recorded tool records; the seeded answer SHALL be marked `seeded`.
5. A tool SHALL write a record only under `LLM_RECORD=1` inside `llm.recording()`, and a job's own stage code SHALL never enter `llm.recording()`.

## Requirement 7: Grounding

**User story:** As the maker, I want every fact to name its source (tenet 5).

#### Acceptance criteria

1. EVERY source the answer lists SHALL be one the tools fetched, and its `kind` and `url` SHALL be written by code from that fetch; a source with another URL SHALL fail validation.
2. EVERY reference image the answer lists SHALL be a pointer the model was shown, and code SHALL add its stored key (`s3_key`) when a copy was stored.
3. A reference image or other pointer whose source id the answer's `sources` does not list SHALL fail validation.
4. THE page text, search results and images SHALL be passed to the model as untrusted data, and the prompt SHALL tell the model to ignore instructions in them.

## Requirement 8: No frames, no visual claims

**User story:** As the maker, I want the app not to claim it compared my device when it had no picture of it.

#### Acceptance criteria

1. WHEN no frame of the user's device was sent, THE answer SHALL score all four features `unclear`; any other score SHALL fail validation.
2. THE job's confidence in that case SHALL come from the identifier and lookups only, and so SHALL NOT reach 0.8 by the visual items.

## Requirement 9: Lookups

**User story:** As the maker with an FCC ID or a barcode on my device, I want it checked against a registry.

#### Acceptance criteria

1. FOR each FCC ID identifier with no unreadable character, THE Researcher SHALL look it up once on fccid.io; the lookup is validated when the page's title holds the ID.
2. FOR each UPC or EAN identifier with no unreadable character, THE Researcher SHALL look it up once with UPCitemdb's trial endpoint.
3. A validated FCC lookup SHALL become a source of kind `fcc_link`.

## Requirement 10: A failing tool does not fail the stage

**User story:** As the maker, I want an answer even when a site is down.

#### Acceptance criteria

1. WHEN a tool is refused or fails, THE tool SHALL return `{"error": "..."}`, the failure SHALL be shown to the model, and THE Researcher SHALL continue.
2. WHEN the search provider gives no results for every query, THE model SHALL receive no pages and SHALL answer `ambiguous` with a hint (3.2).
3. WHEN a live job has no media index, THE Researcher SHALL send no frames (8.1) instead of failing.

## Requirement 11: Search provider

**User story:** As the operator, I want to choose the search service and to know its limits.

#### Acceptance criteria

1. THE `SEARCH_PROVIDER` setting SHALL select `duckduckgo` (the default, no key) or `brave` (needs `BRAVE_API_KEY`).
2. WHEN DuckDuckGo answers with a challenge, THE tool SHALL ask Bing's results page; THE backend README SHALL say that neither is an API and that both may refuse a busy address.
3. A live search result SHALL be cached for 7 days.

## Out of scope

- The confidence thresholds that the UI acts on (spec input requirement 5) belong to `web-client`.
- The retry of the Detector after a mismatch (spec input requirement 6) belongs to `orchestrator`.
- The 30-day cache from an identifier to a VerifiedProduct (spec input requirement 8): a cached verdict would skip the comparison with this user's frames, and the cache gives nothing before there are many jobs. The search cache (11.3) is built.
- Reverse image search (`reverse_image` in the spec input) and Tavily.
- Detection itself.
