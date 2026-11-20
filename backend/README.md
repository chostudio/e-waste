# Backend

Django API and Celery pipeline. As of 2026-11-20 this is the walking skeleton of the slice (`docs/kiro-inputs/SLICE.md`, step 1): the job state machine, the HTTP API and nine stand-in stages. The recorded demo-drive job runs from `POST /api/jobs/demo` to `ready`. No stage calls a model yet.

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
| `agents/tools/template_match.py` | the category-template matcher (longest alias wins) |

## Adding a real stage

1. Write `agents/<stage>/run.py` with `run(job, inputs) -> dict`. `inputs` maps each artifact kind the stage reads to its latest payload; the result maps each kind it writes to a payload. The stage names and their kinds are the `STAGES` table in `jobs/pipeline.py`.
2. Delete the stage's name from `DEFAULT_STANDINS` in `config/settings.py`. The `STAGE_STANDINS` environment variable overrides that list for one environment.

The orchestrator validates every output against its schema and ends the job as `failed`, with the error stored, when a stage raises or returns something else.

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
  ]
}
```

- `stages` always lists all nine stages in pipeline order. `status` is `pending`, `running`, `done` or `failed`. `standin: true` means the stage stored a hand-written recorded output instead of running.
- `artifacts` holds the latest version of each kind the job has. Each `payload` matches its schema in `schemas/`.
- `template_matches` appears only at `awaiting_product_confirm`. `match` is `unique`, `tie` or `none`; `options` is a list of `{"category", "label"}` to pick from, empty for a unique match.
- `error` appears only when `status` is `failed`.
- `recorded_inputs` appears only on a demo job: the pause inputs to post, in order. A demo job refuses any other body with a 400.
- `files` appears on a demo job once it has a `model_manifest`: it maps each `*_key` value of the manifest to the URL to fetch it from.

## Not built yet

- Every stage: all nine are stand-ins, so a job that is not the demo ends as `failed` with "stage media is not built yet".
- `llm.run`, fixtures keyed by request hash, and `seed_fixture`.
- Uploads, S3, the 24-hour video deletion, `/ideate`, `/photo`, `/zip`, the Detector rerun on a mismatch.
- Any use of the generated Pydantic models in `contracts/` (`bash scripts/gen_contracts.sh`): the skeleton itself validates with `jsonschema` only.

## Known gaps, from the code review of 2026-11-20

- A worker killed in the middle of a stage leaves its job in a running state for good: nothing times a job out. A task delivered twice can store a second artifact version.
- `POST /api/jobs/demo` has no rate limit, and nothing deletes old demo jobs. Add both before the judges' URL is public.
- `ALLOWED_HOSTS` defaults to `*`; set `DJANGO_ALLOWED_HOSTS` once the API builds any absolute URL.
- Mutation tests (`DATA_ROOT=<repo root> uv run --with mutmut mutmut run`, 2026-11-20, before the review fixes): 507 mutants, 496 killed, 11 survived. The survivors change error or log wording, or drop arguments that `Artifact.save` passes through.
