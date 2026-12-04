# Contract workflow

The full text lives in the repository's own steering, which stays the source of truth. Read it before you change a
contract: `.kiro/steering/contracts.md` (stage order, eight invariants, confidence) and `.kiro/steering/testing.md`
(tests come from requirements; fix the code, not the test).

Rules that apply to every contract task:

- A schema in `schemas/` is edited first. `backend/contracts/` and `web/src/api/types.ts` are generated from it
  (`bash scripts/gen_contracts.sh`) and are never edited by hand.
- After any change to a schema, an example or a category template, run the `check-contracts` skill. A change is not done
  while it reports errors.
- Generated Pydantic models drop the schemas' `if`/`then` conditions, so the JSON Schema check is the stricter one.
- Examples live in `schemas/examples/<scenario>/<schema_name>.json`; the file stem names the schema it is checked against.
- A part id is the join key across PartsList, ScenePlan, the Blender object name and ModelManifest. Do not rename one in
  a single file.
- Stage order: Media worker, Detector, Researcher, (pause: user confirms product), Teardown, Safety gate, Ideator,
  (pause: user chooses build), Manual, Modeler, bpy worker. Each stage reads and writes exactly the artifacts listed in
  `.kiro/steering/contracts.md`.
- Report disagreements as a list of `file:path - what differs`. Do not fix baked example data without being asked: it
  changes recorded fixtures.
