# Reuse before building: open-source parts for the e-waste backend

Round 2, lane 13, researched 2026-11-08. Versions and dates come from libraries.io (a PyPI and npm mirror); PyPI blocked scripted fetches.

## TL;DR

- **No project generator.** cookiecutter-django is current [1] but adds allauth and a custom user model [3]. Use `startproject` with Celery's Django setup [6]; copy its compose and Celery files (BSD-3-Clause) [5].
- **Job states: django-fsm-2** (MIT) [9]. Avoid the AGPL-family django-fsm 5.x and Viewflow [13][15]. A human pause is the end of a Celery chain [16].
- **Media.** The ffmpeg CLI plus opencv-python-headless [27][30]. OCR with RapidOCR, which runs PaddleOCR models on ONNX (Apache-2.0) [37][38], plus our own four-way rotation, because PaddleOCR's text-line classifier knows only 0° and 180° [34].
- **Search: the official tavily-python** [51]. iFixit, FCCID.io, UPCitemdb and Brave have no maintained official Python client, so we write thin ones.
- **SSRF: requests-hardened** [67], plus our own DNS-rebinding tests as OWASP describes [56][57]. Advocate is unmaintained [60].
- **LLM, replay, contracts, storage.** anthropic 2.6.0 [84] with `parse()` [76] and the tool runner [79]. VCR.py supports the SDK's httpx2 transport [82][86]. Pydantic exports JSON Schema 2020-12 [93] for json-schema-to-typescript [95]. SeaweedFS is the dev S3 store [120], not MinIO [118].

## Findings

### 1. Project starters

- cookiecutter-django targets Django 6.0 and Python 3.14 [1], offers Celery and Flower [2], and is BSD-3-Clause [5]. It also generates allauth, a custom user model and an ASGI option [3], and its author calls it opinionated [4]. No tagged release was visible (observed).
- Celery has needed no extra Django library since 3.1 [6]; 5.7 is current [7]. Lighter templates found in search were small or stale (unverified).

### 2. Job states and human pauses

- django-fsm-2 is a maintained fork of django-fsm [8]. `protected=True` lets only transitions change the state [11], and `ConcurrentTransitionMixin` raises on a concurrent change [12]. That covers a task and the confirm endpoint racing on one job (inference).
- django-fsm returned as 5.0.x on 27 Oct 2026 [14] under AGPL-3.0-or-later with a Viewflow exception [13], while its libraries.io metadata says BSD-3-Clause-Attribution (observed). Viewflow is AGPL v3 with extra permissions [15].
- A chain runs signatures in order [16], passing each result on [17]. Chain 1 ends at `awaiting_product_confirm`; the confirm view enqueues chain 2 (lane 09). Serializing a running chain [19] is unnecessary: the next chain is fixed (inference).
- `acks_late` suits idempotent tasks only [18]: keep the (job, stage, input hash) check.
- Anthropic routes human approval to the manual loop, not the tool runner [20]; our pauses fall between chains (inference).

### 3. Media: frames and OCR

- PyAV bundles FFmpeg, needs Python 3.12+ [21], and its README prefers the ffmpeg CLI when that does the job [22]. ffmpeg-python last shipped in 2019 [25]. Keep lane 04's ffmpeg command via `subprocess`.
- opencv-python-headless has no GUI code [26]. OpenCV is Apache 2 [27], and the wheels bundle FFmpeg under LGPLv2.1 [28]. Both the 4.14 and 5.0 lines got releases in July 2026 [29]. Variance of the Laplacian is one line [30].
- OCR engines:
  - PaddleOCR claims PP-OCRv6 beats v5 and runs 5.2× faster on CPU [31]. Its text-line classifier knows only 0° and 180° [34]; its document classifier handles four orientations [35]. It can run on onnxruntime [36].
  - RapidOCR ships those models as ONNX [37]. It is the lightest CPU option (inference: no Paddle or PyTorch runtime).
  - EasyOCR runs on CPU [40] but depends on PyTorch, and was last released in September 2024 [41]. Its idea of rotating each box and keeping the best result is worth copying [42].
  - Tesseract works best at 300 dpi or more [43], a poor fit for small label text in video frames (inference).
  - docTR can return rotated boxes [44]; it runs on PyTorch (unverified).

