# Requirements: Detector

The Detector reads the media worker's keyframes, label crops and OCR table and writes a `DetectionResult` (`schemas/detection_result.schema.json`): one to three candidates for what the device is, the identifiers printed on it, and the frames it relied on. It reports what the images show. Code settles what code knows better (OCR agreement, `frames_used`, the type of an FCC ID). Background: `docs/kiro-inputs/detector.md` (the hand-written input of this spec, written after the code), `docs/research/04-detection.md`, the live evaluation of 2026-12-04 (summarized in `docs/submission/kiro-writeup.md`, section 2), `.kiro/steering/contracts.md`.

Terms. The **index** is the media stage's `media_index.json`: the video hash, the ffmpeg filter, the frames, the crops and the OCR rows. A **label region** is the frame and box that one label crop was cut from; its **turned copy** is the same crop rotated 180 degrees. A **token** is a run of characters between separators; the separators are white space and `: ; , / ( ) [ ]`. A **settled** answer is the model's answer after `rules.settle`.

## Requirement 1: A valid DetectionResult

**User story:** As the Researcher, I want an answer that fits the contract, so that I never have to check its shape.

#### Acceptance criteria

1. WHEN frames, crops and an OCR table arrive, THE Detector SHALL return a DetectionResult with 1 to 3 candidates that validates against `schemas/detection_result.schema.json`, including the conditions the generated model drops.
2. THE Detector SHALL ask the model through `llm.run` (which calls `messages.parse`), and an answer that fails the generated model or the rules of requirements 2.1, 3.1 and 5.1 SHALL get one repair retry that carries the error text; a second failure SHALL fail the stage.
3. WHEN a replay job has no recorded media, THE request SHALL be the system prompt and one user turn that says nothing was extracted and no OCR text was read.
4. WHEN a job's `replay` flag is set, THE Detector SHALL read the demo's recorded index and images from `fixtures/demo/media/`, call no model and return the seeded answer.
5. WHEN a live job has no stored index, THE Detector SHALL raise `MediaNotReady` instead of calling the model.
6. WHEN the model leaves `identifiers` or `visible_condition` null, THE settled answer SHALL leave the field out, because the schema allows no null there.

## Requirement 2: No model number from appearance

**User story:** As the maker, I do not want a model number that the app guessed from the shape of the case.

#### Acceptance criteria

1. A candidate's `model` SHALL be null or equal, character for character, to the `value` of one of the answer's identifiers; any other answer SHALL fail validation and get the repair retry.
2. THE Detector SHALL keep every identifier's `value` as the model wrote it, a `?` included, and SHALL NOT correct, complete or reformat it.
3. THE system prompt SHALL tell the model to copy identifiers exactly as printed, to write `?` for each unreadable character, never to infer a model number from appearance, and to give a candidate a `model` only from one of its identifiers.

## Requirement 3: A category always

**User story:** As the confirm screen, I want a category even for a device with no readable brand.

#### Acceptance criteria

1. EVERY candidate SHALL have a `category` that is not blank; a blank one SHALL fail validation and get the repair retry.
2. A candidate with a null `brand` and a null `model` and a category SHALL be a valid answer.

## Requirement 4: OCR agreement

**User story:** As the UI, I want to know which identifiers the text reader confirmed, from code and not from the model.

#### Acceptance criteria

1. WHEN some OCR row holds an identifier's `value` as whole consecutive tokens, ignoring case, THE settled `ocr_agrees` of that identifier SHALL be true.
2. WHEN no OCR row does, THE settled `ocr_agrees` SHALL be false, whatever the model wrote; this includes a live job whose OCR read nothing.
3. A `value` that holds `?`, or that has no token, SHALL never agree.
4. WHEN a replay job's request carried no OCR rows, THE settled answer SHALL keep the model's `ocr_agrees`, because the demo's seeded answer assumes an OCR pass that was not recorded.

## Requirement 5: No readable label

**User story:** As a maker whose label was out of focus, I want to be told how to refilm it, not shown an error.

#### Acceptance criteria

1. WHEN `label_found` is false, THE answer SHALL carry a `refilm_hint` that is not blank; an answer without one SHALL fail validation and get the repair retry.
2. A no-label answer, with a category-only candidate and no identifier, SHALL be a valid result that the stage returns.
3. WHEN the user turn says that no frames or crops were extracted, THE system prompt SHALL tell the model to give one candidate with a general category, set `label_found` to false and give a `refilm_hint`.

## Requirement 6: The request

**User story:** As the operator, I want every request to fit the model's limits and to cost a known amount.

