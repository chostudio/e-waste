# Tasks: Researcher

Each task names the requirements it covers. All are done on branch `feat/researcher-stage`; the test names carry the requirement ids (`__researcher_2_1`).

- [x] 1. Guarded fetch (`agents/tools/ssrf.py`): scheme and port allow-list, public-address check on every resolved address, connection pinned to the checked address, redirect re-check, size and time limits. Property test over the blocked ranges. _Requirements: 5.1, 5.2, 5.3, 5.4_
- [x] 2. HTML to text (`agents/tools/htmltext.py`). _Requirements: 1.1_
- [x] 3. Tools (`agents/tools/web.py`): `search` (DuckDuckGo, then Bing; Brave by setting; 7-day cache), `fetch_page`, `fetch_image`, `fcc_lookup`, `upc_lookup`; replay from `fixtures/tools/<tool>/`; records only under `llm.recording()`; errors as records; iFixit refused. _Requirements: 5.5, 6.1, 6.2, 6.5, 9.1, 9.2, 10.1, 11.1, 11.2, 11.3_
- [x] 4. The plan (`agents/researcher/plan.py`): queries, page and image ranking, `Budget`. Property tests for the caps. _Requirements: 1.1, 2.1, 2.2, 2.3, 2.4_
- [x] 5. Evidence gathering (`gather.py`, `evidence.py`): source ids, image pointers, stored copies of images, lookups and their sources. _Requirements: 1.1, 2.4, 7.2, 9.1, 9.2, 9.3_
- [x] 6. The request (`request.py`) and the prompt (`prompt.md`): outside content by identity, web content marked untrusted. _Requirements: 1.2, 6.3, 7.4_
- [x] 7. Rules and settling (`rules.py`): feature set, match conditions, hint, grounding, no-frame rule, confidence basis and value computed in code. Property tests for the confidence range and for what the model cannot set. _Requirements: 1.3, 1.4, 1.5, 3.1, 3.2, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 7.1, 7.3, 8.1, 8.2_
- [x] 8. The stage (`run.py`) and its wiring: `Verification` validator with the repair retry, `STAGE_STANDINS` default without `researcher`, a missing media index sends no frames. _Requirements: 6.4, 10.2, 10.3_
- [x] 9. Demo job: tool records from one live run, seeded fixture for the demo request, the example `verified_product.json` rewritten to match them (its `product` block unchanged). _Requirements: 6.1, 6.4_
- [x] 10. Live check on the demo's DetectionResult (`scripts/gates/researcher_live_check.py`), raw output in `docs/research/researcher-live-2026-12-03/`. Claude was refused by Bedrock for this account, so the run used Amazon Nova 2 Lite. _Requirements: 1.1, 1.2, 4.1_
- [x] 11. Docs: `backend/README.md` (stage, tools, search limit, settings), `docs/kiro/usage-log.md`. _Requirements: 11.2_
- [x] 12. Relevance gate requires the model token when the model is readable; sign-in, dictionary and disambiguation pages are never fetched. Found by the five-device live run (0 of 5 verified: brand home pages and junk). `plan.relevant`; tests `__researcher_1_6`. _Requirements: 1.6, 1.7_
- [x] 13. `plan.pick_pages` judges a URL by its first result (as `gather` already keeps it); the quoted-model search is skipped whenever the web tools replay (`web.replaying`), also when only `LLM_PROVIDER` is `replay`. Found in the PR review (Hypothesis seed 5). _Requirements: 1.7, 1.8_
