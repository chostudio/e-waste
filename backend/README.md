# Backend

Django API and Celery pipeline. As of 2026-11-20 this is the walking skeleton of the slice (`docs/kiro-inputs/SLICE.md`, step 1 and the first stage of step 3): the job state machine, the HTTP API, the model-call layer with record and replay, the Detector as the first real model stage, and eight stand-in stages. The recorded demo-drive job runs from `POST /api/jobs/demo` to `ready`. No model has been called yet: the Detector replays a seeded fixture, a hand-written answer (see "Model calls and replay").

Built with Claude Code, not in Kiro (`docs/submission/README.md`, "Who builds with what").

## Run it

```bash
cd backend
uv sync
uv run pytest -q                  # no services needed
uv run ruff check . && uv run pyright
```

A local API with no Postgres, Redis or worker: every chain runs inside the request.

```bash
cd backend
CELERY_TASK_ALWAYS_EAGER=1 uv run python manage.py migrate
CELERY_TASK_ALWAYS_EAGER=1 uv run python manage.py runserver 127.0.0.1:8080
```

With no `DATABASE_URL` the database is `backend/dev.sqlite3`. `compose.yaml` runs the same code on Postgres and Redis with three workers.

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
| `agents/tools/records.py`, `agents/tools/ifixit.py` | tool records for replay, and the iFixit client's replay side |
| `agents/tools/template_match.py` | the category-template matcher (longest alias wins) |

## Adding a real stage

1. Write `agents/<stage>/run.py` with `run(job, inputs) -> dict`. `inputs` maps each artifact kind the stage reads to its latest payload; the result maps each kind it writes to a payload. The stage names and their kinds are the `STAGES` table in `jobs/pipeline.py`.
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
| `LLM_PROVIDER` | `replay` (the default), `bedrock` (`AnthropicBedrockMantle`, AWS credential chain) or `anthropic` (first-party API key) |
| `LLM_RECORD` | `1`: write a fixture after each successful live call. Recording is a deliberate human step |
| `AWS_REGION` | the Bedrock client's region |

- **Replay.** With `LLM_PROVIDER=replay`, or for a job whose `replay` flag is set (the demo job, whatever `LLM_PROVIDER` says), `llm.run` returns the answer in `fixtures/<stage>/<key>.json` and calls nothing. A missing fixture raises `MissingFixture`, which names the stage and the key; the job fails with that text. A replay job never records.
- **The key** is the SHA-256 of the canonical request: provider-independent JSON with sorted keys holding the stage, the prompt version, the logical model, effort, thinking, `max_tokens`, the system prompt, the tools, the output schema and the messages. A frame or crop appears as the hash of (video hash, ffmpeg filter, frame index, crop box), an iFixit guide as `(guideid, revisionid)`, a tool result as the hash of (tool, arguments). Provider, region and time are left out.
- **A live call** uses `client.messages.parse()` with the output model, `tool_choice` left on auto, and one repair retry with the validation error appended. Images go as base64, at most 5 MB each and 20 a request. The SDK is imported only on a live call. Neither provider has been called over the network yet, and Bedrock's data retention is not set: the SDK's Messages API has no field for it.
- **Recording** stores the answer, the provider's model id, the token usage, the prompt version, the canonical request and `recorded_at`. The recorder refuses a fixture that would hold a line (12 or more characters) of iFixit text the request carried.
- **Seeded fixtures.** `seed_fixture <stage>` stores the demo's file from `schemas/examples/hdd_demo/` under the demo request's key, with `"seeded": true`. It is a hand-written answer, not a model's. A recorded fixture for the same key replaces it and drops the mark; a seeded one never replaces a recorded one.
- **Tools.** `agents/tools/records.py` keeps tool records in `fixtures/tools/<tool>/<key>.json`, keyed like a tool result. `agents/tools/ifixit.py` reads guide records in replay (references only: ids, URL, authors, license, tool names, step and line ids, caution flags); its live HTTP client is not built.

### The Detector

The Detector reads the media stage's index (`media_index.json`): up to 8 overview frames, the crops of up to 4 label regions with their 180-degree copies, and the OCR table. A replay job reads the index in `fixtures/demo/media/`. That folder does not exist until the demo video is filmed, and then the rule is: no index means no frames, no crops and no OCR rows, so the request is the system prompt plus a user turn that says nothing was extracted. That is the request the committed seeded fixture answers. Recording the demo media changes the request; seed or record its fixture again then.