### 4. Lookups and search

- iFixit has no official Python client. pyfixit calls itself "working, but incomplete" [47]. FixitPy [49] documents only guide and media calls, with no search or wiki (observed). Write about 60 lines of our own (inference).
- FCCID.io, UPCitemdb: no official Python client found (searched 2026-11-08); fccid.io returned 403 to `curl` (observed).
- Tavily's SDK is free "for personal use" up to 1,000 credits a month [53].
- Brave charges $5 per 1,000 requests with $5 of credit a month [54]. Its API page shows no official Python SDK (observed).

### 5. SSRF protection

- OWASP: a second DNS lookup between check and connection bypasses the check [56]; connect to the validated IP but keep the hostname for Host, SNI and certificates [57]; disable redirects [58].
- Python 3.13 fixed false positives and false negatives in `ipaddress` [59], so run on 3.13 or later.
- Advocate is unmaintained [60] and built on requests [61].
- safehttpx offers only an async GET [63] and validates through Google DNS [64], which a locked-down worker may not reach (inference).
- requests-hardened wraps requests [66], blocks private and loopback ranges, and works with redirects [67]. Its sync API suits Celery prefork workers (inference). Its docs do not say whether it pins the validated IP.
- drawbridge pins DNS to the validated IP [70] but is alpha and unaudited [71]. libraries.io says it was removed from PyPI [72], while PyPI's JSON API still served it on 8 Nov (observed).
- httpx-secure protects only async httpx clients [74]; the project has 3 stars (observed).

### 6. LLM layer and record/replay

- `parse()` validates the response and returns the model [76]. Constraints Claude can't take are simplified in the request but still enforced locally [77].
- The tool runner loops through request, tool call and result [78]. `@beta_tool` builds each schema from the function signature [79], and an exception becomes an error result [80]. That fits the Researcher's `search`, `fetch_page` and `fetch_image`.
- Use `AnthropicBedrockMantle` for new Bedrock projects [81]. (Overtaken on 2026-11-22: Mantle does not serve the 5.5 models from `us-west-2`, so the backend uses `AnthropicBedrock`; see report 09, "Checked 2026-11-22".) One top-level `cache_control` turns on automatic caching [85].
- The SDK sends requests through httpx2, which respx and pytest-httpx miss by default [82]. VCR.py lists httpx2 as supported [86] (untested). `before_record_request` can rewrite a request before it is stored [87]: replace each base64 image with its SHA-256 and match on that (inference). pytest-recording wraps VCR.py for pytest [90]. Stage fixtures stay our own SHA-256 store (lane 09).

### 7. Contracts

- Pydantic emits JSON Schema 2020-12 and OpenAPI 3.1 [93], with a `mode` parameter [94]. Feed the output to json-schema-to-typescript.
- pydantic-to-typescript only wraps json2ts [97]; a 20-line script does the same (inference). datamodel-code-generator outputs only Python models [99].
- Hypothesis's `from_type()` finds a strategy for a type [104]. hypothesis-jsonschema [100] is fully tested only on drafts 04, 05 and 07 [101], so prefer strategies built from the models. polyfactory generates fake Pydantic instances [107].

### 8. Storage

- django-storages takes a custom endpoint [110] and signs URLs by default [111].
- boto3 presigned URLs grant temporary access [114]. Its upload example is a presigned POST [115] with policy conditions [116], which could cap upload size (inference).
- MinIO is AGPL v3 [117], source-only [118], with unmaintained binaries [119]; its README banner says the repository is unmaintained (observed).
- SeaweedFS `weed mini` is a single-node S3 gateway that issues presigned URLs [120]. Its README calls RustFS an Apache 2.0 rewrite of MinIO [122]. Garage implements the S3 API [124]; its license is not on that page. moto has a server mode for any AWS SDK [123].

