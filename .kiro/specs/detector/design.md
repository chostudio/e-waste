# Design: Detector

## Overview

The Detector is one model call between two pieces of pure code. `request.py` turns the index into labelled image blocks and an OCR table. The model answers with a `DetectionResult`. `rules.py` checks the answer (inside the Pydantic validator, so a bad live answer gets the repair retry) and then settles it. `run.py` validates the settled answer a second time against the JSON Schema.

```
media_index.json + images
   │
   ▼  request.py   frames() ≤ 8, crops() ≤ 4 regions, blocks(): text line, image, ..., OCR table
   ▼  llm.run      Detection = generated DetectionResult + rules.problems  (one repair retry)
   ▼  rules.settle ocr_agrees, frames_used, fcc_id type, null fields left out
   ▼  jobs.validation.validate  (JSON Schema, with the if/then the generated model drops)
DetectionResult
```

## Components

| Module | Role | Requirements |
|---|---|---|
| `agents/detector/request.py` | which frames and crops are sent, the line that names each image, image identity, the OCR table; pure | 1.3, 6.1, 6.2, 6.3, 6.5, 6.6 |
| `agents/detector/rules.py` | `problems` (what breaks a rule), `ocr_read`, `fcc_id_shaped`, `settle`; pure | 2.1, 2.2, 3.1, 3.2, 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 7.1, 7.2, 8.1, 8.2, 8.3 |
| `agents/detector/run.py` | `Detection` (the generated model plus `problems`), `media_index`, `run`, `OUTPUT` | 1.1, 1.2, 1.4, 1.5, 1.6 |
| `agents/detector/prompt.md` | the system prompt | 2.3, 5.3 |
| `agents/llm/providers.py` | base64 images, the 5 MiB limit, the repair retry | 1.2, 6.4 |
| `agents/researcher/gather.py` | looks up only identifiers typed `fcc_id`, `upc` or `ean` | 8.4 |

## Data flow details

- **Rules versus settling.** A rule the model can follow on a second try goes to `problems` (a guessed model, a blank category, no refilm hint). A fact that code knows better goes to `settle` (OCR agreement, the frames an identifier was read in, the type of an FCC ID). The retyping of an FCC ID is in `settle` and not in `problems` on purpose: a repair retry would cost a second model call to fix a field the Researcher only needs to skip, and it could fail a job over it.
- **OCR agreement.** `ocr_read` splits the value and each OCR row into upper-case tokens and looks for the value's tokens as a consecutive run. `WD5000AAKX` does not agree with `WD5000AAKX-00ERMA0` (one token, more characters) and a value with `?` never agrees. A replay job whose request carried no OCR rows keeps the model's value, so the hand-written demo answer is not turned to false.
- **FCC ID shape.** `fcc_id_shaped` takes the value in capitals, removes spaces and hyphens and accepts 4 to 19 letters, digits or `?` that are not a UL file number (`E` and digits). The grantee code is 3 or 5 characters and the product code 1 to 14, so any run from 4 to 19 characters can be split that way; the 3-or-5 split cannot be told apart in the string, and the length bound is what code can check. A string of that kind that is not an FCC ID (`MH12345`, a UL file number with letters) still passes; the lookup then finds nothing and the identifier is not validated (`researcher` requirement 9.1).
- **Image count.** The media stage writes at most 20 images (`media/index.py`), and the Detector sends at most 8 frames plus 4 regions with 2 crops each, 16 in all. The index is read from storage, so `crops()` also keeps one crop per region and rotation: a repeated crop would otherwise raise the count past 20, and `canonical_request` would fail the stage.
- **Replay key.** The canonical request holds the system prompt, the output schema (`Detection.model_json_schema()`), the text lines, the image identities and the OCR table. `Detection` has no docstring, because Pydantic would put it in the schema. Nothing in this spec changes the prompt or the schema.

## Correctness properties

These are the property-based tests (`agents/detector/tests/test_properties.py`, and the two in `test_detector.py`).

