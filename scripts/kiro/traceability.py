"""Spec traceability check for .kiro/specs/<name>/.

Every acceptance criterion in requirements.md ("### Requirement N" headings with numbered criteria,
giving ids N.k) should be referenced from tasks.md or design.md, for example "_Requirements: 1.2, 3.1_"
or "Validates: Requirements 1.2" or "Validates: 1.2". A range "2.1 to 2.4" covers every criterion of
that requirement from 2.1 through 2.4. Prints the uncovered ids to stderr and exits 1 so the Kiro agent sees
them; exits 0 when every criterion is covered or a spec has no tasks yet.
"""

import re
import sys
from pathlib import Path

SPECS = Path(".kiro/specs")
REQ_HEADING = re.compile(r"^#{2,4}\s*Requirement\s+(\d+)\b", re.IGNORECASE)
SECTION_HEADING = re.compile(r"^#{1,3}\s+\S")
CRITERION = re.compile(r"^\s*(\d+)\.\s+\S")
REFERENCE = re.compile(r"(?:Requirements?|Validates)\s*:?\s*\**\s*((?:\d+\.\d+(?:\s+to\s+\d+\.\d+)?[,\s]*)+)", re.IGNORECASE)
RANGE = re.compile(r"(\d+)\.(\d+)\s+to\s+(\d+)\.(\d+)")
ID = re.compile(r"\d+\.\d+")


def criteria(requirements: str) -> set[str]:
    ids: set[str] = set()
    current = None
    for line in requirements.splitlines():
        heading = REQ_HEADING.match(line)
        if heading:
            current = heading.group(1)
            continue
        if SECTION_HEADING.match(line):
            current = None  # a new top-level section ends the requirement; its lists are not criteria
            continue
        item = CRITERION.match(line)
        if current and item:
            ids.add(f"{current}.{item.group(1)}")
    return ids


def references(text: str) -> set[str]:
    found: set[str] = set()
    for match in REFERENCE.finditer(text):
        text = match.group(1)
        for start, first, end, last in RANGE.findall(text):
            if start == end:  # shortcut: a range across requirements covers nothing; write the ids out
                found.update(f"{start}.{k}" for k in range(int(first), int(last) + 1))
        found.update(ID.findall(RANGE.sub(" ", text)))
    return found


def main() -> int:
    gaps: list[str] = []
    for spec in sorted(p for p in SPECS.glob("*") if p.is_dir()):
        req, tasks = spec / "requirements.md", spec / "tasks.md"
        if not req.exists() or not tasks.exists():
            continue
        design = spec / "design.md"
        linked = references(tasks.read_text())
        if design.exists():
            linked |= references(design.read_text())
        missing = sorted(criteria(req.read_text()) - linked, key=lambda s: tuple(map(int, s.split("."))))
        if missing:
            gaps.append(f"{spec.name}: no task or property covers {', '.join(missing)}")
    if gaps:
        print("Spec traceability gaps:\n" + "\n".join(gaps), file=sys.stderr)
        return 1
    print("Spec traceability: every acceptance criterion is covered.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
