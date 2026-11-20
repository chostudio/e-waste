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