## Reuse table

| Need | Package or project | URL | License | Latest version, date | Maintained | How we use it | Risk |
|---|---|---|---|---|---|---|---|
| Starter | cookiecutter-django | https://github.com/cookiecutter/cookiecutter-django | BSD-3-Clause [5] | no tag (observed) | yes | copy compose, Celery config | extras [3] |
| Starter | Celery | https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html | (unverified) | 5.7 [7] | yes | `config/celery.py` | low |
| Job states | django-fsm-2 | https://libraries.io/pypi/django-fsm-2 | MIT [9] | 4.3.0, 2026-10-28 [10] | yes | `Job.status` | small project |
| Job states | django-fsm 5.x; Viewflow | https://libraries.io/pypi/django-fsm | AGPL family [13][15] | 5.0.1, 2026-10-27 [14] | yes | avoid | license |
| Frames | opencv-python-headless | https://libraries.io/pypi/opencv-python-headless | Apache 2 [27]; FFmpeg LGPLv2.1 [28] | 4.14.0.94, 2026-07-28 [29] | yes | Laplacian variance | two major lines |
| Frames | PyAV; ffmpeg-python | https://libraries.io/pypi/av | BSD-3-Clause [23]; n/a | 19.0.2, 2026-10-21 [24]; 0.2.0, 2019-07-06 [25] | yes; no | avoid | none |
| OCR | RapidOCR + onnxruntime | https://raw.githubusercontent.com/RapidAI/RapidOCR/main/README.md | Apache-2.0 [38] | 3.10.0, 2026-10-08 [39] | yes | label crops, 4 rotations | accuracy not measured |
| OCR | PaddleOCR | https://libraries.io/pypi/paddleocr | Apache-2.0 [32] | 3.7.0, 2026-06-11 [33] | yes | orientation fallback | heavier (inference) |
| OCR | docTR | https://libraries.io/pypi/python-doctr | Apache 2.0 [45] | 1.1.0, 2026-08-21 [46] | yes | rotated-text fallback | PyTorch (unverified) |
| OCR | EasyOCR; Tesseract | https://libraries.io/pypi/easyocr | n/a | 1.7.2, 2024-09-24 [41] | no; yes | avoid | stale; 300 dpi [43] |
| iFixit | pyfixit; FixitPy | https://libraries.io/pypi/fixitpy | n/a | 0.1.1a2, 2013-10-15 [48]; 0.2.21, 2026-01-11 [50] | no; unclear | write our own client | no search calls |
| Search | tavily-python | https://libraries.io/pypi/tavily-python | MIT [51] | 0.8.5, 2026-10-06 [52] | yes | `search` tool | "personal use" [53] |
| Search | brave-search | https://libraries.io/pypi/brave-search | n/a | 0.2.0, 2024-04-27 [55] | no | plain HTTP instead | none |
| SSRF | requests-hardened | https://libraries.io/pypi/requests-hardened | BSD-3-Clause [68] | 1.3.0, 2026-07-14 [69] | yes | `fetch_page`, `fetch_image` | IP pinning undocumented |
| SSRF | drawbridge | https://libraries.io/pypi/drawbridge | n/a | 0.1.2, 2026-02-27 [73] | unclear [72] | checklist only | alpha [71] |
| SSRF | safehttpx; httpx-secure; Advocate | https://libraries.io/pypi/safehttpx | n/a | 0.2.0, 2026-09-28 [65]; 2.0.0, 2026-10-27 [75]; 1.0.0, 2020-07-14 [62] | yes; yes; no | avoid | async only; Google DNS |
| LLM | anthropic[bedrock] | https://libraries.io/pypi/anthropic | Apache-2.0 [83] | 2.6.0, 2026-11-05 [84] | yes | `parse`, tool runner, caching | runner is beta (inference) |
| Replay | vcrpy; pytest-recording | https://libraries.io/pypi/vcrpy | MIT [88][91] | 9.4.2 [89]; 0.14.1 [92]; both 2026-11-02 | yes | adapter tests | large image bodies |
| Types | json-schema-to-typescript | https://libraries.io/npm/json-schema-to-typescript | MIT [95] | 16.0.0, 2026-08-28 [96] | yes | `web/` types | npm step in CI |
| Types | pydantic-to-typescript | https://libraries.io/pypi/pydantic-to-typescript | n/a | 2.0.0, 2024-11-22 [98] | slow | skip | thin wrapper |
| Tests | hypothesis; hypothesis-jsonschema | https://libraries.io/pypi/hypothesis | MPL-2.0 [105][102] | 6.170.15, 2026-11-06 [106]; 0.23.2, 2026-10-27 [103] | yes | invariants; schema smoke tests | draft gap [101] |
| Fixtures | polyfactory | https://libraries.io/pypi/polyfactory | MIT [108] | 3.5.0, 2026-10-21 [109] | yes | fake contracts | low |
| Storage | django-storages[s3] + boto3 | https://libraries.io/pypi/django-storages | BSD-3-Clause [112]; boto3 (unverified) | 1.14.6, 2025-04-02 [113] | slow | presigned URLs | Django 6.1 (unverified) |
| Dev S3 | SeaweedFS; moto | https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/README.md | Apache 2.0 [121]; moto (unverified) | (unverified) | yes | compose store; test server | browser CORS (unverified) |
| Dev S3 | MinIO | https://raw.githubusercontent.com/minio/minio/master/README.md | AGPL v3 [117] | source only [118] | no [119] | avoid | no fixes |

