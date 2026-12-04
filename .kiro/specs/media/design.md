# Design: Media

## Overview

The stage is a chain of small steps, most of them pure, so Hypothesis can test them without video or OCR. Only `video.py` calls ffmpeg and OpenCV, and only `ocr.py` calls RapidOCR. The frame choice by label text is in `.kiro/specs/label-aware-frames/design.md`; this document covers the rest.

```
storage ─▶ download (ETag, size cap) ─▶ duration_error ─▶ decode (4 fps, ≤ 32 s read) ─▶ sha256, delete worker copy
   ─▶ sharpness + dhash per frame ─▶ select_frames (label-aware-frames) ─▶ read_upright per kept frame
   ─▶ label_regions ─▶ plan_crops ─▶ build_index ─▶ fit_long_edge + jpeg ─▶ storage (frames, crops, index)
```

## Components

| Module | Role | Requirements |
|---|---|---|
| `agents/media/run.py` | `run`, `process`, `duration_error`, `megabytes`, `store_recorded`; maps failures to client sentences, and any exception that is not a `ValueError` to one fixed sentence | 1.1 to 1.4, 5.5, 6.1 to 6.3, 9.1 to 9.3, 10.1 to 10.3, 11.1, 11.2 |
| `agents/media/video.py` | ffmpeg (`_ffmpeg`, `duration_seconds`, `decode`, `ordered_frames`), `sharpness`, `dhash`, `rotate`, `fit_long_edge`, `jpeg` | 1.3, 1.5, 2.1 to 2.5, 3.1, 3.3, 6.1 to 6.3 |
| `agents/media/selection.py` | `bucket_of`, `near_duplicate`, `select_frames` | 3.2, 3.4, 3.5 (3.6 by label-aware-frames) |
| `agents/media/ocr.py` | `rapid_ocr`, `read_upright` | 4.1, 4.2, 4.5 |
| `agents/media/geometry.py` | `unrotate_box`, `group_boxes`, `bounding`, `pad_and_clip` (pure) | 4.2, 5.1, 5.3 |
| `agents/media/index.py` | `label_regions`, `plan_crops`, `build_index`, keys (pure) | 4.3, 4.4, 5.2, 5.4, 6.4, 6.5, 7.1, 7.2 |
| `agents/media/labels.py` | label score, candidates, second read | label-aware-frames |

## Decisions

- **Two limits, one tolerance.** A phone clip stopped at "0:30" measures 30.0x seconds, so the duration check refuses above 31.0 s (`duration_error`). The header is only a claim, so `decode` also caps what it reads: `-t` 32 s and at most 125 frames. `decode` counts the tolerance inside its own limit (it is called with 31), so its message would say 31; the stage catches `video.TooLong` and says 30, the number the user was told.
- **Size in megabytes is cut down, not rounded.** `megabytes` floors to a tenth. Rounding to the nearest whole megabyte named 2 MB as the limit of 2.5 MB, and 2 MB for 1.5 MB. The default limit is 300 MB, so the production message is unchanged.
- **ffmpeg failures become sentences in one place.** `video._ffmpeg` is the only call to `subprocess.run`. A `TimeoutExpired` carries the command and the worker's temporary folder; the orchestrator stores `str(exception)` for the client, so the exception is replaced there.
- **Failures raise `ValueError`s.** `MediaError` (stage) and `VideoError` (video) both derive from it. The orchestrator stores the message; that is all it needs (`jobs/pipeline.py`, `_failure_text`).
- **Everything is stored last.** Images are encoded and stored after the index is built, so a failure in decoding, OCR or planning leaves the video alone in the prefix (11.2). An image that cannot fit under 5 MB, found while storing, can leave earlier images; the job fails and the 24-hour sweep deletes the prefix.
- **Rows come from kept frames.** `build_index` raises when an OCR row or a crop names a frame that was not kept, so the Detector never reads a row for a frame it was not shown.
- **Crops come from the decoded frame.** The overview is scaled to 1280 px; a crop is cut before any scaling, so small print keeps its pixels up to 2576 px.
- **Reuse by hash (input requirement 8) is not built.** The stage decodes again for every job.
- **Demo and replay.** `store_recorded` copies files; the demo job stores no media of a user's.

