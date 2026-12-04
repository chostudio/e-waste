# Design: Label-aware frames

## Overview

Sharpness picks frames that are in focus, not frames that show the label. The stage now reads the text of a bounded set of sharp candidates, scores each by its readable tokens, keeps up to 3 label frames, and fills the other slots by time bucket. Selection stays a pure function of numbers, so Hypothesis can test it without video or OCR.

```
decode (4 fps) ─▶ sharpness + dhash per frame            (as before, one frame in memory at a time)
      │
      ├─▶ candidates = LABEL_CANDIDATES sharpest frames  ─▶ read_upright ─▶ label_score per frame
      │
      ├─▶ select_frames(sharpness, hashes, label_scores) ─▶ kept (≤ 8, time order), labelled (≤ 3)
      │
      ├─▶ OCR rows for kept frames (reuse candidate reads; read the fill frames that were not candidates)
      ├─▶ best label region ─▶ crop ─▶ 2x ─▶ read_upright ─▶ add boxes not read yet (frame coordinates)
      └─▶ label_regions ─▶ plan_crops ─▶ build_index        (unchanged from here on)
```

## Components

| Module | Change | Requirements |
|---|---|---|
| `agents/media/labels.py` (new, pure) | `label_score`, `candidate_limit`, `candidate_frames`, `add_new_boxes` | 1.1 to 1.3, 3.1, 3.2 |
| `agents/media/selection.py` | `select_frames` takes optional `label_scores`; `Selection.labelled`; kept frames are no longer one per bucket | 2.1 to 2.7 |
| `agents/media/video.py` | `enlarge(image, factor)` | 3.1 |
| `agents/media/run.py` | score the candidates, pass the scores, second read of the best region before the crops are planned | 1.4, 3.1 to 3.4, 4.1 to 4.4 |
| `agents/media/index.py` | none: `frames`, `ranked`, `ocr` and `crops` keep their shape | 4.1 |
| `docs/architecture.md` | the "Media worker" and "OCR pass" rows | all |

## Decisions

- **Score by tokens, not characters.** `label_region` already ranks regions by characters, which a long run of noise can win. Distinct readable tokens (3 or more letters or digits at confidence 0.8 or more) reward real words and part numbers and ignore a run of low-confidence junk. Distinct, so a label that repeats one word does not outrank a label with a model number.
- **A bounded candidate set.** OCR at four rotations is the cost: about 4 reads per frame. 24 candidates is 20% of a 30-second clip's 120 frames, always the sharpest ones, so the cost is a fixed multiple of today's 8 frames (at most 24 + 5 reads of 4 rotations, against 8). `MEDIA_LABEL_CANDIDATES` changes it without a code change; 0 gives the old behaviour.
- **Label frames avoid near-duplicates.** Adjacent frames of one label view have nearly the same hash, so taking the 3 best scores blindly would give 3 copies of one view. The existing hash and threshold apply to label frames and fill frames alike, so 3 label frames are 3 different views (a close-up and a wide shot of the same label count as different).
- **Fill skips the buckets that hold a label frame.** The time spread stays: 8 slots, label frames take at most 3, the empty buckets take the rest. Label frames can share a bucket (a label seen for 2 seconds is one bucket), and then there are more empty buckets than slots. The fill frames that are least sharp give way, the later one first on a tie, so the stage never drops the end of the clip just for being last. A measured clip showed why: 3 label frames in one bucket and a drop in bucket order would have lost two of the eight buckets.
- **Sorted by time.** `kept` is in frame order, which is also the order of `frames` in the index, so the Detector still reads the video in time order.
- **`ranked` lists what is left in each bucket.** It already meant the other frames of a bucket, sharpest first. A bucket may now hold 2 kept frames, so it lists the rest.
- **The second read adds, it does not replace.** The first read's boxes stay; the enlarged read adds the boxes whose text is new. The merge is idempotent and never removes a row, so the OCR table only grows. Boxes map back by dividing by 2 and adding the crop's offset, rounded outward, clipped to the frame.
- **Candidates' OCR is not stored.** Only kept frames have rows, so the index contract (`ocr` from kept frames) and the 20-image budget hold. The Detector sees more label frames, not more rows.
- **Deterministic.** No randomness and no clock: sorts carry the frame index as the last key, and the set of candidates is a function of sharpness alone.
- **Demo and replay.** `store_recorded` is untouched.

## Correctness properties

Properties 1 to 8 are over `select_frames` for random sharpness, hash and score lists; 9 to 12 are over the helpers.

1. **Bounded.** The kept frames number at most 8 and at most the decoded frames. _Validates: 2.4_
2. **Sorted and distinct.** The kept indices are strictly increasing and inside the clip. _Validates: 2.4_
3. **The best label frame is kept.** WHEN a clip of 8 frames or more has any frame with a score above 0, the frame with the highest score (then the sharper, then the earlier) is kept. _Validates: 2.1_
4. **Label frames are few, ordered and distinct views.** `labelled` holds at most 3 kept frames, each with a score above 0, in falling score, and no two are near-duplicates. _Validates: 2.2_
5. **Same input, same output.** Calling twice gives equal selections; a permutation of the order in which scores were inserted gives the same selection. _Validates: 2.7_
6. **Zero scores are today.** With every score 0, an empty score map, or `None`, the selection equals the one `select_frames(sharpness, hashes)` gave before this feature (checked against the buckets rule). _Validates: 2.5, 1.3_
7. **No near-duplicates.** From 8 decoded frames on, no two kept frames are near-duplicates. _Validates: 2.4_
8. **Time still spreads.** Every kept frame that is not a label frame is the only fill frame of its bucket, and its bucket holds no label frame; the number of fill frames is at most 8 minus the label frames. _Validates: 2.3_
9. **The score is a set count.** `label_score` is unchanged by permuting or repeating boxes, does not rise when a box is lowered under 0.8 confidence, and never exceeds the number of boxes times the tokens they hold. _Validates: 1.2_
10. **Candidates are the sharpest.** `candidate_frames` returns `min(limit, count)` distinct indices in order, and no frame outside them is sharper than the least sharp inside (an equal one is later). _Validates: 1.1_
11. **The merge only adds.** `add_new_boxes` keeps every existing box in place, is idempotent, adds no box whose text is already there, and every added box lies inside the frame. _Validates: 3.1, 3.2_
12. **The limit parses safely.** `candidate_limit` returns 24 for a missing or unparseable value, and a value from 0 to 120 for a whole number in range. _Validates: 1.3_

Tests also run the stage on a synthetic clip with a fake OCR engine (requirements 1.4, 3.1 to 3.4, 4.1 to 4.3).

## Limits

- The label score trusts the OCR confidence: a confident misread counts. Detector and Researcher checks against the OCR table still apply to what is read.
- OCR time grows with the candidate count. A phone clip is 30 s at most, so the stage reads at most 29 frames.
- A label seen only on a frame outside the 24 sharpest is not found. The old behaviour had the same blind spot for 112 of 120 frames.
