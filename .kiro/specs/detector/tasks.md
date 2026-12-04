# Tasks: Detector

The code was written before this spec (`docs/kiro-inputs/detector.md`); the spec traces each requirement to code and tests. The test names carry the requirement ids (`__detector_2_1`). Branch `kiro/spec-detector`.

- [x] 1. The request (`request.py`): frames, label regions with turned copies, naming lines, image identity, OCR table. Example and property tests. _Requirements: 1.3, 6.1, 6.2, 6.3, 6.5, 6.6_
- [x] 2. The one-crop-per-copy guard in `request.crops`, found by the image-bound property. _Requirements: 6.3_
- [x] 3. The rules (`rules.py`): `problems` for the model, the category and the refilm hint. Example and property tests. _Requirements: 2.1, 3.1, 3.2, 5.1, 5.2_
- [x] 4. Settling (`rules.settle`): OCR agreement in both directions, `frames_used`, null fields left out, input not changed. Example and property tests. _Requirements: 1.6, 2.2, 4.1, 4.2, 4.3, 4.4, 7.1, 7.2_
- [x] 5. The FCC ID shape (`rules.fcc_id_shaped`, retyping in `settle`) and its tests, including the SureStore case of the eval. _Requirements: 8.1, 8.2, 8.3, 8.4_
- [x] 6. The stage (`run.py`): `Detection` validator with the repair retry, replay of the demo job, `MediaNotReady`, validation against the JSON Schema. _Requirements: 1.1, 1.2, 1.4, 1.5_
- [x] 7. The prompt (`prompt.md`): copy exactly, `?`, no inference, nothing extracted. Tested by its text. _Requirements: 2.3, 5.3_
- [x] 8. Images as base64, none over 5 MiB (`llm/providers.py`), tested through the Detector's request. _Requirements: 6.4_
- [x] 12. Cited positions become frame numbers (`rules.renumber`, `settle(known_frames=)`). _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5_
- [ ] 9. Rerun with the Researcher's hint, the next-sharpest frames and rotated crops (spec input requirement 6). Not built; see "Out of scope" in `requirements.md`.
- [ ] 10. Check cited frame numbers against the frames sent (design, "Decisions and limits").
- [ ] 11. The 10-device evaluation (top-3 at least 8 of 10) as a live check with the stage's current prompt.
