# Requirements: Media

Sources: `docs/kiro-inputs/media.md` (the hand-written input of this spec; its requirement numbers are kept, so the older test names `..._media_3` still point here), `docs/architecture.md` ("Media worker", "OCR pass"). The frame choice by label text is specified in `.kiro/specs/label-aware-frames/` and is not repeated here: where a criterion below says "as in label-aware-frames", that spec holds the text and its tests.

## Introduction

The media stage turns the uploaded video into what the Detector reads: overview frames, label crops and an OCR table, written under the job's storage prefix with one index file, `media_index.json`. It calls no model. ffmpeg decodes, OpenCV scores sharpness, RapidOCR reads text, all on CPU. The index is an internal file of this stage and the Detector, not an Artifact and not a contract in `schemas/`.

Terms. A *decoded frame* is one image of the 4 frames a second sequence, numbered from 0. A *kept frame* is a decoded frame chosen for the index. A *box* is `(x, y, w, h)` in pixels of the upright decoded frame. A *region* is the union of text boxes that overlap or touch. A *crop* is a region cut from its decoded frame, with padding. The *limit* is 30 seconds; the *tolerance* is 1 second.

Not built: input requirement 8 (reuse stored frames and OCR rows when the video hash was processed before). The stage always decodes and reads again. It is left out of this spec on purpose: a requirement with no code and no test would be a claim, not a requirement.

### Requirement 1: Duration and size limits

**User story:** As the operator, I want a clip that is too long or too big refused early, with a reason the user can act on, so that one upload cannot hold a worker.

#### Acceptance criteria

1. WHEN the container's duration is more than 31.0 seconds (the limit plus the tolerance), THE stage SHALL stop and fail the job with "The video is X.X seconds long; the limit is 30 seconds. Record a shorter clip.", X.X being the duration rounded to a tenth, and SHALL store nothing but the video.
2. WHEN the duration is 31.0 seconds or less, THE stage SHALL go on: a clip stopped at "0:30" measures a hair over 30 seconds on a phone.
3. THE container's duration is a claim. THE stage SHALL decode at most 32 seconds of input and WHEN more than 125 frames come out, SHALL fail the job with "The video is longer than the 30-second limit. Record a shorter clip.".
4. WHEN the stored video is larger than `UPLOAD_MAX_BYTES` or its ETag is not the one `/uploaded` checked, THE stage SHALL refuse it before decoding. The message SHALL name the limit in megabytes cut down to a tenth, so a refused file is always over the figure shown.
5. WHEN no duration can be read from the file, THE stage SHALL fail the job with "The video could not be read. Record it again with the phone's camera app.".

### Requirement 2: Decoding

**User story:** As a user who filmed the device with a phone, I want the frames upright and in order.

#### Acceptance criteria

1. THE stage SHALL decode with `ffmpeg -i <in> -vf "fps=4,scale='min(1920,iw)':-2" -q:v 2 f_%03d.jpg`, so the frames come at 4 a second and at most 1920 pixels wide.
2. THE stage SHALL leave ffmpeg's automatic rotation on, so a video filmed sideways comes out upright.
3. THE stage SHALL order the decoded frames by their number, not by their name.
4. WHEN ffmpeg fails or writes no frame, THE stage SHALL fail the job with "The video could not be decoded. Record it again with the phone's camera app.".
5. THE stage SHALL run ffmpeg without standard input and with a 300-second time limit. WHEN the limit is hit, THE stage SHALL fail the job with "The video took too long to process. Record a shorter clip.", a sentence that names no command and no path.

### Requirement 3: Sharpness and the frame buckets

**User story:** As the Detector, I want sharp views spread over the clip, with the next-sharpest frames listed in case I need another look.

#### Acceptance criteria

1. THE sharpness of a frame SHALL be the variance of the Laplacian of its grey image, rounded to 3 decimals.
2. THE stage SHALL split the decoded frames into 8 time buckets: frame `i` of `n` is in bucket `i * 8 // n`.
3. TWO frames SHALL be near-duplicates when their 64-bit difference hashes (a 9x8 grey thumbnail, each bit "brighter than the pixel to the right") differ in at most 5 bits.
4. WHEN no frame has label text, THE stage SHALL keep for each bucket its sharpest frame that is not a near-duplicate of a frame already kept, an equal sharpness going to the earlier frame; a clip with fewer than 8 decoded frames keeps them all.
5. THE index SHALL list, for each of the 8 buckets, the decoded frames that were not kept, sharpest first (`ranked`).
6. WHEN frames have label text, THE choice of kept frames SHALL be the one of label-aware-frames 2.1 to 2.7.

### Requirement 4: The OCR table

**User story:** As the Detector, I want the text of each kept frame with its place, whichever way the phone was held.