## Correctness properties

Properties 1 to 12 are Hypothesis tests; 13 and 14 are stage tests on a synthetic clip.

1. **One threshold.** `duration_error(s)` is not None exactly when `s` is over 31.0, and a longer clip never passes where a shorter one was refused. _Validates: Requirements 1.1, 1.2_
2. **The length is rounded to a tenth.** The number in the message is within 0.05 of the real duration and is over 30. _Validates: Requirements 1.1_
3. **The size never overstates the limit.** For every limit of 0.1 MB or more, the megabytes shown are at most the limit and within 0.1 MB of it. _Validates: Requirements 1.4_
4. **Eight buckets.** `bucket_of` is non-decreasing, stays in 0..7, and from 8 frames on every bucket is non-empty and the sizes differ by at most 1. _Validates: Requirements 3.2_
5. **Blur never sharpens.** A Gaussian-blurred copy has a sharpness no higher than the original, and a flat frame scores 0. _Validates: Requirements 3.1_
6. **The hash is a 64-bit view.** It is under 2^64 and a uniformly brighter copy is a near-duplicate of the original. _Validates: Requirements 3.3_
7. **Best rotation.** For every confidences drawn for the four turns, `read_upright` returns the turn with the highest mean (the smaller on a tie; 0 when nothing was read), its boxes unchanged in number and inside the frame. _Validates: Requirements 4.1, 4.2_
8. **Regions.** For random frames and boxes, `label_regions` returns at most 4 regions, with falling character counts, each with text, inside its frame, and holding a box it was merged from. _Validates: Requirements 5.1, 5.2, 5.3_
9. **Crops.** A region with fewer than 12 characters has exactly one turned copy of its box, a region with more has none, and frames plus crops are at most 20. _Validates: Requirements 5.4, 6.4_
10. **The index names each image once.** Keys are unique and relative, every crop box lies inside its frame, every OCR row names a listed frame. _Validates: Requirements 4.3, 5.3, 6.5_
11. **Scaling.** `fit_long_edge` never enlarges, never gives a long edge over the limit, keeps the aspect to one pixel and never returns an empty image. _Validates: Requirements 6.1, 6.2_
12. **The size ceiling.** An all-noise image of the largest sizes a crop can have encodes under 5 MB. _Validates: Requirements 6.3_
13. **Same input, same index.** Equal inputs give an equal index whatever order the OCR boxes come in (a Hypothesis test, `test_index.py`) and for a second run of the same clip. _Validates: Requirements 4.4, 7.1_
14. **Failures leave a clean prefix.** Whether the video was unreadable, undecodable or fine, the temporary folder is gone, the message names no path, and only the keys the index lists (plus the video) exist. _Validates: Requirements 10.1, 10.3, 11.1, 11.2_

## Traceability

Test files are in `backend/agents/media/tests/`. Old test names cite the input's numbers (`__media_3`); they are listed by the requirement they prove.