1. **The output validates.** For every answer that follows the rules, the settled answer passes the JSON Schema, with or without OCR rows, live or replay. _Validates: Requirements 1.1, 1.6, 5.2_
2. **A model is read, never guessed.** For every answer, `problems` reports one line for each candidate whose `model` is not null and not the value of an identifier, and no other line of that kind. _Validates: Requirements 2.1_
3. **Settling keeps what the model wrote.** For every answer and OCR table, the candidates, `label_found`, `refilm_hint` and each identifier's `value` and `frames` are the same after `settle`, and the argument is not changed. _Validates: Requirements 2.2, 7.2_
4. **A category always.** `problems` reports one line for each candidate with a blank category, whatever else is in the answer. _Validates: Requirements 3.1_
5. **No label, a hint.** `problems` asks for a `refilm_hint` exactly when `label_found` is false and the hint is blank. _Validates: Requirements 5.1_
6. **The OCR table decides.** For every answer, claim and OCR table, a settled `ocr_agrees` equals `ocr_read(value, table)`; an identifier read inside any separators agrees; a value with `?`, or made of separators, never agrees; settling twice gives what settling once gives. _Validates: Requirements 4.1, 4.2, 4.3_
7. **Frames are closed.** For every answer, the frames the identifiers cite are in the settled `frames_used`, the model's list stays at the front, and only the missing frames are added. _Validates: Requirements 7.1_
8. **The request is bounded.** For every index, even one that repeats a crop, the request holds at most 20 images, the sharpest 8 frames, and whole regions of at most 4; it passes `canonical_request`. _Validates: Requirements 6.1, 6.2, 6.3_
9. **Identities are distinct.** For every index, no two images of a request share an identity. (The test checks distinct identities only, not each image's naming line.) _Validates: Requirements 6.5, 6.6_
10. **FCC shape.** A grantee code with a product code keeps `fcc_id`; a UL file number, with or without a hyphen or space, a value of 3 characters or fewer and a value of 20 or more are retyped `other`; the candidate that names it stays valid; every other type is untouched. _Validates: Requirements 8.1, 8.2, 8.3_

Example-based tests cover Requirements 1.2 to 1.5, 2.3, 3.2, 4.4, 5.3, 6.4, 6.5, 8.3 and 8.4. The demo chain test (`jobs/tests`) is the check that the replay key did not move.

## What the properties found

- **A repeated crop breaks the 20-image bound** (property 8, requirement 6.3). An index with more than 8 crops of one region gave a request with more than 20 images, and `canonical_request` raised `TooManyImages`. The media stage never writes such an index, but the Detector reads it from storage. `request.crops` now keeps one crop per region and rotation.
Only the repeated crop was found by a property. The UL file number below was found by the live evaluation; property 10 was written afterwards so it cannot come back.

- **A UL file number passes as an FCC ID** (found by the live evaluation, problem 5; encoded as property 10, requirement 8). `E64383` is 6 characters and fits a 5-character grantee code with a 1-character product code. Only a rule that names the UL pattern tells them apart.

## Decisions and limits

- **Frame numbers are not checked against the frames sent.** A model that cites frame 99 of a clip with 60 frames passes. `frames_used` only chooses which frames the Researcher shows again, and `researcher/request.frames` skips a number the index does not hold. Upgrade path: a context variable with the sent frames, read in `problems`, like the Researcher's `Offered`.
- **A contradictory answer passes.** `label_found: false` with identifiers is valid. The shared test helper `agents/llm/tests/helpers.py` draws such answers for other stages, and a rule here would break them.
- **The UL pattern can retype a real FCC ID.** `rules.UL_FILE_NUMBER` (E and digits) also matches a real FCC ID whose grantee code is E plus two digits and whose product code is all digits; such an ID is retyped `other` and loses its FCC lookup. Upgrade path: check the grantee code against the FCC grantee list.
- **No repair retry for the FCC type.** See "Rules versus settling".
