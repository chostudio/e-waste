"""Validate every contract schema against the 2020-12 metaschema and every example against its schema.

Run: uv run --with jsonschema python schemas/check.py
Examples live in schemas/examples/<scenario>/<schema_name>.json, e.g.
schemas/examples/hdd_demo/parts_list.json is checked against parts_list.schema.json.
Exits non-zero on the first category of failure so hooks and CI can use it.
"""

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent
TEMPLATES = ROOT.parent / "templates" / "categories"


def load_registry() -> tuple[Registry, dict[str, dict]]:
    schemas = {p.name: json.loads(p.read_text()) for p in sorted(ROOT.glob("*.schema.json"))}
    registry = Registry().with_resources(
        (name, Resource.from_contents(body)) for name, body in schemas.items()
    )
    return registry, schemas


def refs(node) -> list[str]:
    if isinstance(node, dict):
        found = [node["$ref"]] if isinstance(node.get("$ref"), str) else []
        return found + [r for value in node.values() for r in refs(value)]
    if isinstance(node, list):
        return [r for value in node for r in refs(value)]
    return []


def main() -> int:
    registry, schemas = load_registry()
    errors = 0
    for name, body in schemas.items():
        for err in Draft202012Validator(Draft202012Validator.META_SCHEMA).iter_errors(body):
            print(f"SCHEMA {name}: {err.message}")
            errors += 1
        # The metaschema does not follow $refs; resolve every one so a typo'd target fails here.
        resolver = registry.resolver(base_uri=name)
        for ref in refs(body):
            try:
                resolver.lookup(ref)
            except Exception as exc:  # noqa: BLE001 - any resolution failure is a broken contract
                print(f"SCHEMA {name}: unresolvable $ref {ref!r} ({type(exc).__name__})")
                errors += 1
    # Examples are checked against the schema named by their file stem; category templates against one schema.
    targets = [(p, p.stem + ".schema.json") for p in sorted(ROOT.glob("examples/*/*.json"))]
    targets += [(p, "category_template.schema.json") for p in sorted(TEMPLATES.glob("*.json"))]
    for path, schema_name in targets:
        shown = path.relative_to(ROOT.parent)
        if schema_name not in schemas:
            print(f"DATA {shown}: no schema named {schema_name}")
            errors += 1
            continue
        validator = Draft202012Validator(
            schemas[schema_name], registry=registry, format_checker=FormatChecker()
        )
        data = json.loads(path.read_text())
        for err in validator.iter_errors(data):
            where = "/".join(str(p) for p in err.absolute_path)
            print(f"DATA {shown} at /{where}: {err.message}")
            errors += 1
        if schema_name == "category_template.schema.json" and data.get("category") != path.stem:
            print(f"DATA {shown}: category {data.get('category')!r} must equal the file stem {path.stem!r}")
            errors += 1
    print(f"{len(schemas)} schemas, {len(targets)} data files, {errors} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
