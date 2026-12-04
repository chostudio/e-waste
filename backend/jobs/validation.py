"""Validate artifact payloads against the JSON Schemas in schemas/, the source of truth for every contract."""

import json
from functools import cache
from typing import Any

from django.conf import settings
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource


class ContractError(ValueError):
    """A payload does not match the schema of its artifact kind."""


@cache
def _validators() -> dict[str, Draft202012Validator]:
    # Schemas refer to each other by file name ("common.schema.json#/$defs/PartId"), as in schemas/check.py.
    schema_dir = settings.DATA_ROOT / "schemas"
    schemas = {path.name: json.loads(path.read_text()) for path in sorted(schema_dir.glob("*.schema.json"))}
    registry = Registry().with_resources(
        (name, Resource.from_contents(body)) for name, body in schemas.items()
    )
    return {
        name.removesuffix(".schema.json"): Draft202012Validator(
            body, registry=registry, format_checker=FormatChecker()
        )
        for name, body in schemas.items()
    }


def validate(kind: str, payload: Any) -> None:
    """Raise ContractError, naming the kind and the first few faults, unless `payload` is a valid `kind`."""
    errors = sorted(_validators()[kind].iter_errors(payload), key=lambda error: list(error.absolute_path))
    if errors:
        shown = "; ".join(f"{error.json_path}: {error.message}" for error in errors[:3])
        more = f" (and {len(errors) - 3} more)" if len(errors) > 3 else ""
        raise ContractError(f"{kind} does not match its schema: {shown}{more}")


def without_forbidden_nulls(kind: str, payload: Any) -> Any:
    """`payload` without each optional field that holds a null the schema of `kind` does not allow.

    A live model fills an optional field it has nothing for with null (Nova wrote `"notes": null` on
    fasteners, 2026-12-04), while the JSON Schemas say an optional field is absent, not null. Leaving such a
    field out keeps the meaning; a null in a required field, or where the schema allows one, stays and is
    judged by validate(). A payload that already passes, as every recorded one does, comes back unchanged.
    """
    for _ in range(1000):
        errors = [
            error
            for error in _validators()[kind].iter_errors(payload)
            if error.validator == "type" and error.instance is None and error.absolute_path
        ]
        dropped = False
        for error in errors:
            *parents, key = list(error.absolute_path)
            parent = payload
            for step in parents:
                parent = parent[step]
            if isinstance(parent, dict) and isinstance(key, str) and parent.get(key, 0) is None:
                required = error.schema.get("required", []) if isinstance(error.schema, dict) else []
                parent_schema = _parent_schema(kind, parents)
                if key not in parent_schema.get("required", []) and key not in required:
                    del parent[key]
                    dropped = True
        if not dropped:
            return payload
    return payload


def _parent_schema(kind: str, path: list[Any]) -> dict[str, Any]:
    """The schema an object at `path` of a `kind` payload is checked against, for its `required` list."""
    validator = _validators()[kind]
    schema: Any = validator.schema
    resolver = validator._resolver  # noqa: SLF001  (jsonschema has no public resolver for a sub-path)
    for step in path:
        while isinstance(schema, dict) and "$ref" in schema:
            resolved = resolver.lookup(schema["$ref"])
            resolver = resolved.resolver
            schema = resolved.contents
        if not isinstance(schema, dict):
            return {}
        if isinstance(step, int):
            schema = schema.get("items", {})
        else:
            schema = schema.get("properties", {}).get(step, {})
    while isinstance(schema, dict) and "$ref" in schema:
        resolved = resolver.lookup(schema["$ref"])
        resolver = resolved.resolver
        schema = resolved.contents
    return schema if isinstance(schema, dict) else {}
