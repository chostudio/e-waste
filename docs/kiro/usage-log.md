# Kiro usage log

One line per agent turn that changed files is appended by the `usage-log` hook (`scripts/kiro/usage-log.sh`). Entries below are written by hand where a run is worth a sentence for the Kiroween write-up.

## 2026-12-03: Researcher stage, spec first (Kiro Crew)

- Spec: `.kiro/specs/researcher/` (requirements in EARS, 11 requirements and 42 criteria; design with 7 correctness properties; tasks). `scripts/kiro/traceability.py`: every criterion covered.
- Built: `backend/agents/researcher/`, `backend/agents/tools/{ssrf,htmltext,web}.py`. `researcher` left `DEFAULT_STANDINS`; the demo job still reaches `ready` (`jobs/tests/test_replay.py`).
- Property tests: confidence range and "the model cannot set it", the budget caps, every blocked address range, grounding (an invented source, URL or pointer is always a problem), no frame means only `unclear`.
- A catch worth telling: the first live answer (Nova, no frames in the demo) described "frames 3, 4 and 6" and scored all four visual features `match`. The model had never been shown a frame. That became requirement 8.1 and a rule in `rules.problems`; the next run scored all four `unclear` and the confidence came out 0.5.
- A second catch: DuckDuckGo's lite page answered 200 once and 202 (a challenge) for the next three searches from one address. The search tool now falls back to Bing's results page; the limit is documented in `backend/README.md`.
- Hypothesis found no counterexample in the new properties. Three early test failures came from my own expectations (a duplicate source id in a property, a mis-built feature list, a ranking tie). Two were fixed in the test. The ranking tie was a code change: a maker's own site now outranks a shop that names the model.
- Live model calls: 3 runs on Amazon Nova 2 Lite, about $0.21. Claude was refused by Bedrock for this account (use case form not sent).
