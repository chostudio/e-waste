# Backend

Django API and Celery pipeline. As of 2026-11-20 it holds the job state machine, the HTTP API, the stage runner, the model-call layer with record and replay, uploads through presigned S3 URLs with housekeeping, and the real stages; since 2026-11-22 the bpy worker stage is one of them, and since 2026-12-01 the safety stage, which runs its rule table and no model pass. The recorded demo-drive job runs from `POST /api/jobs/demo` to `ready`; since 2026-12-03 the Researcher is one of them. The one stage that is still a stand-in, `ideator`, is listed under "Not built yet". No job has called a model: every model stage of the demo replays a seeded fixture, which is a hand-written answer. The live runs so far, on Amazon Nova, went through `llm.run` outside a job (`docs/research/nova-run-2026-11-28/`, and the Researcher's on 2026-12-03, `docs/research/researcher-live-2026-12-03/`).

Built with Claude Code, not in Kiro (`docs/submission/README.md`, "Who builds with what").

## Run it

```bash
cd backend
uv sync
uv run pytest -q                  # no services needed: S3 is mocked (moto), ffmpeg comes from imageio-ffmpeg
uv run ruff check . && uv run ruff format --check . && uv run pyright
```

Two of the tests run the real Blender worker (`agents/bpy_worker/tests/test_real_worker.py`). They are skipped unless uv can start a Python 3.13 with the `bpy` wheel without the network, which it can once the wheel is in its cache. This fills it (245 to 403 MB of download, about 0.8 GB on disk):

```bash
uv run --no-project --python 3.13 --with bpy==5.2.3 python -c "import bpy"
```

A local API with no Postgres, Redis or worker: every chain runs inside the request.

```bash
cd backend
CELERY_TASK_ALWAYS_EAGER=1 uv run python manage.py migrate
CELERY_TASK_ALWAYS_EAGER=1 uv run python manage.py runserver 127.0.0.1:8080
```

With no `DATABASE_URL` the database is `backend/dev.sqlite3`. `compose.yaml` runs the same code on Postgres and Redis with three workers.

Uploads, `DELETE`, the media stage and the bpy worker stage of a job that is not the demo need an S3 endpoint with the bucket in `S3_BUCKET` already created: `podman compose up s3` gives SeaweedFS on `127.0.0.1:8333`. The media stage needs `ffmpeg` on `PATH`, or its path in `FFMPEG_BIN`. Without S3 and without Blender, the demo job still runs to `ready` (it stores nothing, and its model is the baked one), but deleting it answers 503.

The housekeeping tasks run on their own queue, `housekeeping`, under Celery beat: one process for the whole deployment, which is the `worker-housekeeping` service (compose, the Quadlet unit, the OpenShift Deployment). Beat is not on the default worker.

```bash
uv run celery -A config worker -Q housekeeping -c 1 -B --schedule /tmp/celerybeat-schedule
```

`ensure_bucket` makes the bucket if it is missing and sets its CORS rule, so that from the site's origin the browser may `PUT` the video with a `Content-Type` header and the 3D viewer may `GET` a stored model: `podman compose run --rm api python manage.py ensure_bucket`. See `UPLOAD_CORS_ORIGINS` below. A bucket whose rule was set before 2026-11-22 allows only the `PUT`: run the command again.

## Layout

| Path | Holds |
|---|---|
| `config/` | settings (all from the environment), URL root, Celery app, WSGI |
| `jobs/models.py` | `Job`, `Artifact`, the states and the django-fsm transitions |
| `jobs/pipeline.py` | the stage table (what each stage reads and writes), `run_stage`, the segments |
| `jobs/demo.py` | what the demo job replays: recorded outputs, recorded pause inputs, the baked model |
| `jobs/views.py`, `jobs/urls.py` | the API below |
| `jobs/validation.py` | checks a payload against its JSON Schema in `schemas/` |
| `jobs/management/commands/seed_fixture.py` | `manage.py seed_fixture <stage>`: stores the demo's example answer as a seeded fixture |
| `agents/llm/` | `llm.run`: providers `bedrock`, `anthropic`, `replay`; the canonical request and its key (`blocks.py`, `canonical.py`); fixture files (`store.py`); the iFixit-text guard (`guard.py`); the SDK calls (`providers.py`) |
| `agents/detector/` | the Detector: `prompt.md` (settings and system prompt), `request.py` (what it sends), `rules.py` (its checks), `run.py` |
| `agents/teardown/` | the Teardown, in the same four files |
| `agents/manual/`, `agents/modeler/` | the Manual and the Modeler, laid out like the Detector |
| `agents/safety/` | the safety gate, with no model call: `rules.py` (the rule table), `handoff.py` (the disposal card), `run.py` |
| `agents/tools/records.py`, `agents/tools/ifixit.py` | tool records for replay, and the iFixit client's replay side |
| `jobs/storage.py` | S3 over boto3: the job prefix `jobs/<id>/`, the presigned upload URL, the presigned download URL of a model file, prefix deletion |
| `jobs/housekeeping.py` | deleting a job with its objects, the expiry sweep, the stuck-job watchdog |
| `jobs/throttles.py` | the per-IP rate limits on job creation |
| `agents/media/` | the media stage: `run.py`, the pure rules (`selection.py`, `geometry.py`, `index.py`), ffmpeg and OpenCV (`video.py`), RapidOCR (`ocr.py`) |
| `agents/tools/template_match.py` | the category-template matcher (longest alias wins) |
| `agents/bpy_worker/` | the bpy worker stage: `run.py` (the demo's baked model, the worker's input folder, storing its files), `runners.py` (the `local` and `podman` runners behind `BLENDER_RUNNER`), `podman.py` (the four Podman REST calls), `errors.py` |
| `agents/tools/model_files.py` | where a job's model files are stored (`jobs/<id>/model/`) and their content types, for the stage and the API |

## Adding a real stage

1. Write `agents/<stage>/run.py` with `run(job, inputs) -> dict`. `inputs` maps each artifact kind the stage reads to its latest payload; the result maps each kind it writes to a payload. The stage names and their kinds are the `STAGES` table in `jobs/pipeline.py`. Files a stage stores go under the job's prefix (`jobs/storage.py`), so deleting the job removes them.
2. Delete the stage's name from `DEFAULT_STANDINS` in `config/settings.py`. The `STAGE_STANDINS` environment variable overrides that list for one environment.

The orchestrator validates every output against its schema and ends the job as `failed`, with the error stored, when a stage raises or returns something else.

A stage that calls a model also has:

- `agents/<stage>/prompt.md`: the settings between two `---` lines (`version`, `model` as a logical name such as `sonnet-5.5`, `effort`, `thinking: adaptive`, `max_tokens`), then the system prompt. Raise `version` on a deliberate change of meaning.
- in `run.py`, `OUTPUT` (the output model: the generated contract, optionally with validators for the stage's rules) and `prompt_inputs(job, inputs)` (the user turn as blocks). `run` calls `llm.run(stage, blocks, OUTPUT, replay=job.replay)`, then validates the result against the JSON Schema with `jobs/validation.py`.
- for the demo job, a fixture: `uv run python manage.py seed_fixture <stage>`, committed under `fixtures/<stage>/`. Rerun it after any change to the prompt, the output model or the demo's inputs; a test fails until the committed file matches.

## Model calls and replay

`llm.run(stage, inputs, output_model, *, replay=False)` is the one way a stage calls a model (`docs/kiro-inputs/llm-replay.md`).

| Variable | Meaning |
|---|---|
| `LLM_PROVIDER` | `replay` (the default), `nova` (Amazon Nova 2 Lite through Bedrock's Converse API, `agents/llm/nova.py`; whatever Claude model a prompt names, the call goes to `global.amazon.nova-2-lite-v1:0`), `bedrock` (Claude: `AnthropicBedrock` on the `bedrock-runtime` endpoint with `global.` model ids) or `anthropic` (Claude, first-party API key). `nova` and `bedrock` take the AWS credential chain or a Bedrock API key in `AWS_BEARER_TOKEN_BEDROCK`. `nova` answered the demo requests of `teardown`, `manual` and `modeler` on 2026-11-28 (`scripts/gates/nova_stage_call.py`); `bedrock` and `anthropic` have not been called |
| `BEDROCK_MODEL_IDS` | Stand-in models on Bedrock, for an account without quota for the 5.5 models: `name=id` pairs with commas between them, for example `sonnet-5.5=global.anthropic.claude-sonnet-4-6,opus-5.5=global.anthropic.claude-opus-4-6-v1`. Empty (the default): no stand-in. The fixture key does not change; a fixture recorded through a stand-in names the model that answered in `model_id`. No stand-in has been called yet |
| `BEDROCK_STANDIN_API_VERSION` | The `anthropic_version` a stand-in call carries. Bedrock takes the SDK's default (`2026-10-21`) only for Claude 4.7 and later, so the two stand-ins above need `bedrock-2023-05-31` |
| `LLM_RECORD` | `1`: let `manage.py record_stage` write a fixture after a successful live call. Recording is a deliberate human step; a job never records |
| `AWS_REGION` | the Bedrock client's region |

- **Replay.** With `LLM_PROVIDER=replay`, or for a job whose `replay` flag is set (the demo job, whatever `LLM_PROVIDER` says), `llm.run` returns the answer in `fixtures/<stage>/<key>.json` and calls nothing. A missing fixture raises `MissingFixture`, which names the stage and the key; the job fails with that text. A replay job never records.
- **The key** is the SHA-256 of the canonical request: provider-independent JSON with sorted keys holding the stage, the prompt version, the logical model, effort, thinking, `max_tokens`, the system prompt, the tools, the output schema and the messages. A frame or crop appears as the hash of (video hash, ffmpeg filter, frame index, crop box), an iFixit guide as `(guideid, revisionid)`, a tool result as the hash of (tool, arguments). Provider, region and time are left out.
- **A live call** uses `client.messages.parse()` with the output model, `tool_choice` left on auto, and one repair retry with the validation error appended. Images go as base64, at most 5 MB each and 20 a request. The SDK is imported only on a live call. Neither Claude provider has been called over the network yet, and Bedrock's data retention is not set: the SDK's Messages API has no field for it.
- **A live call on Nova** (`agents/llm/nova.py`) uses Bedrock's Converse API. The output schema, with its references written out, is the input schema of one tool, and the tool choice is forced to that tool. Reasoning is on, at "medium" at most, and there is one repair retry. An object or a list that arrives as a string is read back into what the schema asks for (`nova.unwrapped`): Nova 2 Lite sent the ScenePlan's `export` object that way in every Modeler answer of the first run. In that run about nine tenths of the output tokens were reasoning, and two calls ended within 1,500 tokens of their `max_tokens`.
- **Recording** stores the answer, the provider's model id, the token usage, the prompt version, the canonical request and `recorded_at`. **The rule:** a live call is recorded only when `LLM_RECORD=1` and the call runs inside the `llm.recording()` context manager, and so are tool records (`write_record` writes nothing outside it, except a hand-written record marked `seeded`). Only a management command or a test enters it; no stage `run.py` does (a test checks this). To record a stage, set `LLM_RECORD=1` and a live `LLM_PROVIDER`, then run `python manage.py record_stage <job id> <stage>`: it runs that one stage of an existing job through `jobs.pipeline.run_stage` inside `llm.recording()`, and it refuses a job with `replay` set. A job on a user's video therefore never records, whatever the environment says, because its request holds everything OCR read from the user's frames (serials, IMEIs, MAC addresses). The recorder refuses a fixture whose response or metadata holds a run of 8 or more consecutive words of iFixit text the request carried (guide text, or the content of an iFixit tool result), or a whole carried line of 12 or more characters, compared without case and with whitespace squeezed. The stored request is not scanned: it holds our own wording. The error says how many runs and where they start (text and word index), never the text, because it becomes `Job.error` and a log line. `write_record` for an iFixit tool needs `ifixit_texts` (an empty list when the call received none) and checks the record as references only before it writes.
- **Stop reasons.** The provider sends the schema in `output_config.format` and validates the answer text itself, after it has read `stop_reason`: the SDK's `output_format` would validate inside `messages.parse` and raise on a refusal or a cut-off answer before the stop reason could be read. A refusal or `max_tokens` fails the call without a retry; a validation error on a normal answer gets one repair retry.
- **Seeded fixtures.** `seed_fixture <stage>` stores the demo's file from `schemas/examples/hdd_demo/` under the demo request's key, with `"seeded": true`. It is a hand-written answer, not a model's. A recorded fixture for the same key replaces it and drops the mark; a seeded one never replaces a recorded one.
- **Tools.** `agents/tools/records.py` keeps tool records in `fixtures/tools/<tool>/<key>.json`, keyed like a tool result. `agents/tools/ifixit.py` reads guide records in replay (references only: ids, URL, authors, license, tool names, step and line ids, caution flags); its live HTTP client is not built.

### The Detector

The Detector reads the media stage's index (`media_index.json`): up to 8 overview frames, the crops of up to 4 label regions with their 180-degree copies, and the OCR table. A replay job reads the index in `fixtures/demo/media/`. That folder does not exist until the demo video is filmed, and then the rule is: no index means no frames, no crops and no OCR rows, so the request is the system prompt plus a user turn that says nothing was extracted. That is the request the committed seeded fixture answers. Recording the demo media changes the request; seed or record its fixture again then.

Code checks each answer: a candidate's `model` must be the value of one of its identifiers, every category must be non-empty, and `label_found: false` needs a `refilm_hint`. A broken rule is a validation error, so a live answer gets the repair retry. Code then sets `ocr_agrees: true` for an identifier the OCR table holds as whole tokens, adds every identifier's frames to `frames_used`, and drops a null `identifiers` or `visible_condition`, which the schema does not allow.

### The Teardown

`agents/teardown/` (same layout as the Detector) reads the VerifiedProduct and the job's settled template, `templates/categories/<Job.template_category>.json`. `ifixit.find_guides` (tool `ifixit_find`) gives the level the guides were found at (`exact`, `family`, `category` or `none`) and their ids; `ifixit.guide` gives each one's references. Both are replay only. The request names each guide as S1, S2, ... with its step count, tools list and caution lines (hazard candidates), and the template as T1. A guide record with a revision id also adds a `Guide` block keyed by `(guideid, revisionid)`; the demo's seeded records have none.

`rules.py` rejects an answer unless every source pointer resolves (invariant 3), every cited step or line exists in its guide, every part id it names is a part, `access_path` has no cycle, lists the full chain and agrees with the guide's step order, the settled template is the one template source, and exactly the parts that point at the template carry `basis: "template"`. The request reaches the validator through a context variable around `llm.run`, so a live answer gets the repair retry for all of these. With no guide in the request a `source_match` other than `template` is rejected when a template was settled; with neither a guide nor a template the answer is accepted and code writes `source_match: "none"`. Code then sets `source_match` from the search level (`none` when there was no guide and no template), copies each guide's URL, authors, license and revision id from its record (and removes the ones the record lacks),  adds the guide's tools to `tools_required`, takes `salvage_value` and `reusable_as` from the template (`low` and none after "none of these"), and marks a part with no citation `basis: "inference"`. `jobs/demo.py` computes the demo's request with an unsaved Job that has no template; for it `template_category()` matches the product's category instead.
### The Manual and the Modeler

Both send their input artifacts as JSON with sorted keys and whole floats written as integers, so a payload read back from the database gives the same request, and the same fixture key, as the example files. Each also sends a list that code worked out. The Manual's is the salvage plan of requirement 1: the parts the build uses, the other cited parts to take out, the parts that may come out only because they are in the way, and the parts that stay. The Modeler's is what the plan must hold: the PartsList parts the steps use, the inventory items they animate, the tools the tool table maps, and the envelope. The Modeler sends the steps without their instructions and warnings, so rewording the Manual keeps its key. Its dimension table is the file that the `dimensions_ref` of the PartsList's `kind: "template"` source names, read from `templates/` under `DATA_ROOT` and never guessed.

Code checks each answer inside the output model, as the Detector does, so a live answer that breaks a rule gets the repair retry. The rules that compare the answer with the stage's inputs read them from a context variable that `run` sets around `llm.run`; `seed_fixture` validates the example without it, so only the other rules run there.

- Manual (`agents/manual/rules.py`, requirements 1 to 6): teardown steps first, numbered in order; every listed id is a PartsList part or an inventory item; every part the build uses comes out (a teardown `translate` or `fade_out` on it) or a build step lists it, used in place; every other cited part comes out; a part only the template lists, or a forbidden one, comes out only when it is on the access path of a part that does; nothing behind a `block_part` target comes out and no step moves the target; build steps use no forbidden part; a device-wide `required_step` is on the first step; a metric thread size (`M8`) in a build step is in an inventory `spec`, or the step says to measure; a `translate` moves, a `rotate` has an axis and an angle, and the anim target and the camera focus are parts of the step. Requirement 7 and invariants 4 and 5 are `agents/manual/checks.py`'s (spec `.kiro/specs/manual-order-check/`): `depends_on` names only steps, has no cycle and points backwards; a part comes out after every part of its `access_path`; a part's `required_step` is on the first step that touches it. `run.py` adds its problems to the Manual's validation error, so a live answer gets the one repair retry.
- Modeler (`agents/modeler/rules.py`, requirements 1 to 3): every anim target, camera focus and listed PartsList part of the steps is in the plan, with each mapped tool as a `cached_asset` whose `asset_ref` is its id, and no unmapped tool or unused inventory item; ids are unique node names and parents exist without a cycle; each shape has the dims it reads; a part the dimension table lists has the table's shape and sizes; every device part's box, measured as the worker measures it, lies within the envelope plus 10%. Where the worker checks the same thing, the message is the worker's (`blender/scene_rules.py`). Requirement 5 is the bake in `fixtures/demo/model/`, whose manifest the tests compare with the demo plan.

### The Researcher

`agents/researcher/` is the first stage built from a Kiro spec: `.kiro/specs/researcher/` (requirements in EARS, design, tasks). Built on 2026-12-03 by Kiro Crew, and off the stand-in list since then, so it runs on every job, the demo included.

**How it works.** Code plans the research and the model only reads it. For each of the Detector's candidates (at most 3) `plan.py` writes up to 6 searches (the name, the maker's site, the datasheet, photos), `gather.py` runs them, takes the best pages from the results (at most 4 fetch attempts, a URL once for the whole job, the maker's own site first, one page per host first) and from those pages the best product images (at most 5 download attempts, 3 kept). An FCC ID, a UPC or an EAN the Detector read is looked up once. One model call (`request.py`, `prompt.md`) then sees the candidates, up to 4 of the user's frames, and each search, page, image and lookup, and answers with a verdict, four feature checks, the sources it used and, for a mismatch or an ambiguous answer, a hint. The model cannot ask for another page: `agents/llm/` has no tool loop, and one call keeps replay to one fixture. The upgrade is a planner call that adds queries (design, "Why code plans the research").

**What code decides** (`rules.py`, pure). `confidence_basis` and `confidence` come from evidence code can see: `ocr_model_agree` from the Detector's `ocr_agrees` on the chosen candidate's model, `lookup_validated` and a brand conflict from the lookups, `label_read_consistent` (the model and its brand read by OCR on 2 distinct frames, from the media index's OCR rows) and `user_typed` (the chosen candidate is the one `/identify` added), `visual_features_match` from the model's own feature checks (3 of 4). Of the model's own list code keeps only `conflicting_identifier`. The weights are the schema's. Each source's `kind` and `url` are written from what was fetched, and an answer that cites a source id, a URL or an image pointer the tools did not give it fails validation and gets the repair retry. `match` needs 2 different reference images, no more than one mismatching feature, and the candidate's model. With no frame of the user's device sent, all four features must be `unclear`, so the confidence cannot count the visual item. A copy of each reference image is stored under `jobs/<id>/reference/`, and `s3_key` names it; a replay job stores nothing and writes no `s3_key`.

**Tools** (`agents/tools/web.py`, with `ssrf.py` and `htmltext.py`), all in our code. `ssrf.get` is standard library only: http and https on ports 80 and 443, no user name in the URL, every address the host resolves to must be public (loopback, private, link-local including 169.254.169.254, carrier-grade NAT, multicast and reserved ones are refused, IPv4-mapped IPv6 as its IPv4 address), the connection goes to the checked address, redirects (at most 3) are checked from the start, and a body stops at its size limit (1 MB a page, 3 MB an image) and a 10-second deadline. iFixit hosts are refused. A failing tool returns `{"error": ...}`, which the model is shown; it does not fail the stage. Images are read as JPEG, PNG or WebP.

**Search.** No search API key exists in the project, so `SEARCH_PROVIDER` defaults to `duckduckgo`, which scrapes DuckDuckGo's lite results page and, when that answers 202 (a challenge, which happened after three quick searches from one address on 2026-12-03), Bing's results page. Neither is an API: the markup can change, and both can refuse a busy address, such as a cloud VM's. Then every search of a job returns an error and the model gets no page and must answer `ambiguous`. `SEARCH_PROVIDER=brave` with `BRAVE_API_KEY` is the supported route. A live search is cached for 7 days. Tavily is not built.

**Replay.** With a job's `replay` flag or `LLM_PROVIDER=replay` every tool reads `fixtures/tools/<tool>/<key>.json` (a missing record names the tool and the key) and opens no connection; a live tool writes its record only under `LLM_RECORD=1` inside `llm.recording()`. The request holds each search, page and lookup as its tool call, and each reference image as the SHA-256 of its bytes, so page text never reaches a fixture key. The records hold search results, page text cut to 8,000 characters, and for an image its type, size and hash.

**The demo.** `fixtures/tools/` holds the records of one live run on 2026-12-03 (4 searches, 4 pages, 3 images, from DuckDuckGo's lite page and Bing). `fixtures/researcher/` holds a **seeded** answer: `schemas/examples/hdd_demo/verified_product.json`, whose sources, reference images and feature checks come from that run (Amazon Nova 2 Lite, with no frames to compare, so the four features are `unclear` and the confidence is 0.5). Its `product` block stays the hand-written one that the Teardown's and the Modeler's seeded fixtures are keyed by, so the status document counts the answer as seeded. After a change to the prompt, the request, the tools' queries or the demo's DetectionResult, record the tools again with the live check and run `manage.py seed_fixture researcher`.

**The live check** (`scripts/gates/researcher_live_check.py`) runs the stage's tools live on the demo's DetectionResult, records only the tool records, makes one model call and writes the raw answer, the settled VerifiedProduct, the evidence and the token usage to `work/researcher-live/`. Its command is in the script's docstring. On 2026-12-03 Bedrock refused every Claude model for the team's account (`Model use case details have not been submitted for this account`), so the run used `LLM_PROVIDER=nova`: 3 runs, about $0.21 together (`docs/research/researcher-live-2026-12-03/`). For Claude Sonnet 4.6 once the form is sent: `LLM_PROVIDER=bedrock BEDROCK_MODEL_IDS=sonnet-5.5=global.anthropic.claude-sonnet-4-6 BEDROCK_STANDIN_API_VERSION=bedrock-2023-05-31`. The AWS CLI's `aws login` credentials need `botocore[crt]` in the SDK; export them with `aws configure export-credentials --format env` instead.

**What it leaves out.** The model's page choice (above), the 30-day cache by identifier, `reverse_image`, Tavily, a check that the model copied `dimensions_mm` in the `w`, `h`, `d` order the Modeler expects (the prompt says which is which), and any run against Claude: no Claude model has answered a Researcher request, so the `messages.parse` path with images and this prompt's schema has run only through the SDK's test double. A page's text is cut to 8,000 characters, so a long specification table may lose its end.

### The Ideator

`agents/ideator/` (spec: `.kiro/specs/ideator/`) is the closed-world stage. `run.py` sends the PartsList, SafetyReport and UserInventory, plus the lists code worked out from them (usable part ids, inventory ids, forbidden ids, tools the user has), to the model through `llm.run`. The model answers raw **proposals**: BuildIdea fields, no 3-extra limit, and `hazard_flags` (`weapon`, `high_voltage`, `salvaged_cell_power`), which is evidence and nothing more. `validator.py` (pure, no Django) then decides: each proposal that breaks no rule goes to `ideas`, the others to `rejected` with the first reason in this order and a `detail` sentence for the UI: `unknown_part`, `forbidden_part`, `too_many_extras`, `missing_tool`, `weapon_or_high_voltage`, `powered_by_salvaged_cell`. A flag can only add a rejection; code also reads the SafetyReport (a part classed `flash_capacitor`, `mains_psu_internal`, `crt`, `microwave` or `ccfl_mercury` is high voltage; `lithium_cell`, `damaged_lithium` or `button_cell` is a salvaged cell) and a short weapon word list over the title and pitch. The `Ideator` output model refuses an answer with no accepted idea, a repeated `idea_id`, or (first round) a missing tier, so a live answer gets the one repair retry.

`round` is the round of `fixtures/demo/ideator_round1_proposals.json` (2) for a replay job, so the demo's chain equals the examples, and `latest build_ideas round + 1` (or 1) for any other job. The demo's fixture in `fixtures/ideator/` is **seeded**: `seed_fixture ideator` stores the proposals of that hand-written file (a stage module may define `demo_answer()` when its model answer is not its artifact). The prompt asks for `sonnet-5.5`; a live run on a stand-in needs `BEDROCK_MODEL_IDS` as described above. On 2026-12-03 the account could not call any Anthropic model (use-case form not submitted), and one Nova 2 Lite call answered the demo request (`docs/research/ideator-run-2026-12-03/`). Not built: `/ideate` and the history of rounds (ideator input 4); the UI of the rejections belongs to `web-client`.

### The safety stage

`agents/safety/` is the safety gate's rule table (`docs/kiro-inputs/safety-gate.md`, requirements 1, 4, 5, 6 and 7). It calls no model. Built on 2026-12-01, and off the stand-in list since the same day, so it runs on every job, the demo included.

**For the demo drive the rules give the example's report.** `rules.evaluate` returns the seven findings of `schemas/examples/hdd_demo/safety_report.json`, with the same sentences, `forbidden_parts`, `job_outcome` and order. The order matters: the Manual sends the SafetyReport to the model as it is, so another order is another request, and the demo job would fail at `manual` with "no fixture for stage manual". The rules follow the order of the hazards in `templates/categories/hdd_35.json`. That file first listed `head_arm` before the two `vcm_magnet_bottom` rows, and the example lists it after them. On 2026-12-01 the `head_arm` row moved below them, and the Teardown's fixture was seeded again, because its request holds the template's hazards. The demo's PartsList is still a hand-written answer, so the demo's report is the rule table's reading of a hand-written list.

What the stage does:

- `run.py` reads the `hazards` of the template that the PartsList names in its source of kind `template` (`ref`, a file in `templates/categories/` under `DATA_ROOT`). A PartsList with no such source, as after "none of these", has no template. A template source that cannot be read fails the job.
- `rules.py` is pure. `ROWS` is the table of `.kiro/steering/safety-policy.md`: one row per hazard class, with its outcome and its required step. A rule fires on a hazard the template lists, then on the `kind` text of a PartsList hazard, then on a part's name. One finding is kept per target and class, the first that fired, so a template's own `required_step` wins over the row's text. Every finding has `origin: "rule"` and the class as its `rule_id`.
- A template covers the variants of its category (a mouse with a coin cell or with a rechargeable one), so a template hazard of a part the PartsList lacks gives no finding. One for `device` always does.
- A cell that a hazard kind or a part name calls swollen, punctured, leaking or hot (or bulging, dented, hissing, smoking, overheating, bad-smelling) is `damaged_lithium`. It replaces `lithium_cell` on that part and drops the template's step for the intact cell. The words count only beside a battery word or on a part that some rule calls a lithium cell.
- `forbidden_parts` lists every `block_part` and `warn_constrain` target once. `job_outcome` is `blocked` when any finding is `block_job`.
- `handoff.py` is pure. For a blocked report it writes the DisposalHandoff, which the report also carries as `disposal`: the reason in one sentence that names the part, what to do now, what not to do, drop-off options and, for a damaged battery, the manufacturer contact. Each `block_job` class has its own card. When several findings block a job, the most urgent class writes the card: a damaged battery first.
- The ZIP code is the one the job holds when the stage runs (`POST /api/jobs/{id}/zip`); it may be empty. It appears in the labels and in `zip`, and decides whether Oregon E-Cycles is offered: for an Oregon ZIP (97...) or none.
- A drop-off option is a link to a public page, plus the phone number of Oregon E-Cycles. Nothing is fetched and nothing about a ZIP is stored. Every link is a source of `docs/research/10-safety-impact.md`.

What it leaves out:

- **The model pass** (requirements 2 and 3). No model looks for hazards the rules missed, so a hazard that no template lists and no pattern names is not found.
- The patterns are a short list of English names. They do not read a part's `notes`, and they do not understand a denial: "battery not swollen" in a hazard kind blocks the job. The rules err towards a finding.
- No drop-off option is a site finder for the ZIP. The research names no locator the app may query: Earth911's terms limit its data to personal use, and no public API was found for Oregon E-Cycles. The kinds `earth911_link` and `manufacturer` are never written.
- A card is not written again when the ZIP changes after the block.
- The card's sentences were written from `docs/research/10-safety-impact.md` and have not been reviewed by anyone with safety training.
- Mutation tests have not run (mutmut does not run on macOS, and `[tool.mutmut]` does not list `agents/safety/tests/`). 23 hand-made mutants of the three modules were each caught by the tests.

## API

Paths have no trailing slash. Bodies and answers are JSON. The job id is a random UUID and is the only secret.

| Request | Answer |
|---|---|
| `GET /api/health` | 200 `{"status": "ok"}`; reads no database |
| `POST /api/jobs/demo` | 201 and the status document of a new demo job. 429 over the rate limit |
| `POST /api/jobs` | 201: the status document of a new job at `uploaded`, plus `upload` (below). Body ignored. 429 over the rate limit |
| `POST /api/jobs/{id}/uploaded` | body `{}`. 200 and the status document once segment 1 has started (below) |
| `GET /api/jobs/{id}` | 200 and the status document |
| `DELETE /api/jobs/{id}` | 204; removes every object under `jobs/{id}/`, then the job and its artifacts. 503 when storage cannot be reached; the job stays |
| `POST /api/jobs/{id}/inventory` | body: a UserInventory. Accepted at both pauses; the state stays. 409 once the job has `MAX_INVENTORY_VERSIONS` (20) versions |
| `POST /api/jobs/{id}/confirm` | body: `{"candidate_index": 0, "template_category": "hdd_35"}`. Accepted at `awaiting_product_confirm` |
| `POST /api/jobs/{id}/identify` | body: `{"model_text": "WD Caviar AC28400"}`, 3 to 80 printable characters once stripped. Accepted at `awaiting_product_confirm`: stores a UserIdentification and a new DetectionResult with the typed model as candidate 0, moves the job to `researching` and reruns the Researcher alone (segment 4), which returns it to the pause. 400 for a bad body or a demo job, 409 outside the pause or after `MAX_IDENTIFICATIONS` (3) answers |
| `POST /api/jobs/{id}/choose` | body: `{"idea_id": "idea_2", "user_notes": "..."}`. Accepted at `awaiting_build_choice` |
| `POST /api/jobs/{id}/zip` | body: `{"zip": "97331"}`, five digits as a string, or `""` to clear. Accepted at any state; the status document then carries `zip` |
| `GET /api/demo/model/{name}` | one file of the baked demo model in `fixtures/demo/model/`. A model of any other job is not served by the API: the status document's `files` holds presigned S3 URLs (below) |

A pause endpoint answers with the status document after its state transition. It answers 409 outside its pause, 400 for a body it cannot accept, and 404 for an unknown job. `/ideate`, `/photo` and `/zip` are not built.

`template_category` in `/confirm` is needed only when the confirmed candidate's match is `tie` or `none`: then it is one of the offered `options`, or `"none"`. `user_notes` in `/choose` is optional.

### Uploading a video

1. `POST /api/jobs` answers with the status document and:

   ```json
   "upload": {"method": "PUT", "url": "https://...", "expires_in": 600, "max_bytes": 300000000}
   ```

   `url` is a presigned S3 URL for the job's own key `jobs/{id}/video`. Only the `host` header is signed, so the client may send any `Content-Type`.
2. The client sends the file with one `PUT` to `url` (`xhr.upload` gives progress) before `expires_in` seconds pass.
3. `POST /api/jobs/{id}/uploaded` checks the object's size from its metadata, stores the object's ETag and size on the job (`upload_etag`, `upload_bytes`), and starts segment 1, whose first stage is `media`. The stage downloads the object with `If-Match` on that ETag and stops reading past `UPLOAD_MAX_BYTES`, so an object swapped in after the check fails the job ("The video changed after it was uploaded. Upload it again.") instead of being decoded. It answers:
   - 200 and the status document, now at `extracting_frames` (or further along, when `CELERY_TASK_ALWAYS_EAGER` runs the chain inside the request);
   - 409 when no object has arrived yet (the job keeps waiting), when the job has left `uploaded`, or for a demo job;
   - 400 for an empty video or one over `max_bytes`; the object is deleted and the job keeps waiting for a new PUT;
   - 503 when storage cannot be reached.

The 30-second limit needs the file itself, so `/uploaded` does not check it: the media stage does, and fails the job with "The video is 31.0 seconds long; the limit is 30 seconds. Record a shorter clip." The header's duration is only a claim, so the decode is also capped with `-t` at 32 seconds, and the job fails when more than 125 frames (4 a second for 31 seconds, the limit plus a 1-second tolerance, plus one) come out. The stage deletes its temporary copy of the video as soon as the hash and the decode are done, before OCR starts. The client checks the length before uploading too (`web-client` requirement 2).

`replay` is never set by these routes; only `POST /api/jobs/demo` sets it. A job that gets no `/uploaded` within `STUCK_JOB_MINUTES` ends as `failed` (the watchdog, below).

### The media stage

`agents/media/run.py` writes no Artifact. Under `jobs/{id}/media/` it stores up to 8 overview frames (`frame_NNN.jpg`, 1280 px on the long edge), up to 4 label crops (`crop_N.jpg`, at decoded resolution), a 180-degree copy of each crop with fewer than 12 recognised characters (`crop_N_r180.jpg`), and `media_index.json`: `video_sha256`, `ffmpeg_filter`, `decoded_frames`, `frames[]`, `ranked[]` (one entry per bucket), `crops[]` and `ocr[]`, as `docs/kiro-inputs/media.md` lists them. Every `key` in the index is relative to `jobs/{id}/`, so a recorded index works under any job. A demo job copies `fixtures/demo/media/` instead and runs neither ffmpeg nor OCR; until that folder exists it stores nothing.

OCR is RapidOCR 3 on onnxruntime, with the models its wheel ships; it downloads nothing. Text boxes merge into one label region when they overlap, touch or are closer than half a line height.

### The bpy worker stage

`agents/bpy_worker/run.py` turns a ScenePlan into the model files and a ModelManifest by running `blender/worker.py` (`docs/kiro-inputs/bpy-worker.md`, "Runner contract"; `blender/README.md`). The stage itself imports no Blender. Built on 2026-11-22.

- **The demo job** (`replay`) runs nothing and stores nothing, whatever `BLENDER_RUNNER` says. It gets the manifest baked beside the files in `fixtures/demo/model/`, and `GET /api/demo/model/<name>` serves them (modeler requirement 5). So the demo reaches `ready` with no S3 and no Blender, as on the staging copy (`scripts/staging.sh`).
- **Any other job** needs a runner. The stage writes `scene_plan.json`, `step_graph.json`, `verified_product.json` and, when the PartsList's category template names a dimension table, `dimensions.json` into `<work>/in`. The table is found by the Modeler's own `dimension_table`, which is why the stage reads the PartsList too. The runner then starts `worker.py -- <work>/in <work>/out` and gets at most `BLENDER_TIMEOUT_SECONDS`.
- **On success** the stage checks the worker's `manifest.json` against its schema and uploads each file a `*_key` names to `jobs/<id>/model/<name>` with its content type (`model/gltf-binary`, `model/vnd.usdz+zip`, `image/png`). The exploded pair and the thumbnail are absent when the plan's `export` flags turn them off; their keys stay null. The manifest it returns names the object keys, and deleting the job removes the files with the rest of its prefix. A key that is not a plain file of the output folder, a symbolic link included, is refused, and then nothing is uploaded. When the uploads stop part-way (a failed PUT, the soft time limit), the files this run stored are removed again; a removal that fails too is logged, and those files then stay until the job is deleted.
- **On failure** the job ends as `failed`. A non-zero exit with an `error.json` gives "The 3D model could not be built: (the worker's text) (part (id))", and the exception carries the part id (`WorkerFailed.part`) for the Modeler's revision, which is not built. With no `error.json` the message gives the exit code; the command's last output goes to the worker's log, not to the user.
- **What an error may say.** Its text becomes `Job.error`, which the client shows, so the stage writes it for the user and keeps the rest in the worker's log:
  - the worker's own text is cut at 300 characters, and whatever looks like an absolute path in it becomes `<path>` (`blender/worker.py` puts one into two of its messages); a `part` that is not a plain id is dropped;
  - a fault of the file system (no space, no permission) is a fixed sentence, because the system's text holds a path of the server;
  - a wrong setting is named, and its value is not repeated: "CONTAINER_HOST must be a unix:// socket path for the podman runner.";
  - a refusal by Podman is the call and its HTTP status, "Podman could not create the Blender container (HTTP 404).", and Podman's own text, which names the image, is logged.
- The work folder, `blender-<job id>-*` under `BLENDER_WORK_DIR`, is removed in every outcome that leaves the worker process alive to do it.

| `BLENDER_RUNNER` | What it does | What has run |
|---|---|---|
| `none` (the default) | No runner. A job that is not the demo fails with "No Blender runner is configured (BLENDER_RUNNER is none), so this job cannot get a 3D model." | tests |
| `local` | `BLENDER_COMMAND` with the two folders appended, as a subprocess in a process group of its own. At the time limit, and at the stage's soft time limit, the whole group is killed. Of the worker's environment the subprocess gets `PATH`, `HOME`, `TMPDIR`, `LANG`, `LC_*`, `UV_*`, `WORKER_ASSETS` and `BLENDER_*`, and nothing else, so no S3 credentials. For a checkout: the app image holds neither `blender/` nor Blender. | The stage's tests run a fake worker script in its place. With the real `blender/worker.py`: two tests, on 2026-11-22, macOS arm64, through the bpy wheel (`uv run --no-project --python 3.13 --with bpy==5.2.3 python blender/worker.py --`); they are skipped where uv's cache has no bpy. The default command, `blender -b ...`, has never run: no Blender install was at hand. |
| `podman` | One container from `BLENDER_IMAGE`, made through the Podman socket in `CONTAINER_HOST` with four REST calls (create, start, wait, remove) from the standard library, because the app image has no podman binary. The container mounts the `BLENDER_WORK_VOLUME` volume at `BLENDER_WORK_DIR`, the path the modeling worker has it at, gets the two folders as its arguments, has no network, and runs as the worker's uid and gid. Before and after the run the runner removes the container by its name, `ewaste-blender-<job id>`: after the time limit, and also when the answer to the create call never came. | **Never against Podman.** Podman was not installed where this was built. The tests answer the four calls from a fake server on a unix socket, so they prove what is sent and how each answer is read, not that Podman accepts it. |
| `openshift-job` | Not built: the stage refuses it with "The openshift-job Blender runner is not built." `deploy/openshift/base/workers.yaml` sets this value, so there only the demo job gets a model. | |

The viewer loads the GLB with `fetch()` from the bucket's origin, so the bucket's CORS rule must allow `GET` from the site: `ensure_bucket` sets it. In every test S3 is moto; the stage has not stored a model in SeaweedFS or Amazon S3. No job other than the demo reaches this stage through the app yet, because `ideator` is a stand-in that refuses it; the tests start from a job at `modeling` that holds the demo's artifacts.

### Housekeeping

Celery beat (`CELERY_BEAT_SCHEDULE` in `config/settings.py`) runs two tasks on the `housekeeping` queue (`CELERY_TASK_ROUTES`), which has one small consumer of its own, so neither waits behind a media or model stage. Every task has a time limit under the watchdog's: `CELERY_TASK_TIME_LIMIT` is `STUCK_JOB_MINUTES - 1` minutes (840 s) and the soft limit 60 s earlier; a stage that hits the soft limit fails its job with "The stage ran out of time." A worker prefetches one task at a time (`CELERY_WORKER_PREFETCH_MULTIPLIER = 1`).

- `jobs.tasks.sweep_expired`, hourly: deletes each raw video whose `delete_after` has passed (24 hours after `/uploaded`, or after `POST /api/jobs` when no upload was confirmed), deletes demo jobs older than 24 hours with their objects, and deletes objects under a `jobs/{id}/` whose job no longer exists. Hourly rather than daily, so no video outlives its 24 hours by more than an hour. It is a crontab entry at minute `SWEEP_MINUTE` (17), not an interval, so a worker that restarts more often than hourly cannot keep it from firing. A storage error on one job is logged and the job is tried again next hour; the other jobs and passes still run.
- `jobs.tasks.fail_stuck_jobs`, every minute. A job with a running stage is stuck when that stage's `started_at` is older than `STUCK_JOB_MINUTES`; a job in a running state with no running stage is waiting in a queue and is stuck only after `QUEUED_JOB_MINUTES` (60), measured from `updated_at`. An `uploaded` job counts by `STUCK_JOB_MINUTES` from `updated_at`: it waits for the client, not for a worker. A stuck job moves to `failed` with an error saying so. A stage still running for it cannot bring it back: `Job` refuses a save over a state that changed under it (`ConcurrentTransitionMixin`), and the next stage of the chain sees `failed` and stops.

### Settings added by the second pass

| Variable | Default | Meaning |
|---|---|---|
| `S3_ENDPOINT_URL` | unset: Amazon S3 | the API's S3 endpoint (`http://s3:8333` in compose) |
| `S3_PUBLIC_ENDPOINT_URL` | `S3_ENDPOINT_URL` | the endpoint the browser reaches, for the presigned PUT of the video and the presigned GETs of a stored model (`http://127.0.0.1:8333` for compose) |
| `S3_BUCKET`, `AWS_REGION` | `e-waste-dev`, `us-west-2` | |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | unset: boto3's chain | the instance role on the VM |
| `LIVE_UPLOADS` | off | `1` lets `POST /api/jobs` make upload jobs; otherwise it answers 403 and the host serves the recorded demo only. The web client's `VITE_LIVE_UPLOADS` only hides the button |
| `UPLOAD_URL_SECONDS` | `600` | how long the upload URL is valid |
| `UPLOAD_MAX_BYTES` | `300000000` | the largest video `/uploaded` accepts, and the most the media stage downloads |
| `UPLOAD_CORS_ORIGINS` | `https://<SITE_HOST>` when `SITE_HOST` is set, else `http://localhost:5173,http://127.0.0.1:5173` | comma-separated origins that `ensure_bucket` allows to `PUT` with a `Content-Type` header (the upload) and to `GET` (the viewer loading a stored model). `.env.example` sets `SITE_HOST=localhost`, so local development sets this to the http origin |
| `MAX_INVENTORY_VERSIONS` | `20` | `user_inventory` versions a job takes; the next `/inventory` answers 409 |
| `FFMPEG_BIN` | `ffmpeg` | the media stage's ffmpeg |
| `STUCK_JOB_MINUTES` | `15` | the watchdog's limit for a running stage, from its start |
| `QUEUED_JOB_MINUTES` | `60` | the watchdog's limit for a job waiting for a worker, from its last update |
| `SWEEP_MINUTE` | `17` | the minute of each hour at which the sweep runs |
| `DEMO_JOB_RATE`, `UPLOAD_JOB_RATE` | `20/hour`, `10/hour` | job creations per client IP |
| `NUM_PROXIES` | `1` | proxies in front of Django that append to `X-Forwarded-For`; the client is that many entries from the end. `0` means no proxy: the header is ignored and the peer address (`REMOTE_ADDR`) counts, which is DRF's own rule. `scripts/staging.sh` sets `0`, so every staging visitor, behind `vite preview`, shares one address |

Settings of the bpy worker stage (2026-11-22):

| Variable | Default | Meaning |
|---|---|---|
| `STAGE_STANDINS` | `ideator` | the stages that are stand-ins; `bpy_worker` left the default list on 2026-11-22, `safety` on 2026-12-01 and `researcher` on 2026-12-03 |
| `SEARCH_PROVIDER` | `duckduckgo` | the Researcher's web search: `duckduckgo` (no key; DuckDuckGo's lite page, then Bing's results page when DuckDuckGo answers with a challenge) or `brave` (needs `BRAVE_API_KEY`) |
| `BRAVE_API_KEY` | empty | the Brave Search API key, for `SEARCH_PROVIDER=brave` |
| `BLENDER_RUNNER` | `none` | `none`, `local` or `podman` (the table under "The bpy worker stage"); `openshift-job` is refused as not built |
| `BLENDER_COMMAND` | `blender -b --factory-startup --python-exit-code 1 --python <DATA_ROOT>/blender/worker.py --` | the `local` runner's command, split like a shell line; the stage appends `<in_dir> <out_dir>`. The bpy wheel's form also works: `uv run --no-project --python 3.13 --with bpy==5.2.3 python <path to worker.py> --` |
| `BLENDER_TIMEOUT_SECONDS` | `600` | the longest one worker run may take, as the OpenShift Job's `activeDeadlineSeconds`. Keep it under the stage's soft time limit (780 s with the default `STUCK_JOB_MINUTES`), which also covers the uploads |
| `BLENDER_WORK_DIR` | unset: the system's temporary folder for `local`, `/work/models` for `podman` | where the stage makes each run's folder. For `podman` it is the path at which the modeling worker has the shared volume, and it must exist |
| `BLENDER_IMAGE` | unset | `podman`: the Blender image. It must already be on the host (`ewaste-blender-pull.timer`); the runner pulls nothing |
| `BLENDER_WORK_VOLUME` | unset | `podman`: the named volume the Blender container shares with the modeling worker |
| `CONTAINER_HOST` | `unix:///run/podman/podman.sock` | `podman`: the Podman socket; only a `unix://` path is taken |
| `MODEL_URL_SECONDS` | `3600` | how long a presigned URL of a stored model file is valid |

`deploy/vm/quadlet/worker-modeling.container` sets `BLENDER_RUNNER=podman`, `BLENDER_IMAGE`, `BLENDER_WORK_VOLUME=models` and `CONTAINER_HOST`, and mounts the volume at `/work/models`; `compose.yaml` sets `BLENDER_RUNNER=none`.

The rate limits count in Redis when `REDIS_URL` is set (the `throttle` cache), so every gunicorn worker shares one count. Only job creation is limited: polling, pause posts and `DELETE` never are, and the VM's daily check makes one demo job a day from its own address, which no other client can spend.

### The status document

```json
{
  "id": "38c19e16-d790-4953-96ea-bae4af8e8f7b",
  "status": "awaiting_product_confirm",
  "replay": true,
  "created_at": "2026-11-20T19:06:56.101+00:00",
  "updated_at": "2026-11-20T19:06:56.140+00:00",
  "stages": [
    {"name": "media", "status": "done", "standin": true, "started_at": "...", "finished_at": "..."},
    {"name": "teardown", "status": "pending"}
  ],
  "artifacts": {
    "detection_result": {"version": 1, "payload": {}}
  },
  "template_matches": [
    {"candidate_index": 0, "category": "3.5in SATA hard drive", "match": "unique",
     "template_category": "hdd_35", "options": []}
  ],
  "recorded_inputs": [
    {"endpoint": "/inventory", "body": {}}
  ],
  "fixtures": {"replayed": 1, "seeded": 1}
}
```

- `stages` always lists all nine stages in pipeline order. `status` is `pending`, `running`, `done` or `failed`. `standin: true` means the stage stored a hand-written recorded output instead of running. `bpy_worker` no longer carries it: on a demo job the real stage hands out the model that the worker baked from the demo plan, which is why its `files` point at `/api/demo/model/`. `safety` does not carry it either: on a demo job the rule table computes the report.
- `artifacts` holds the latest version of each kind the job has. Each `payload` matches its schema in `schemas/`.
- `template_matches` appears only at `awaiting_product_confirm`. `match` is `unique`, `tie` or `none`; `options` is a list of `{"category", "label"}` to pick from, empty for a unique match.
- `error` appears only when `status` is `failed`.
- `recorded_inputs` appears only on a demo job: the pause inputs to post, in order. A demo job refuses any other body with a 400.
- `fixtures` appears only on a demo job: `{"replayed": 1, "seeded": 1}`. `replayed` counts the model answers the job's stages have replayed so far; `seeded` counts those that are seeded fixtures, hand-written examples rather than model answers. Each stage stores its own counts on its entry in `Job.stages` (`fixtures: {"replayed": n, "seeded": m}`) when it finishes, as `llm.run` reported them, and the status document sums the entries; it never recomputes a request, so a later prompt or fixture change cannot turn a replayed seeded answer into a "model" one. The video and the write-up must not present a seeded answer as the model's.
- `files` appears once the job has a `model_manifest`: it maps each `*_key` value the manifest sets to the URL to fetch that file from. A key that is null in the manifest has no entry.
  - On a demo job the keys are file names and the URLs are relative: `"model.glb": "/api/demo/model/model.glb"`.
  - On any other job the keys are object keys and the URLs are absolute, presigned S3 GET URLs: `"jobs/<id>/model/model.glb": "https://<bucket host>/jobs/<id>/model/model.glb?X-Amz-..."`. They are signed for `S3_PUBLIC_ENDPOINT_URL`, valid for `MODEL_URL_SECONDS`, and new in every status document, so a client that kept one past its lifetime fetches the document again. Each file comes back with the content type it was stored with. Only a file name directly under the job's own `jobs/<id>/model/` is signed. When the URLs cannot be signed (no credentials at that moment), the document goes out without `files`.

## Not built yet

- No stage is a stand-in. `safety` was one until 2026-12-01 ("The safety stage"), and `researcher` ("The Researcher") and `ideator` ("The Ideator") until 2026-12-03. A job that is not the demo passes `media` and then fails at `detector`: in replay mode no fixture exists for its request, and no live provider is set up.
- From `safety-gate`: the model pass (requirements 2 and 3), and the rest of "What it leaves out" under "The safety stage".
- From `bpy-worker`'s runner contract: the `openshift-job` runner (the stage refuses that value). The `podman` runner is written and has never run against Podman, and the `local` runner's default `blender -b` command has never run; "The bpy worker stage" says what did. No job has gone from an uploaded video to its own model: the stages before this one stop it.
- From `modeler`: requirement 4, the revision after the worker's report; the bpy worker stage raises the report (`WorkerFailed.part`), and nothing reads it yet.
- From `llm-replay`: prompt caching (3), the usage table (7), vcrpy tests of the provider adapters (10), and `reverse_image`. The live iFixit client. The tool records of `search`, `fetch_page`, `fetch_image` and the FCC and UPC lookups are built ("The Researcher").
- From `researcher`: the identifier-to-VerifiedProduct cache (spec input requirement 8; the search cache is built), `reverse_image` and Tavily; the rerun on a mismatch and the UI thresholds belong to `orchestrator` and `web-client` (`.kiro/specs/researcher/requirements.md`, "Out of scope").
- From `detector`: the rerun on a Researcher mismatch (6), and a check that every frame the answer cites was sent (the seeded demo answer cites frames the empty demo request does not hold).
- From `teardown`: the Redis cache (2), the "none of these" path past its salvage rule (10), the photo request (6), source priorities 3 and 4, and the live iFixit client with its guide search. The demo's guide records leave out the revision ids, every step and line id, the caution flags, and S2's steps and tools, which the repository does not hold, so in the demo the stage cannot check a line id or a step of S2.
- `/ideate` and the Ideator's history of rounds, `/photo`, rewriting a blocked job's disposal card when its ZIP changes (`/zip` only stores the code), and media requirement 8 (reusing stored frames and OCR rows by hash).
- `fixtures/demo/media/`: the demo video is not filmed yet, so the demo's Detector request carries no frames.
- The generated Pydantic models in `contracts/` (`bash scripts/gen_contracts.sh`) are used only by the Detector so far; the rest validates with `jsonschema`.

## Known gaps, from the code reviews of 2026-11-20

- A task delivered twice can store a second artifact version. A stage that finishes after the watchdog failed its job still stores its artifact, although the job stays `failed`.
- A stage that finds its job deleted removes the job's objects at once, but if storage fails at that moment they stay until the next hourly sweep.
- Beat needs exactly one process per deployment: the `worker-housekeeping` service. A second one would run every housekeeping task twice.
- The rate limit sees the real client only behind exactly `NUM_PROXIES` proxies that append to `X-Forwarded-For`. On the VM that is Caddy (`NUM_PROXIES=1`). On OpenShift the router sits in front of Caddy, so `NUM_PROXIES=1` counts every visitor as the router. It needs Caddy `trusted_proxies` naming the router and `NUM_PROXIES=2`. Caddy is not changed, and this setup is untested.
- The presigned PUT has no size limit: the full fix is a presigned POST policy with a `content-length-range` condition, which would also change the client. Until then an unconfirmed upload can occupy up to the store's single-PUT limit (5 GB on S3) until the sweep removes it, 24 hours after `POST /api/jobs`. After `/uploaded`, the media stage reads only the checked object (`If-Match` on its ETag) and no more than `UPLOAD_MAX_BYTES` of it.
- `ALLOWED_HOSTS` defaults to `*`; set `DJANGO_ALLOWED_HOSTS` once the API builds any absolute URL from the request. (The presigned URLs are built from the S3 settings, not from the Host header.)
- The bpy worker stage, after its review of 2026-11-22. Eight findings of that review are fixed; these are left as they are:
  - The `local` runner has no limit of its own once the Celery child process is killed outright while Blender runs (the hard time limit, an out-of-memory kill). Blender runs in a process group of its own, so it goes on with nothing to stop it, and its `blender-<job id>-*` folder stays under `BLENDER_WORK_DIR`. With `podman` the container runs on until the limit the runner asks Podman to keep, 60 seconds past `BLENDER_TIMEOUT_SECONDS`, and the next run of the same job removes it; nothing removes the folder.
  - A demo job's `bpy_worker` task, which only hands out the baked model, waits in the same `modeling` queue as real Blender runs, and that queue has one slot (`-c 1`): behind a real run the demo can wait up to `BLENDER_TIMEOUT_SECONDS`.
  - The Blender container gets no CPU or memory limit; the OpenShift Job template has both.
  - A model URL signed with temporary credentials (the VM's instance role) ends when those credentials do, which can be sooner than `MODEL_URL_SECONDS`. The client keeps the URLs of the document it loaded and does not ask for new ones.
  - Whether AR Quick Look and Scene Viewer open a presigned URL (a query string after `.usdz` or `.glb`) has not been tried on a phone.
- Mutation tests (`DATA_ROOT=<repo root> uv run --with mutmut mutmut run`, 2026-11-20, before the review fixes): 507 mutants, 496 killed, 11 survived. The survivors change error or log wording, or drop arguments that `Artifact.save` passes through. Not run on the second pass.
- Mutation tests of the bpy worker stage: one run, on 2026-11-22, on a Linux host, at commit `c8a1a99`, which is before the eight review fixes. It took `agents/bpy_worker/`, `agents/tools/model_files.py`, `file_urls` in `jobs/views.py` and `download_url` in `jobs/storage.py`: 543 mutants, 465 killed, 75 survived, 3 timed out. The survivors are 26 in `run.py`, 25 in `runners.py` (20 of them in `local`, where the 3 timeouts are too), 19 in `podman.py` and 5 in `file_urls`; they were not looked at one by one, and the stage has had no run since the fixes. Two things to know before the next run: `[tool.mutmut]` in `pyproject.toml` does not list the stage's tests (the run set `tests_dir` on its own copy), and on macOS every forked child of mutmut crashes, so it runs on Linux only.
