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
    for example in sorted(ROOT.glob("examples/*/*.json")):
        schema_name = example.stem + ".schema.json"
        if schema_name not in schemas:
            print(f"EXAMPLE {example.relative_to(ROOT)}: no schema named {schema_name}")
            errors += 1
            continue
        validator = Draft202012Validator(
            schemas[schema_name], registry=registry, format_checker=FormatChecker()
        )
        for err in validator.iter_errors(json.loads(example.read_text())):
            path = "/".join(str(p) for p in err.absolute_path)
            print(f"EXAMPLE {example.relative_to(ROOT)} at /{path}: {err.message}")
            errors += 1
    checked = len(list(ROOT.glob("examples/*/*.json")))
    print(f"{len(schemas)} schemas, {checked} examples, {errors} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
