---
name: check-traceability
description: Check that every acceptance criterion in a Kiro spec's requirements.md is covered by its tasks.md or design.md. Use when a spec under .kiro/specs/ changed, or when asked whether every requirement has a task.
---

# Check spec traceability

Run from the repository root:

```bash
python3 scripts/kiro/traceability.py
```

It reads each `.kiro/specs/<name>/`. A criterion is a numbered item under a `### Requirement N` heading, giving the
id `N.k`. It counts as covered when `tasks.md` or `design.md` names it, for example `_Requirements: 1.2, 3.1_`.

## Steps

1. Run the command. Exit code 0 prints "every acceptance criterion is covered". Exit code 1 prints, on stderr, one line
   per spec: `<spec>: no task or property covers <ids>`.
2. Report each uncovered id with its spec name. Do not edit the specs.
3. The checker reads single ids and comma lists only. A range written as "2.1 to 2.4" is not read, so a spec that uses
   ranges reports gaps that its tasks may in fact cover. Say so when you see ids that sit inside a written range.
