# Spec input: detector

Paste the section below into a new Kiro spec (requirements-first) named `detector`. Background: `docs/research/04-detection.md`.

---

Build the Detector stage. It turns the media worker's keyframes, label crops and OCR table into a `DetectionResult` (`schemas/detection_result.schema.json`).

**Inputs.**

- Up to 8 overview frames: the sharpest frame in each of 8 time buckets, 1280 px on the long edge.
- Up to 4 label crops cut from OCR text boxes with about 15% padding, at full resolution up to 2,576 px. For crops with little text, a copy rotated 180° is also included.
- An OCR table with rows of (frame, box, text, confidence).
- Each image is labelled in the prompt, for example "frame 3, t=4.2s".

**Requirements (EARS).**

1. WHEN frames and crops arrive, THE Detector SHALL return a schema-valid DetectionResult with 1–3 candidates, using `messages.parse()` with one repair retry.
2. THE Detector SHALL copy every identifier exactly as printed, writing `?` for an unreadable character. It SHALL NOT infer a model number from appearance alone.
3. THE Detector SHALL always give a `category`, even when the brand is unknown.
4. WHEN OCR read the same identifier string, THE Detector SHALL set `ocr_agrees: true` for that identifier.
5. WHEN no label text is readable, THE Detector SHALL set `label_found: false` and give a `refilm_hint`. This is a normal path, not an error.
6. WHEN the Researcher returns a mismatch with a `hint`, THE Detector SHALL run again with the hint, the next-sharpest unused frame in each bucket, and rotated crops, at most twice per job (the orchestrator's limit). Rerunning on identical inputs would only replay the same fixture.
7. THE Detector SHALL send at most 20 image blocks per request, each base64-encoded and under 5 MB.
8. THE Detector SHALL record the frame indices it relied on in `frames_used`.

**Properties for PBT.**

- Output always validates against the schema.
- Every `identifiers[].frames` value appears in `frames_used`.
- The request never exceeds 20 image blocks.

**Evaluation.** Use the 10-device test set from `docs/research/04-detection.md`. The target is top-3 accuracy of at least 8/10. The no-name charger and the PC fan must end at "category only".

**Out of scope.** Web search. Confidence scoring, which the Researcher does in code.
