# Tasks: Label-aware frames

Branch `kiro/label-frames`. The test names carry the requirement ids (`__label_2_1`).

- [ ] 1. Pure helpers (`agents/media/labels.py`): `label_score`, `candidate_limit`, `candidate_frames`, `add_new_boxes`; `video.enlarge`. Property tests 9 to 12. _Requirements: 1.1 to 1.3, 3.1, 3.2_
- [ ] 2. Selection (`selection.py`): `label_scores`, `Selection.labelled`, fill by bucket around the label frames. Property tests 1 to 8, plus unit cases. _Requirements: 2.1 to 2.7_
- [ ] 3. Wiring (`run.py`): score candidates, reuse their OCR for kept frames, second read of the best region, plan crops after it. Stage tests with a fake OCR engine. _Requirements: 1.4, 3.1 to 3.4, 4.1 to 4.4_
- [ ] 4. Measure on the three local test videos (label frames and readable tokens, before and after); numbers go in the PR body, no frames are committed. _Requirements: 2.1, 3.1_
- [ ] 5. Docs: `docs/architecture.md` rows "Media worker" and "OCR pass".
- [ ] 6. Checks: ruff check, ruff format --check, pyright, full pytest on the build box, the demo chain test.
