# Requirements: Identify by label

Sources: `work/kiro/eval/stages-eval.md` (problems 2 and 5), `docs/architecture.md` ("Confidence is computed in code" and "Re-identifying at the confirm pause"), `.kiro/steering/contracts.md` ("Confidence"), `.kiro/specs/researcher/requirements.md` (requirement 4).

## Introduction

The label is the key evidence for what a device is. Two things fail today. A correct label read tops out at 0.5 for a drive, because the only items that can apply are OCR agreement (+0.5) and a visual match that needs web evidence (+0.2). And when the app is not sure, the confirm screen says a typed model number "comes in a later version", because no endpoint takes it. This feature adds a basis item for a label that was read the same way on more than one frame, a basis item for a model the user typed, and `POST /api/jobs/{id}/identify`, which takes the typed text and reruns the Researcher.

Terms. A *label read* is a model string that appears as whole tokens in the OCR rows of a frame. An identifier is *contested* when the Detector gave it with `ocr_agrees: false` while the OCR table has text on at least one frame the identifier cites. The *typed candidate* is the candidate that the identify endpoint adds; its evidence holds the line `typed by the user from the device label`.

### Requirement 1: A consistent label read earns confidence

**User story:** As a user with a clear label, I want the app to reach the one-candidate screen from the label alone, so that I do not depend on a web search that may fail.

#### Acceptance criteria

1. THE basis item `label_read_consistent` SHALL hold WHEN the chosen candidate's model is read as whole tokens, ignoring case and punctuation, in the OCR rows of at least 2 distinct frames, AND the candidate's brand, when it has one, is read in the OCR text of at least one of those frames; it adds 0.3.
2. THE item SHALL be worked out by code from the media index's OCR rows and SHALL be ignored when the model writes it in its own basis list.
3. WHEN a model string contains `?`, THE item SHALL not hold.
4. WITH no OCR rows (a demo job, or a video where OCR read nothing), THE item SHALL not hold.
5. THE weights table in `rules.py`, `docs/architecture.md`, `docs/demo-project.md` and the description of `schemas/verified_product.schema.json` SHALL list the item with its 0.3.

### Requirement 2: An identifier that OCR contradicts gets no credit

**User story:** As a user, I do not want a model number that the text reader could not find to count as evidence or to steer the search.

#### Acceptance criteria

1. WHEN an identifier is contested, THE Researcher SHALL give it no credit: `ocr_model_agree` SHALL not hold for it.
2. WHEN a candidate's model rests only on contested identifiers (every identifier equal to the model, compared without case and punctuation, is contested, and there is at least one), THE Researcher SHALL treat the candidate as having no model: it SHALL not search for that string and SHALL show the model with no model to the Researcher's model call.
3. THE Researcher SHALL not look up a contested identifier (FCC or UPC).
4. WHEN the OCR table has no text on any frame the identifier cites, THE identifier SHALL not be contested, so a video where OCR read nothing keeps the Detector's candidates.

### Requirement 3: The user can type the model

**User story:** As a user whose label the camera could not read, I want to type the model number from the label, so that the job goes on with it.

#### Acceptance criteria

1. THE endpoint `POST /api/jobs/{id}/identify` SHALL accept the JSON object `{"model_text": string}` only while the job is `awaiting_product_confirm`; in any other state it SHALL answer 409 with the text `/identify is not accepted while the job is <state>`.
2. THE endpoint SHALL refuse with 400 a body that is not an object, a `model_text` that is not a string, and a `model_text` that is shorter than 3 or longer than 80 characters after stripping, or that holds a character that is not printable (control characters, line breaks, tabs), or that holds no letter and no digit, or that has any key besides `model_text`.
3. THE endpoint SHALL refuse with 400 on a demo job, because it takes only the recorded inputs.
4. THE endpoint SHALL refuse with 409 once the job holds `MAX_IDENTIFICATIONS` (3) typed answers, so a client cannot start unlimited reruns.
5. WHEN the answer is accepted, THE endpoint SHALL store a `UserIdentification` artifact (`schemas/user_identification.schema.json`) with the stripped text, store a new `DetectionResult` version in which the typed candidate is candidate 0 and a `model_number` identifier with the typed text and no frames is added, move the job to `researching` and queue the Researcher alone; the state change SHALL be committed before the answer is sent.
6. WHEN the Researcher stage ends, THE job SHALL return to `awaiting_product_confirm`, with `template_matches` worked out again for the new candidates.
7. A second answer SHALL replace the typed candidate of the first one; the DetectionResult SHALL never hold more than 3 candidates, and the typed candidate is kept.
8. THE rerun SHALL cost the Researcher only: the media, Detector and every stage after the pause SHALL not run again.

### Requirement 4: What the user typed is evidence

**User story:** As a user, I want a typed model number that the label's OCR text confirms to be enough for one-candidate confidence.

#### Acceptance criteria

1. THE basis item `user_typed` SHALL hold WHEN the chosen candidate is the typed candidate; it adds 0.3.
2. WHEN the OCR rows read the typed text as whole tokens, THE typed identifier SHALL have `ocr_agrees: true`, worked out by code in the Researcher, so that `ocr_model_agree` also holds and the confidence is 0.8 (0.5 + 0.3) or more.
3. WHEN the OCR rows do not read the typed text, THE confidence SHALL come from `user_typed` and the other items only; typed text alone SHALL not reach 0.8.
4. THE Researcher SHALL show its model call that the user typed the model, in the typed candidate's evidence line, and SHALL search with the typed text.
5. WHEN the model answers `match` for the typed candidate, THE product's model SHALL contain the typed text, or the typed text SHALL contain the product's model, compared without case and punctuation, so that `Caviar AC28400` and `AC28400` agree.
6. WHEN the DetectionResult holds a typed candidate, THE Researcher SHALL offer its model call that candidate only, so the model cannot choose a Detector guess the user has already overruled. (Added 2026-12-04 after the live eval: the model chose the brand-only candidate and `user_typed` was lost.)

### Requirement 5: The confirm screen asks, and takes the answer

**User story:** As a user, I want a place on the confirm screen to type the model, and to see the result there.

#### Acceptance criteria

1. WHEN the confidence is below 0.5, THE confirm screen SHALL show the form "Type the model from the label" in place of the text that said the step comes later.
2. THE form SHALL have a text field with the placeholder `WD Caviar AC28400`, a one-line hint on where labels usually are, and a submit button that is disabled while the text is shorter than 3 or longer than 80 characters or while a request is running.
3. THE confirm screen SHALL also show a link or field "None of these? Type the model" under the list of candidates whenever the list has more than one candidate or the confidence is below 0.8.
4. WHEN the user submits, THE client SHALL call `POST /api/jobs/{id}/identify`, show the job while it is `researching` as it shows any running job, and show the confirm screen again when the job returns to `awaiting_product_confirm`.
5. THE demo job SHALL not show the form, because the demo takes only recorded inputs.
6. WHEN the server refuses the text, THE client SHALL show the server's reason and keep the text in the field.