#### Acceptance criteria

1. THE Detector SHALL send at most 8 overview frames: the sharpest ones of the index, in frame order.
2. THE Detector SHALL send the label regions of at most 4 regions, in the order of the index, each region with its upright crop and, when the index has one, its turned copy.
3. THE request SHALL hold at most 20 image blocks, whatever the index says; an index that repeats a crop SHALL not raise the count.
4. THE Detector SHALL send each image base64-encoded, and an image over 5 MiB SHALL stop the call before it is made.
5. EACH image SHALL follow a text line that names it (`frame 3, t=4.2s`, `label crop 1: frame 13, box 410,220,380,60`, with `, rotated 180 degrees` for a turned copy), and the OCR table SHALL follow with one row per text box: frame, box, text, confidence.
6. EACH image's identity SHALL come from the video hash, the ffmpeg filter, the frame index and, for a crop, its box and rotation, so that equal inputs give the same fixture key and no two images of a request share an identity.

## Requirement 7: The frames relied on

**User story:** As the Researcher, I want to know which frames to show the model again.

#### Acceptance criteria

1. EVERY frame an identifier cites in `frames` SHALL appear in the settled `frames_used`; code SHALL append the missing ones in ascending order after the model's own list, which stays at the front.
2. THE settling SHALL leave the candidates, `label_found`, `refilm_hint` and each identifier's `value` and `frames` as they were, and SHALL NOT change the answer it was given.

## Requirement 8: An FCC ID has the shape of one

**User story:** As the operator, I do not want an FCC lookup, a source and a confidence credit for a string that is not an FCC ID (the live evaluation of 2026-12-04, summarized in `docs/submission/kiro-writeup.md` section 2: a UL file number, `E64383`, typed `fcc_id`).

#### Acceptance criteria

1. AN identifier SHALL keep the type `fcc_id` only WHEN its value, in capitals with spaces and hyphens taken out, is 4 to 19 letters, digits or `?`: a grantee code of 3 or 5 characters and a product code of 1 to 14.
2. A value that is `E` followed by digits (or `?`) only, a UL file number, SHALL NOT be an FCC ID, whatever its length.
3. WHEN an identifier typed `fcc_id` fails 8.1 or 8.2, THE settled answer SHALL type it `other` and keep its `value`, `frames` and `ocr_agrees`, so that a candidate whose model is that value stays valid and the answer does not fail; an identifier of any other type SHALL keep its type.
4. THE Researcher SHALL run no FCC lookup for the retyped identifier, and SHALL still look up an FCC ID that has the shape.

## Requirement 9: Cited frames are frame numbers

**User story:** As the Researcher, I want the frame numbers an identifier cites to be frames of the media index, so that I see the user's frames (`work/kiro/eval/devices5-eval.md`, mouse: the model cited positions 1 to 7 and the Researcher saw no user frame).

#### Acceptance criteria

1. WHEN a live job's settled answer cites frames, and none of them is a frame number of the frames sent to the model, and all of them fit 1 to N or 0 to N-1 for the N frames sent, THE settling SHALL replace each cited number, in every identifier's `frames` and in `frames_used`, with the frame number at that position of the frames sent in ascending order.
2. WHEN none of the cited numbers is a frame number of the frames sent and some fits no position, THE settling SHALL leave every cited number as it is and SHALL NOT raise, so a model that cites a number of no frame does not fail a job that passed without the renumbering.
3. WHEN at least one cited number is a frame number of the frames sent, THE settling SHALL leave every cited number as it is.
4. A replay job SHALL NOT be renumbered or rejected, so the demo's artifacts do not change.
5. THE frames sent are the at most 8 sharpest frames of the index (`request.frames`), not every frame of the index, so a position counts only the frames the model was shown.

## Out of scope

- The rerun of the Detector with the Researcher's `hint`, the next-sharpest unused frames and rotated crops (spec input requirement 6). It is not built: the Detector reads no artifact besides the media index, and the pipeline has no transition back to `detecting` (`docs/architecture.md`, "Re-identifying at the confirm pause"). The typed model of `identify-by-label` covers the case for now.
- The 10-device evaluation with top-3 accuracy of at least 8 of 10: it needs live model calls, and tests run with no model call (`.kiro/steering/testing.md`). Its results are in `work/kiro/eval/`.
- A check that every frame number the model cites was among the frames sent (requirement 9 covers only a whole answer of positions).
- Web search, and confidence scoring, which the Researcher does in code.
- Changing the prompt: any edit to it changes the request key of the demo's replay fixture.
