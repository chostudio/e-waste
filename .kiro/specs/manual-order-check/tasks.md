# Tasks: Manual order check

- [ ] 1. Write `backend/agents/manual/checks.py` with `check_step_graph` and the three checks.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3, 4.1, 4.2_
- [ ] 2. Write the Hypothesis property tests, the example test and the counterexample test in `backend/agents/manual/tests/test_checks.py`.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3, 4.2, 4.4_
- [ ] 3. Call the check from the `Manual` validator in `backend/agents/manual/run.py`, and update the docstrings and `backend/README.md`.
  - _Requirements: 4.3, 4.4_
- [ ] 4. Run `cd backend && uv run pytest -q && uv run ruff check . && uv run ruff format --check . && uv run pyright`, and check that the demo job reaches `ready`.
  - _Requirements: 4.3, 4.4_
