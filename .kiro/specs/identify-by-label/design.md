# Design: Identify by label

## Overview

Code decides how sure the app is; the user can add one fact the camera missed. Two changes meet at the Researcher's `settle`: new basis items computed from the OCR table, and a back-edge at the confirm pause that reruns the Researcher with the user's typed model.

```
awaiting_product_confirm ──POST /identify {model_text}──▶ researching ──▶ awaiting_product_confirm
        ▲   validate (3 to 80 printable chars), state guard, demo refusal, cap of 3
        │   store UserIdentification v<n>, DetectionResult v<n+1> (typed candidate first)
        └── finish_segment(4) recomputes template_matches from the newest DetectionResult
```

## Components

| Module | Change | Requirements |
|---|---|---|
| `schemas/user_identification.schema.json`, `backend/contracts/` | new artifact `{model_text}`, generated model | 3.5 |
| `schemas/verified_product.schema.json` | basis enum gains `label_read_consistent`, `user_typed`; description lists the weights | 1.5, 4.1 |
| `agents/researcher/label.py` (new, pure) | `read_on_frames`, `contested`, `prepare` (clean the Detector's answer with the OCR table), `with_typed_candidate` | 1.1, 1.3, 2.1 to 2.4, 3.5, 3.7, 4.2 |
| `agents/researcher/rules.py` | `WEIGHTS`, `Offered.ocr` and `Offered.typed_index`, `basis_of`, the typed-model rule in `problems` | 1.1 to 1.4, 4.1, 4.3, 4.5 |
| `agents/researcher/run.py`, `gather.py` | read the OCR rows, call `label.prepare`, pass the rows to `Offered` | 1.2, 2.2, 2.3, 4.2 |
| `jobs/models.py`, `jobs/pipeline.py` | `Kind.USER_IDENTIFICATION`; `to_researching` also from `awaiting_product_confirm`; segment 4 = researcher, then rest at `awaiting_product_confirm` | 3.5, 3.6, 3.8 |
| `jobs/views.py` | `/identify` joins `PAUSE_ENDPOINTS`; handler `_identify` | 3.1 to 3.7 |
| `web/src/api/client.ts`, `useJob.ts`, `identify.ts`, `screens/ConfirmScreen.tsx`, `App.tsx` | form, validation mirror, `identify` action | 5.1 to 5.6 |

## Decisions

- **The typed candidate is part of the DetectionResult.** `VerifiedProduct.candidate_index` and `template_matches` index into the newest DetectionResult, and the confirm screen shows its candidates. A new version in which the typed candidate comes first keeps every index consistent and needs no second source of truth. The original version stays in the artifact history. The Researcher finds the typed candidate by its evidence line (`label.TYPED_EVIDENCE`), so a job restored from storage needs no extra field.
- **Rerun only the Researcher.** Segment 4 is `("researcher",)`, resting at `awaiting_product_confirm`. The Detector's frames, OCR and answer are the same; only the candidate list changed. `finish_segment` already recomputes `template_matches` for that target.
- **The state change happens in the endpoint.** `run_stage` ignores a job in a pause state, so the handler moves the job to `researching` inside the transaction, as `_confirm` does for `tearing_down`.
- **`ocr_agrees` of the typed identifier is computed in the Researcher, not in the endpoint.** The endpoint (a web request) would have to read the media index from storage. The Researcher already reads it, and the Detector's `settle` sets `ocr_agrees` from the OCR table the same way. The endpoint stores `false`.
- **Limit.** Pause endpoints are not rate limited by address (`jobs/throttles.py`), and `/inventory` caps versions per job. `/identify` does the same with `MAX_IDENTIFICATIONS = 3`, because each rerun is a live model call and a web search. shortcut: the cap is per job, not per address, so one client can still start many jobs; the job-creation limits cover that.
- **Brand and model for `label_read_consistent`.** Distinct frames are counted from the OCR rows of the media index (`frame`), so two crops of one frame count once. A brand match uses the same name list as the relevance gate (`Western Digital`, `WD`).
- **Contested identifiers.** The Detector's `settle` already writes `ocr_agrees` from the OCR table. The Researcher adds the second half of problem 5: it does not search, look up or credit what OCR contradicts. The Detector's own rules are not changed here (another owner).

## Weights after this change

| Item | Weight |
|---|---|
| `ocr_model_agree` | +0.5 |
| `lookup_validated` | +0.3 |
| `label_read_consistent` | +0.3 |
| `user_typed` | +0.3 |
| `visual_features_match` | +0.2 |
| `conflicting_identifier` | −0.4 |

A device with a clear label: 0.5 + 0.3 = 0.8, the one-candidate screen. A typed model that OCR also read: 0.5 + 0.3 = 0.8, and more with a consistent read.

## Correctness properties

1. **Range.** For every list of basis items, `confidence` lies in [0, 1] and a repeated item counts once. _Validates: 1.5, 4.1_
2. **Code owns the new items.** For every answer the model could write, `settle` ignores `label_read_consistent` and `user_typed` in the model's own list. _Validates: 1.2_
3. **Label read is monotone in the evidence.** Removing an OCR row never turns `label_read_consistent` from false into true; a single frame never earns it, however many rows it has. _Validates: 1.1_
4. **Contested means no credit.** For any identifier with `ocr_agrees: false` on a frame that has OCR text, `prepare` leaves no candidate model and no lookup identifier that depends on it; with an empty OCR table `prepare` returns its input unchanged. _Validates: 2.1 to 2.4_
5. **Typed text is bounded.** For every string, the endpoint accepts it only when its stripped form has 3 to 80 printable characters; every accepted text appears unchanged (stripped) in the stored artifact. _Validates: 3.2, 3.5_
6. **The typed candidate is unique and first.** For any sequence of answers, the DetectionResult has at most 3 candidates, exactly one typed candidate at index 0 and the Detector's candidates after it in their order. _Validates: 3.7_
7. **Typed alone is not enough.** Without an OCR read, `user_typed` alone gives 0.3, which is below 0.5, and with an OCR read it gives at least 0.8. _Validates: 4.2, 4.3_

## Limits

- The brand of the typed candidate is unknown (`null`): the user types one string. The search uses the whole string; the Researcher's model call may name the brand in `product`.
- OCR is run on the kept frames only. A label that no kept frame shows well cannot earn `label_read_consistent`; the typed path is the answer for it.