| Req | Code | Tests |
|---|---|---|
| 1.1, 1.2 | `run.duration_error` | `test_limits` (P1, P2); `test_run` "well over 30 seconds", "a hair over", "31 and a half" |
| 1.3 | `video.decode`, `run.process` (`TooLong`) | `test_decode` "runs past the limit", "exactly the limit"; `test_run` "header that understates" |
| 1.4 | `run.megabytes`, `storage.download` | `test_limits` (P3); `test_run` "over the size limit"; `test_failures` "replaced after the upload check" |
| 1.5 | `video.duration_seconds` | `test_decode` "not a video"; `test_failures` "not a video" |
| 2.1, 2.2 | `video.decode`, `FFMPEG_FILTER` | `test_decode` "four frames a second", "1920 pixels wide", "filmed sideways" |
| 2.3 | `video.ordered_frames` | `test_decode` "ordered by number" |
| 2.4 | `video.decode` | `test_failures` "cannot be decoded" |
| 2.5 | `video._ffmpeg` | `test_limits` "timeout is a plain sentence", "without stdin and with a time limit" |
| 3.1, 3.3 | `video.sharpness`, `video.dhash` | `test_images` (P5, P6) |
| 3.2 | `selection.bucket_of` | `test_images` (P4) |
| 3.4, 3.5 | `selection.select_frames` | `test_selection` (all four) |
| 3.6 | `selection`, `labels` | `.kiro/specs/label-aware-frames/` tests |
| 4.1, 4.2 | `ocr.read_upright`, `geometry.unrotate_box` | `test_ocr`, `test_ocr_properties` (P7), `test_geometry` "maps back onto the same pixels" |
| 4.3 | `index.build_index` | `test_index` "comes from a kept frame", "refuses ocr rows"; `test_regions` (P10) |
| 4.4 | `index.build_index` | `test_index` "same frames and settings" (P13) |
| 4.5 | `ocr.rapid_ocr` | `test_ocr` "rapidocr reads an upside-down label"; `test_run` "text in the video reaches the OCR table" |
| 5.1, 5.2 | `geometry.group_boxes`, `index.label_regions` | `test_geometry` "overlap or touch", "lines of one label"; `test_index` "at most four regions"; `test_regions` (P8) |
| 5.3 | `geometry.pad_and_clip` | `test_geometry` (padding tests); `test_regions` (P8, P10) |
| 5.4 | `index.plan_crops` | `test_index` "little text"; `test_regions` (P9) |
| 5.5 | `run.process` | `test_run` "becomes overview frames, label crops and an index" |
| 5.6 | `run.process` | label-aware-frames 3.3 tests |
| 6.1, 6.2 | `video.fit_long_edge` | `test_images` (P11); `test_run` "becomes overview frames" |
| 6.3 | `video.jpeg` | `test_images` (P12) |
| 6.4 | `index.build_index`, `plan_crops` | `test_index` "never number more than 20", "image budget" |
| 6.5 | `index.crop_key`, `frame_key` | `test_regions` (P10); `test_failures` "stored nowhere but its own key" |
| 7.1 | `index.build_index` | `test_index` (P13); `test_run` "same video gives the same index" |
| 7.2 | `index.build_index` | `test_run` "becomes overview frames" |
| 9.1 to 9.3 | `run.store_recorded` | `test_run` "demo job without recorded media", "stores the recorded index and images unchanged" |
| 10.1 | `run.process` | `test_failures` "stored nowhere but its own key" |
| 10.2 | `run.process` | `test_run` "raw video is gone before OCR starts" |
| 10.3 | `run.run` (`TemporaryDirectory`) | `test_failures` "working folder is gone" |
| 11.1, 11.2 | `run.process`, `video` | `test_failures` (P14); `test_run` "without a video" |

## Defects the new tests found

- A video larger than a non-whole megabyte limit was refused with the limit rounded to the nearest whole megabyte (2.5 MB named "2 MB"). Fixed in `run.megabytes`.
- A clip that outran its header was refused as "longer than the 31-second limit". Fixed: the stage says 30.
- An ffmpeg timeout reached the client as `Command '[...]' timed out after 300 seconds`, with the command and the worker's temporary folder. Fixed in `video._ffmpeg`.

## Limits

- No real OCR runs in the property tests; the engine is a fake. One test reads real text with RapidOCR when the package is installed.
- Property 12 covers noise at the largest crop sizes, not every possible image; a decoded portrait frame can be 1920 x 3413 before it is cut and scaled.
- The stage trusts the container's duration for the first check; the decode cap is the backstop.