#### Acceptance criteria

1. THE stage SHALL read each kept frame at 0, 90, 180 and 270 degrees and keep the rotation with the highest mean confidence, a tie going to the smaller turn; a frame with no text anywhere gives no rows.
2. THE stage SHALL write each text box in the coordinates of the upright frame, inside the frame.
3. THE `ocr` rows SHALL come from kept frames only, and every row's `frame` SHALL be an index in `frames`. WHEN a candidate frame that was not kept was read, its rows are not stored (as in label-aware-frames 4.2).
4. THE rows SHALL be in reading order (frame, top to bottom, left to right) with the confidence rounded to 4 decimals, whatever order the engine returned the boxes in.
5. THE engine SHALL be RapidOCR on onnxruntime, on CPU, with the models its package ships; it downloads nothing.

### Requirement 5: Label crops

**User story:** As the Detector, I want the small print of a label as its own image, large enough to read.

#### Acceptance criteria

1. THE stage SHALL merge the text boxes of a frame that overlap, touch, or lie closer than half the smaller box's height into one region; a region with no recognised character SHALL be dropped.
2. THE stage SHALL keep at most 4 regions, those with the most recognised characters (spaces not counted), a tie going to the earlier frame and then the higher, more left box.
3. THE stage SHALL pad each region by 15% of its width and height on each side and clip it to the frame, so every crop box lies inside its frame and is at least 1 pixel wide and high.
4. WHEN a region has fewer than 12 recognised characters, THE stage SHALL also store a copy of its crop turned by 180 degrees, with the same box and frame.
5. THE stage SHALL cut each crop from the decoded frame, not from the 1280 px overview, and the turned copy SHALL be that crop rotated by 180 degrees.
6. THE regions SHALL be planned after the second read of the best region, as in label-aware-frames 3.3.

### Requirement 6: Stored images

**User story:** As the model request, I want few images, each small enough to send.

#### Acceptance criteria

1. THE stage SHALL store each kept frame as a JPEG with its long edge at most 1280 pixels, never enlarged.
2. THE stage SHALL store each crop with its long edge at most 2576 pixels, at the decoded resolution when smaller.
3. EVERY stored image SHALL be under 5,000,000 bytes: the JPEG quality starts at 90 and falls in steps of 10 to 20; WHEN no step fits, THE stage SHALL fail the job with a message.
4. FRAMES, crops and turned copies together SHALL number at most 20, the most image blocks of one request; `build_index` SHALL refuse more.
5. EVERY `key` in `frames` and `crops` SHALL be unique, relative to the job prefix, and name an object the stage stored.

### Requirement 7: The index

**User story:** As the Detector and the fixture key, I want an index that is the same for the same video.

#### Acceptance criteria

1. THE same video and the same settings SHALL give the same index, byte for byte, whatever order the OCR engine returns its boxes in.
2. THE index SHALL hold `video_sha256` (of the stored bytes), `ffmpeg_filter` (the filter string used), `decoded_frames`, `frames[]` (`index`, `t_seconds`, `bucket`, `sharpness`, `key`), `ranked[]`, `crops[]` (`frame`, `box`, `rotated_180`, `key`) and `ocr[]` (`frame`, `box`, `text`, `confidence`).

### Requirement 9: Replay jobs

**User story:** As the demo, I want the recorded index and images, so that its fixture keys do not drift with an ffmpeg or OCR version.

#### Acceptance criteria

1. IN a replay job, THE stage SHALL run neither ffmpeg nor OCR.
2. THE stage SHALL store every file of `fixtures/demo/media/` under the job's `media/` prefix, unchanged; a user's frames are never stored there.
3. WHEN that folder does not exist, THE stage SHALL store nothing and return normally.

### Requirement 10: The raw video

**User story:** As a user, I want my video kept no longer than the job needs.

#### Acceptance criteria

1. THE stage SHALL NOT copy the raw video anywhere outside its own storage key; no object under the job prefix other than that key holds its bytes. The orchestrator deletes the key after 24 hours.
2. THE worker's copy SHALL be deleted before OCR starts, so a worker killed during OCR leaves none.
3. THE worker's temporary folder SHALL be gone when the stage ends, by success or by failure.

### Requirement 11: Failures

**User story:** As a user whose clip failed, I want one sentence that tells me what to do, and no half-written job.

#### Acceptance criteria

1. EVERY failure of this stage on a user's video SHALL raise a `ValueError` whose message is a plain sentence for the client: no command line, no path, no ffmpeg output, no frame file name. Any other exception that the stage raises on a user's video (an OSError, say) SHALL reach the client as one fixed plain sentence, with the real cause in the log only; the time limit is worded by the orchestrator.
2. WHEN the stage fails before it stores images, THE job prefix SHALL hold nothing but the video.