## Implications for e-waste

**Adopt**
- Core: `startproject`, DRF, Celery per its docs [6], django-fsm-2 [11], chains split at the pauses [16].
- Media: ffmpeg CLI, opencv-python-headless [30], RapidOCR [37].
- Network and LLM: tavily-python [51], requests-hardened [67], anthropic[bedrock] [76][78].
- Tests: vcrpy, pytest-recording [86][90], json-schema-to-typescript [95], Hypothesis, polyfactory [104][107].
- Storage: django-storages, boto3 [110][114], SeaweedFS for dev [120], moto for tests [123].

**Adapt**
- cookiecutter-django's compose and Celery files, with the BSD notice [5].
- drawbridge's checklist: pin the IP, re-check each redirect, drop auth headers [70].
- EasyOCR's rotation idea [42]; PaddleOCR's orientation model if needed [35].

**Avoid**
- django-fsm 5.x, Viewflow [13][15]; ffmpeg-python [25], PyAV [22], EasyOCR [41], Tesseract [43].
- pyfixit, FixitPy [48][50], brave-search [55], Advocate [60], safehttpx [63].
- pydantic-to-typescript [97], datamodel-code-generator [99], MinIO [118].

**Candidate `requirements.txt`.** Python 3.13 for the `ipaddress` fixes [59]. The last eight lines are dev-only. `#u` marks versions from PyPI's JSON API, not a fetched page (unverified).

```text
Django>=6.1,<7                  #u
djangorestframework>=3.18,<4    #u
celery[redis]>=5.7,<6
psycopg[binary]>=3,<4           #u
gunicorn>=23,<24                #u
pydantic>=2.14,<3               #u
anthropic[bedrock]>=2.6,<3
django-fsm-2>=4.3,<5
django-storages[s3]>=1.14,<2
boto3>=1.43,<2                  #u
opencv-python-headless>=4.14,<5
rapidocr>=3.10,<4
onnxruntime>=1,<2               #u
requests-hardened>=1.3,<2
tavily-python>=0.8,<0.9
pytest>=8,<10                   #u
pytest-django>=4,<5             #u
vcrpy>=9.4,<10
pytest-recording>=0.14,<0.15
hypothesis>=6.170,<7
hypothesis-jsonschema>=0.23,<0.24
polyfactory>=3.5,<4
moto[server]>=5,<6              #u
```

**Skeleton backend layout**

