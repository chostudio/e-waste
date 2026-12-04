# Tasks: Media

Branch `kiro/spec-media`. The stage was written before this spec (outside Kiro); label-aware-frames (PR #30) was its first Kiro spec. Test names carry the requirement ids (`__media_5_4`). Tasks 1 to 3 trace and test the code that exists; 4 to 7 are what the tracing found.

- [x] 1. Trace every criterion to code and to tests (`design.md`, "Traceability"). _Requirements: 1.1, 1.2, 1.3, 1.5, 2.1, 2.2, 2.3, 3.4, 3.5, 4.5, 5.5, 7.2, 9.1, 9.2, 9.3, 10.2_
- [x] 2. Property tests for what no test covered: buckets, sharpness, hashes, scaling, the 5 MB ceiling, the best rotation, regions and crops, the index's keys (`test_images.py`, `test_ocr_properties.py`, `test_regions.py`). _Requirements: 3.1, 3.2, 3.3, 4.1, 4.2, 4.3, 5.1, 5.2, 5.3, 5.4, 6.1, 6.2, 6.3, 6.4, 6.5_
- [x] 3. Stage tests for what a job leaves behind: unreadable and undecodable files, the temporary folder, the raw video's bytes (`test_failures.py`). _Requirements: 2.4, 10.1, 10.3, 11.1, 11.2_
- [x] 4. Length and size checks as pure functions with property tests: `run.duration_error` (one monotonic threshold, rounded to a tenth) and `run.megabytes`. _Requirements: 1.1, 1.2, 1.4_
  - Found: the size limit was rounded to the nearest whole megabyte (2.5 MB named "2 MB"). Fixed in `run.megabytes`; no test changed.
- [x] 5. The decode cap names the limit the user was told. _Requirements: 1.3_
  - Found: a clip that outran its header was refused as "longer than the 31-second limit". The stage now says 30; the test `test_a_header_that_understates_the_length...` changed its expected message because requirement 1.3 says 30 and the tolerance is not a limit.
- [x] 6. An ffmpeg timeout is a plain sentence. _Requirements: 2.5, 11.1_
  - Found: the exception text, with the command and the worker's temporary folder, reached the client. Fixed in `video._ffmpeg`.
- [x] 7. A video replaced after the upload check is refused before decoding (`test_failures.py`). _Requirements: 1.4_
- [ ] 8. Input requirement 8 (reuse stored frames and OCR rows by hash). Not built; no requirement text until it is.
- [ ] 9. Store images only after all are encoded, so a 5 MB failure leaves no frames. Not done: the job fails either way and the sweep deletes the prefix. _Requirements: 6.3_
- [x] 10. Criteria that label-aware-frames owns: the choice with label text and the order of planning. Specified and tested there (its properties 1 to 8, requirement 3.3), not repeated. _Requirements: 3.6, 5.6_