Code checks each answer: a candidate's `model` must be the value of one of its identifiers, every category must be non-empty, and `label_found: false` needs a `refilm_hint`. A broken rule is a validation error, so a live answer gets the repair retry. Code then sets `ocr_agrees: true` for an identifier the OCR table holds as whole tokens, adds every identifier's frames to `frames_used`, and drops a null `identifiers` or `visible_condition`, which the schema does not allow.

## API

Paths have no trailing slash. Bodies and answers are JSON. The job id is a random UUID and is the only secret.

| Request | Answer |
|---|---|
| `GET /api/health` | 200 `{"status": "ok"}`; reads no database |
| `POST /api/jobs/demo` | 201 and the status document of a new demo job |
| `GET /api/jobs/{id}` | 200 and the status document |
| `DELETE /api/jobs/{id}` | 204; removes the job and its artifacts |
| `POST /api/jobs/{id}/inventory` | body: a UserInventory. Accepted at both pauses; the state stays |
| `POST /api/jobs/{id}/confirm` | body: `{"candidate_index": 0, "template_category": "hdd_35"}`. Accepted at `awaiting_product_confirm` |
| `POST /api/jobs/{id}/choose` | body: `{"idea_id": "idea_2", "user_notes": "..."}`. Accepted at `awaiting_build_choice` |
| `GET /api/demo/model/{name}` | one file of the baked demo model in `fixtures/demo/model/` |

A pause endpoint answers with the status document after its state transition. It answers 409 outside its pause, 400 for a body it cannot accept, and 404 for an unknown job. `/ideate`, `/photo`, `/zip` and the upload are not built.

`template_category` in `/confirm` is needed only when the confirmed candidate's match is `tie` or `none`: then it is one of the offered `options`, or `"none"`. `user_notes` in `/choose` is optional.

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

- `stages` always lists all nine stages in pipeline order. `status` is `pending`, `running`, `done` or `failed`. `standin: true` means the stage stored a hand-written recorded output instead of running.
- `artifacts` holds the latest version of each kind the job has. Each `payload` matches its schema in `schemas/`.
- `template_matches` appears only at `awaiting_product_confirm`. `match` is `unique`, `tie` or `none`; `options` is a list of `{"category", "label"}` to pick from, empty for a unique match.
- `error` appears only when `status` is `failed`.
- `recorded_inputs` appears only on a demo job: the pause inputs to post, in order. A demo job refuses any other body with a 400.
- `fixtures` appears only on a demo job: `{"replayed": 1, "seeded": 1}`. `replayed` counts the model answers the job's stages have replayed so far (one per stage that ran its own code to the end and calls a model); `seeded` counts those that are seeded fixtures, hand-written examples rather than model answers. The video and the write-up must not present a seeded answer as the model's.
- `files` appears on a demo job once it has a `model_manifest`: it maps each `*_key` value of the manifest to the URL to fetch it from.

## Not built yet

- Eight stages are stand-ins, so a job that is not the demo ends as `failed` with "stage media is not built yet". The Detector is real but reads frames only from the demo's recorded media.
- From `llm-replay`: prompt caching (3), the usage table (7), vcrpy tests of the provider adapters (10), and the tool records of `search`, `fetch_page`, `fetch_image`, `reverse_image` and the FCC and UPC lookups. The live iFixit client.
- From `detector`: the rerun on a Researcher mismatch (6), and a check that every frame the answer cites was sent (the seeded demo answer cites frames the empty demo request does not hold).
- Uploads, S3, the 24-hour video deletion, `/ideate`, `/photo`, `/zip`.
- The generated Pydantic models in `contracts/` are used only by the Detector so far; the rest validates with `jsonschema`.

## Known gaps, from the code review of 2026-11-20

- A worker killed in the middle of a stage leaves its job in a running state for good: nothing times a job out. A task delivered twice can store a second artifact version.
- `POST /api/jobs/demo` has no rate limit, and nothing deletes old demo jobs. Add both before the judges' URL is public.
- `ALLOWED_HOSTS` defaults to `*`; set `DJANGO_ALLOWED_HOSTS` once the API builds any absolute URL.
- Mutation tests (`DATA_ROOT=<repo root> uv run --with mutmut mutmut run`, 2026-11-20, before the review fixes): 507 mutants, 496 killed, 11 survived. The survivors change error or log wording, or drop arguments that `Artifact.save` passes through.
