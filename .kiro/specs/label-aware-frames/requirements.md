# Requirements: Label-aware frames

Sources: `work/kiro/eval/stages-eval.md` (problem 3), `docs/kiro-inputs/media.md` (requirements 3 to 6), `docs/architecture.md` ("Media worker", "OCR pass").

## Introduction

The media stage keeps the sharpest frame of each of 8 time buckets. Sharp is not the same as informative: on the hard-drive test clip the label is on one frame out of eight, and on another clip the small spec text never reached OCR. The Researcher and Detector depend on the label, so the stage should choose frames that show it. This feature scores the sharpest decoded frames by how much label text OCR reads on them, keeps up to 3 frames with the best score, fills the remaining slots by time bucket as before, and reads the best label crop a second time at twice the size.

Terms. A *candidate* is one of the `LABEL_CANDIDATES` sharpest decoded frames. A *token* is a run of letters and digits. A *readable token* is a token of at least 3 characters in a text box with confidence of at least 0.8. The *label score* of a frame is the number of distinct readable tokens on it, ignoring case. A *label frame* is a kept frame that was chosen for its label score. A *fill frame* is a kept frame chosen by time bucket.

### Requirement 1: Frames are scored by their label text

**User story:** As a user filming a device label, I want the app to look at the frames where the label can be read, so that the model number reaches the Detector.

#### Acceptance criteria

1. WHEN the clip is decoded, THE media stage SHALL read the text of the `LABEL_CANDIDATES` (24) sharpest decoded frames, an equal sharpness going to the earlier frame, with the OCR it already uses (four rotations, best rotation kept).
2. THE label score of a frame SHALL be the number of distinct readable tokens in its text boxes, whatever the order of the boxes; a box under 0.8 confidence SHALL add nothing.
3. WHEN the environment variable `MEDIA_LABEL_CANDIDATES` holds a whole number from 0 to 120, THE stage SHALL use it as `LABEL_CANDIDATES`; WHEN it is missing or holds anything else, THE stage SHALL use 24; WHEN it is 0, THE stage SHALL choose frames exactly as before this feature.
4. THE stage SHALL read the text of a frame at most once, and SHALL read at most `LABEL_CANDIDATES` frames plus the fill frames that are not candidates.

### Requirement 2: The frame choice keeps the label

**User story:** As a user, I want the overview to include the frames that show the label, without losing the spread over time.

#### Acceptance criteria

1. WHEN candidate frames contain readable text, THE media stage SHALL keep the frame with the highest label score; a tie goes to the sharper frame, then to the earlier one.
2. THE stage SHALL keep up to 3 label frames, taking candidates by falling label score (same tie rule), and SHALL skip a candidate whose score is 0 or that is a near-duplicate (the existing difference hash and threshold) of a label frame already kept.
3. THE stage SHALL fill the remaining slots by time bucket as before: in bucket order, each bucket that holds no label frame keeps its sharpest frame that is not a near-duplicate of a frame already kept. WHEN there are more such buckets than free slots, THE stage SHALL drop the fill frames that are least sharp, the later one first on a tie.
4. THE stage SHALL keep at most 8 frames, in time order, none twice; from 8 decoded frames on, no two kept frames SHALL be near-duplicates.
5. WHEN no candidate has a label score above 0, or the pass is off, THE chosen frames SHALL be those chosen before this feature, for the same input.
6. A clip with fewer than 8 decoded frames SHALL keep all of them.
7. THE same decoded frames and the same OCR text SHALL give the same choice, and the media index built from it SHALL be equal.

### Requirement 3: The best label is read twice

**User story:** As a user, I want small print on the label read, so that the model number is not lost.

#### Acceptance criteria

1. WHEN the kept frames' text boxes make at least one label region, THE stage SHALL cut the first region (the one with the most text) from its frame, enlarge it to 2 times its size, read it with the same OCR, and add each box whose text, ignoring case and spaces, is not already read on that frame.
2. THE added boxes SHALL be in the decoded frame's coordinates and inside the frame, and SHALL be part of that frame's OCR rows in the index.
3. THE label regions and crops SHALL be planned after the added boxes, so a crop can cover text found by the second read.
4. THE second read SHALL happen once per job.

### Requirement 4: What the stage stores does not change

**User story:** As the owner of the Detector and the demo, I want the output to keep its shape.

#### Acceptance criteria

1. THE media index SHALL keep its fields; its `frames` SHALL be the kept frames, its `ocr` rows SHALL come from kept frames only, and frames and crops together SHALL number at most 20.
2. THE stage SHALL store only the kept frames, the crops and the index; the OCR of a candidate that is not kept SHALL not be stored.
3. A replay job SHALL run neither ffmpeg nor OCR and SHALL store what it stored before.
4. WHEN the video cannot be used, THE stage SHALL fail with the same messages as before.
