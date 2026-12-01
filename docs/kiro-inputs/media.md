# Spec input: media

Paste the section below into a new Kiro spec (requirements-first) named `media`. Background: `docs/research/04-detection.md` §1 and "Media worker", and `docs/research/13-reuse-pipeline.md` §3.

---

Build the media stage in `backend/agents/media/`. It turns the uploaded video into what the Detector reads: overview frames, label crops and an OCR table. It calls no model.

**Libraries.** The ffmpeg CLI through `subprocess`; opencv-python-headless for sharpness; RapidOCR on onnxruntime for text. All run on CPU.

**Output.** Image files under the job's storage prefix, plus one index file, `media_index.json`. The index is an internal file of this stage and the Detector, not an Artifact kind and not a contract in `schemas/`. It holds:

- `video_sha256` and `ffmpeg_filter` (the exact filter string used). Together with a frame index and a crop box, these two values are a frame's identity in the fixture key (the `llm-replay` spec input, requirement 4).
- `frames[]`: `index` (position in the decoded 4 fps sequence), `t_seconds`, `bucket` (0–7), `sharpness`, `key` (where the image is stored).
- `ranked[]`: for each bucket, the other decoded frame indices in falling sharpness, so a Detector rerun can ask for the next-sharpest unused frame (the `detector` spec input, requirement 6).
- `crops[]`: `frame`, `box` (x, y, w, h in that frame's pixels, after padding), `rotated_180`, `key`.
- `ocr[]`: `frame`, `box`, `text`, `confidence`.

**Requirements (EARS).**

1. WHEN a video is longer than 30 seconds, THE stage SHALL stop and move the job to `failed` with a reason the client can show. The client rejects such clips too (the `web-client` spec input, requirement 2); this is the server's own check.
2. THE stage SHALL decode at 4 frames a second with `ffmpeg -i <in> -vf "fps=4,scale='min(1920,iw)':-2" -q:v 2 f_%03d.jpg`, and SHALL leave ffmpeg's automatic rotation on, so a phone video filmed sideways reaches the model upright.
3. THE stage SHALL score every decoded frame by the variance of its Laplacian, split the clip into 8 equal time buckets, and keep the sharpest frame of each bucket. WHEN that frame is a near-duplicate of a frame already kept (by a perceptual hash; a difference hash over a small grey thumbnail is enough), THE stage SHALL take the bucket's next-sharpest frame instead. A clip with fewer than 8 decoded frames keeps them all.
4. THE stage SHALL run OCR on each kept frame at four rotations (0°, 90°, 180°, 270°) and keep the rotation with the highest mean confidence. It SHALL write each text box with its text and confidence, in the upright frame's coordinates.
5. THE stage SHALL merge text boxes that overlap or touch into label regions, keep at most 4 regions with the most recognised characters, and cut each one from its decoded frame with about 15% padding, clipped to the frame. WHEN a region has little text (a named constant), THE stage SHALL also store a copy rotated by 180°.
6. THE stage SHALL store overview frames at 1280 px on the long edge and label crops at their decoded resolution, at most 2,576 px on the long edge. Every stored image SHALL be under 5 MB, and frames, crops and rotated copies together SHALL number at most 20, the limit of image blocks in one request.
7. THE stage SHALL be deterministic: the same video and the same settings give the same index.
8. THE stage SHALL reuse stored frames when a job's video hash is already processed, and stored OCR rows when a crop's hash is.
9. IN a replay job (the job's `replay` flag), THE stage SHALL run neither ffmpeg nor OCR. It SHALL read the recorded index and images from `fixtures/demo/media/`, so the demo's fixture keys cannot drift with an ffmpeg or OCR version. The demo footage is the team's own, so its frames may be stored there; a user's frames never are.
10. THE stage SHALL NOT copy the raw video anywhere outside the job's storage prefix. The orchestrator deletes it after 24 hours (the `orchestrator` spec input, requirement 9).

**Properties for PBT.** Generate random sharpness sequences, text boxes and frame sizes, and check that:

- at most 8 frames are kept, no two share a bucket, and each is the sharpest frame of its bucket that is not a near-duplicate of an earlier kept frame;
- every crop box, after padding, lies inside its frame;
- every `crops[].frame` and `ocr[].frame` is a kept frame index;
- frames, crops and rotated copies never number more than 20;
- the same decoded frames and settings give the same index.

**Tests.** The decode path runs on a short synthetic clip that the test builds with ffmpeg's `testsrc` and `drawtext`; the test is skipped when ffmpeg is not installed. No real footage is committed for tests.

**Out of scope.** Amazon Rekognition. Scene-cut detection. Audio.