```text
backend/
  config/     settings.py urls.py wsgi.py celery.py
  jobs/       models.py (Job, Artifact, FSM) api.py tasks.py admin.py
  contracts/  one module per contract; export_schemas.py
  agents/     client.py detector.py researcher.py teardown.py safety.py ideator.py manual.py modeler.py
  tools/      net.py search.py fetch.py ifixit.py lookups.py
  media/      frames.py ocr.py crops.py
  replay/     canonical.py store.py fixtures/
  storage/    presign.py
  tests/      contracts/ ssrf/ replay/ cassettes/
schemas/      JSON Schema for web/ (json2ts)
```

## Risks and open questions

- **requests-hardened** documents only "private and loopback" [67]. Test rebinding hostnames, a redirect to `169.254.169.254`, IPv4-mapped and decimal or hex IPs; on failure add a connect-time check [57].
- **Tavily's "personal use" wording** [53] versus a public, prize-bearing demo. Keep Brave behind the same interface [54].
- **RapidOCR accuracy** on the 10-device label set is unmeasured; docTR is the fallback [44].
- **Upload size.** A presigned PUT cannot cap it; a POST policy might [116] (inference).
- **django-storages** has had no release since April 2025 [113]; test with Django 6.1 in week 1.
- **Untested:** vcrpy over httpx2 [86], SeaweedFS CORS for browser uploads, OCR container sizes.

## Sources

1. https://github.com/cookiecutter/cookiecutter-django
2. https://github.com/cookiecutter/cookiecutter-django
3. https://github.com/cookiecutter/cookiecutter-django
4. https://github.com/cookiecutter/cookiecutter-django
5. https://github.com/cookiecutter/cookiecutter-django
6. https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html
7. https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html
8. https://libraries.io/pypi/django-fsm-2
9. https://libraries.io/pypi/django-fsm-2
10. https://libraries.io/pypi/django-fsm-2
11. https://libraries.io/pypi/django-fsm-2
12. https://libraries.io/pypi/django-fsm-2
13. https://libraries.io/pypi/django-fsm
14. https://libraries.io/pypi/django-fsm
15. https://libraries.io/pypi/django-viewflow
16. https://docs.celeryq.dev/en/stable/userguide/canvas.html
17. https://docs.celeryq.dev/en/stable/userguide/canvas.html
18. https://docs.celeryq.dev/en/stable/userguide/tasks.html
19. https://dev.to/totally_chase/how-you-can-implement-resumable-tasks-in-celery-3nk5
20. https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner
21. https://libraries.io/pypi/av
22. https://libraries.io/pypi/av
23. https://libraries.io/pypi/av
24. https://libraries.io/pypi/av
25. https://libraries.io/pypi/ffmpeg-python
26. https://libraries.io/pypi/opencv-python-headless
27. https://libraries.io/pypi/opencv-python-headless
28. https://libraries.io/pypi/opencv-python-headless
29. https://libraries.io/pypi/opencv-python-headless
30. https://pyimagesearch.com/2015/09/07/blur-detection-with-opencv/
31. https://libraries.io/pypi/paddleocr
32. https://libraries.io/pypi/paddleocr
33. https://libraries.io/pypi/paddleocr
34. https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/OCR.html
35. https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/OCR.html
36. https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/OCR.html
37. https://raw.githubusercontent.com/RapidAI/RapidOCR/main/README.md
38. https://raw.githubusercontent.com/RapidAI/RapidOCR/main/README.md
39. https://libraries.io/pypi/rapidocr
40. https://libraries.io/pypi/easyocr
41. https://libraries.io/pypi/easyocr
42. https://www.jaided.ai/easyocr/documentation/
43. https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html
44. https://libraries.io/pypi/python-doctr
45. https://libraries.io/pypi/python-doctr
46. https://libraries.io/pypi/python-doctr
47. https://libraries.io/pypi/pyfixit
48. https://libraries.io/pypi/pyfixit
49. https://fixitpy.readthedocs.io/en/latest/
50. https://libraries.io/pypi/fixitpy
51. https://libraries.io/pypi/tavily-python
52. https://libraries.io/pypi/tavily-python
53. https://libraries.io/pypi/tavily-python
54. https://brave.com/search/api/
55. https://libraries.io/pypi/brave-search
56. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
57. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
58. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
59. https://docs.python.org/3/library/ipaddress.html
60. https://libraries.io/pypi/advocate
61. https://libraries.io/pypi/advocate
62. https://libraries.io/pypi/advocate
63. https://libraries.io/pypi/safehttpx
64. https://libraries.io/pypi/safehttpx
65. https://libraries.io/pypi/safehttpx
66. https://libraries.io/pypi/requests-hardened
67. https://libraries.io/pypi/requests-hardened
68. https://libraries.io/pypi/requests-hardened
69. https://libraries.io/pypi/requests-hardened
70. https://libraries.io/pypi/drawbridge
71. https://libraries.io/pypi/drawbridge
72. https://libraries.io/pypi/drawbridge
73. https://libraries.io/pypi/drawbridge
74. https://libraries.io/pypi/httpx-secure
75. https://libraries.io/pypi/httpx-secure
76. https://platform.claude.com/docs/en/build-with-claude/structured-outputs
77. https://platform.claude.com/docs/en/build-with-claude/structured-outputs
78. https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python
79. https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python
80. https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner
81. https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python
82. https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python
83. https://libraries.io/pypi/anthropic
84. https://libraries.io/pypi/anthropic
85. https://platform.claude.com/docs/en/build-with-claude/prompt-caching
86. https://vcrpy.readthedocs.io/en/latest/installation.html
87. https://vcrpy.readthedocs.io/en/latest/advanced.html
88. https://libraries.io/pypi/vcrpy
89. https://libraries.io/pypi/vcrpy
90. https://libraries.io/pypi/pytest-recording
91. https://libraries.io/pypi/pytest-recording
92. https://libraries.io/pypi/pytest-recording
93. https://pydantic.dev/docs/validation/latest/concepts/json_schema/
94. https://pydantic.dev/docs/validation/latest/concepts/json_schema/
95. https://libraries.io/npm/json-schema-to-typescript
96. https://libraries.io/npm/json-schema-to-typescript
97. https://libraries.io/pypi/pydantic-to-typescript
98. https://libraries.io/pypi/pydantic-to-typescript
99. https://libraries.io/pypi/datamodel-code-generator
100. https://libraries.io/pypi/hypothesis-jsonschema
101. https://libraries.io/pypi/hypothesis-jsonschema
102. https://libraries.io/pypi/hypothesis-jsonschema
103. https://libraries.io/pypi/hypothesis-jsonschema
104. https://hypothesis.readthedocs.io/en/latest/reference/strategies.html
105. https://libraries.io/pypi/hypothesis
106. https://libraries.io/pypi/hypothesis
107. https://libraries.io/pypi/polyfactory
108. https://libraries.io/pypi/polyfactory
109. https://libraries.io/pypi/polyfactory
110. https://django-storages.readthedocs.io/en/latest/backends/amazon-S3.html
111. https://django-storages.readthedocs.io/en/latest/backends/amazon-S3.html
112. https://libraries.io/pypi/django-storages
113. https://libraries.io/pypi/django-storages
114. https://docs.aws.amazon.com/boto3/latest/guide/s3-presigned-urls.html
115. https://docs.aws.amazon.com/boto3/latest/guide/s3-presigned-urls.html
116. https://docs.aws.amazon.com/boto3/latest/guide/s3-presigned-urls.html
117. https://raw.githubusercontent.com/minio/minio/master/README.md
118. https://raw.githubusercontent.com/minio/minio/master/README.md
119. https://raw.githubusercontent.com/minio/minio/master/README.md
120. https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/README.md
121. https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/README.md
122. https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/README.md
123. https://docs.getmoto.org/en/latest/docs/server_mode.html
124. https://garagehq.deuxfleurs.fr/
