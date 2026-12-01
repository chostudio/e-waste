"""The Modeler's checks on a ScenePlan (modeler spec input, requirements 1, 2 and 3). Pure: no Django.

`problems` lists what in a ScenePlan breaks a rule; run.py turns a non-empty list into a validation error,
so a live answer gets the repair retry. Without the inputs only the rules that read the plan alone run, which
is how seed_fixture checks the example.

The bpy worker checks some of the same things when it builds the plan (blender/scene_rules.py). Where it
does, the wording here is the worker's, so one fault reads the same wherever it is caught; nothing is imported
from blender/, which runs in its own image. Lengths are millimetres in the ScenePlan's coordinates: Z up, the
device centred on X and Y, its bottom face on z = 0.
"""

import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

Payload = Mapping[str, Any]
Vec = list[float]

ENVELOPE_MARGIN = 0.10
INVENTORY = "inv_"
SIZE_KEYS = ("x", "y", "z", "diameter", "inner_diameter", "thickness")
# The dims each shape reads (scene_plan.schema.json, "shape").
SHAPE_DIMS = {
    "box": ("x", "y", "z"),
    "plate": ("x", "y", "z"),
    "cylinder": ("diameter", "thickness"),
    "disc": ("diameter", "thickness"),
    "ring": ("diameter", "inner_diameter", "thickness"),
}
# Blender names an object with at most 63 bytes; the viewer finds each node by its exact part id.
NODE_NAME = re.compile(r"[a-z][a-z0-9_]{0,62}")
# Optional fields that the generated model lets be null and the JSON Schema does not.
PART_NOT_NULL = ("dims", "pieces", "asset_ref", "rotation_deg")
# A piece may reach this far past its part's own box (blender/scene_rules.py, PIECE_SLACK_MM).
PIECE_SLACK_MM = 0.01
EXPORT_NOT_NULL = ("usdz_exploded", "thumbnail")


@dataclass(frozen=True)
class ToolRow:
    tool_anim: str
    contains: str  # the step's tool text holds this, ignoring case; "" takes any text that is not blank
    part: str  # the tool part's id, which is also its asset_ref


# The tool table of the modeler spec input ("Tools"). The viewer reads the same table
# (web/src/viewer/tools.ts). Add a row when assets/ASSETS.md gains a tool.
TOOL_TABLE = (
    ToolRow("screwdriver_spin", "torx", "torx_screwdriver"),
    ToolRow("spudger_pry", "", "spudger"),
)
TOOL_PARTS = frozenset(row.part for row in TOOL_TABLE)
# What assets/ASSETS.md caches today: the two tools, and no build extra.
ASSETS = TOOL_PARTS


@dataclass(frozen=True)
class Inputs:
    """What the Modeler reads (contracts.md, "Pipeline order"). `dimensions` is the table that the category
    template's dimensions_ref names, at the path `dimensions_ref`; both are None when there is no table."""

    verified_product: Payload
    parts_list: Payload
    step_graph: Payload
    dimensions: Payload | None = None
    dimensions_ref: str | None = None


@dataclass(frozen=True)
class Needs:
    """What the plan must hold for one job (requirement 1), in the order the inputs first name each id."""

    device: tuple[str, ...]  # PartsList parts the StepGraph uses
    inventory: tuple[str, ...]  # inventory items the StepGraph animates
    tools: tuple[str, ...]  # tool parts the tool table maps
    context: tuple[str, ...]  # PartsList parts no step uses: optional static context parts


def _unique(items: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(items))


def tool_part(step: Payload) -> str | None:
    """The tool part a step's tool animation plays on, through the tool table; None when no row matches."""
    text = (step.get("tool") or "").strip().lower()
    tool_anim = step["anim"].get("tool_anim")
    for row in TOOL_TABLE:
        if tool_anim == row.tool_anim and text and row.contains in text:
            return row.part
    return None


def step_ids(step: Payload) -> list[str]:
    """Every id a step names: its parts, its anim target and its camera focus."""
    return _unique([*step["parts"], step["anim"]["target"], step["camera"]["focus"]])


def needs(parts_list: Payload, step_graph: Payload) -> Needs:
    steps = step_graph["steps"]
    used = {part for step in steps for part in step_ids(step)}
    ids = [part["id"] for part in parts_list["parts"]]
    return Needs(
        device=tuple(part for part in ids if part in used),
        inventory=tuple(
            _unique(step["anim"]["target"] for step in steps if step["anim"]["target"].startswith(INVENTORY))
        ),
        tools=tuple(_unique(tool for step in steps if (tool := tool_part(step)))),
        context=tuple(part for part in ids if part not in used),
    )


def is_bench_item(part: Payload) -> bool:
    """Tools and build extras rest on a bench beside the device and are exempt from the envelope."""
    return part["shape"] == "cached_asset" or part["id"].startswith(INVENTORY)


def envelope(product: Payload, dimensions: Payload | None) -> tuple[float, float, float] | None:
    """(w, h, d): the product's own dimensions, else the dimension table's envelope, else None."""
    own = (product.get("product") or {}).get("dimensions_mm")
    if own:
        return own["w"], own["h"], own["d"]
    table = (dimensions or {}).get("envelope")
    if table:
        return table["x"], table["y"], table["z"]
    return None


def rotation(degrees: Vec | None) -> list[Vec]:
    """The matrix of Blender's XYZ Euler rotation, which the worker sets: Z after Y after X."""
    x, y, z = (math.radians(angle) for angle in (degrees or (0.0, 0.0, 0.0)))
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return [
        [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
        [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
        [-sy, cy * sx, cy * cx],
    ]


def bounding_box(part: Payload) -> dict[str, Vec]:
    """The world bounding box of a primitive part, as the worker measures it: the corners of the shape's own
    box, turned by rotation_deg and moved to position. A cylinder, disc or ring stands on its local Z axis."""
    dims = part["dims"]
    if part["shape"] in ("box", "plate"):
        half = (dims["x"] / 2, dims["y"] / 2, dims["z"] / 2)
    else:
        half = (dims["diameter"] / 2, dims["diameter"] / 2, dims["thickness"] / 2)
    matrix = rotation(part.get("rotation_deg"))
    reach = [sum(abs(matrix[i][j]) * half[j] for j in range(3)) for i in range(3)]
    centre = part["position"]
    return {"min": [centre[i] - reach[i] for i in range(3)], "max": [centre[i] + reach[i] for i in range(3)]}


def _ids(plan: Payload) -> list[str]:
    return [part["id"] for part in plan["parts"]]


def _unique_ids(plan: Payload) -> list[str]:
    ids = _ids(plan)
    repeated = _unique(part_id for part_id in ids if ids.count(part_id) > 1)
    return [f"part id {part_id!r} appears more than once in the scene plan" for part_id in repeated]


def _node_names(plan: Payload) -> list[str]:
    """Requirement 3: each part id becomes a node name that matches the PartsList id."""
    return [
        f"part id {part_id!r} cannot be a node name: use a snake_case id of at most 63 characters, as in "
        "the PartsList"
        for part_id in _unique(_ids(plan))
        if not NODE_NAME.fullmatch(part_id)
    ]


def _parents(plan: Payload) -> list[str]:
    ids = set(_ids(plan))
    parents = {part["id"]: part.get("parent") for part in plan["parts"]}
    for part in plan["parts"]:
        seen, current = set(), part["id"]
        while parents.get(current):
            if parents[current] not in ids:
                return [f"parent {parents[current]!r} of part {current!r} is not in the plan"]
            if current in seen:
                return [f"part {part['id']!r} is its own ancestor"]
            seen.add(current)
            current = parents[current]
    return []


def _shapes(plan: Payload) -> list[str]:
    """Device parts are parametric shapes with the dims their shape reads; only a tool is a cached asset."""
    found = []
    for part in plan["parts"]:
        part_id, shape = part["id"], part["shape"]
        if shape == "cached_asset":
            ref = part.get("asset_ref")
            if ref not in ASSETS:
                found.append(
                    f"part {part_id!r}: asset_ref {ref!r} is not in the asset cache, which holds "
                    f"{', '.join(sorted(ASSETS))} (assets/ASSETS.md); draw the part as a box, cylinder, "
                    "disc, ring or plate"
                )
            elif part_id != ref:
                found.append(f"tool part {part_id!r} takes the id of its asset, {ref!r}")
            continue
        if part_id in TOOL_PARTS:
            found.append(f"tool part {part_id!r} is a cached_asset whose asset_ref is {part_id!r}")
        dims = part.get("dims") or {}
        found += [
            f"part {part_id!r}: shape {shape!r} needs {key!r} in its dims"
            for key in SHAPE_DIMS[shape]
            if dims.get(key) is None
        ]
        if shape == "ring" and dims.get("inner_diameter") and dims.get("diameter"):
            if dims["inner_diameter"] >= dims["diameter"]:
                found.append(f"part {part_id!r}: a ring's inner_diameter is smaller than its diameter")
    return found


def _coverage(plan: Payload, inputs: Inputs) -> list[str]:
    """Requirement 1: one part for each part the StepGraph uses, each inventory item it animates and each tool
    the tool table maps, and nothing the StepGraph does not explain but static context parts."""
    ids = set(_ids(plan))
    device = {part["id"] for part in inputs.parts_list["parts"]}
    steps = inputs.step_graph["steps"]
    found = []
    for step in steps:
        anim, focus = step["anim"], step["camera"]["focus"]
        for role, part_id in (("anim target", anim["target"]), ("camera focus", focus)):
            if part_id not in ids:
                found.append(f"step {step['id']!r}: {role} {part_id!r} is not a part of the scene plan")
        for part_id in step["parts"]:
            if part_id in device and part_id not in ids and part_id not in (anim["target"], focus):
                found.append(f"step {step['id']!r}: part {part_id!r} is not a part of the scene plan")
    for step in steps:
        tool = tool_part(step)
        if tool is not None and tool not in ids:
            found.append(
                f"step {step['id']!r} plays {step['anim']['tool_anim']} with the tool {step['tool']!r}, so "
                f"the tool table needs the tool part {tool!r} in the plan"
            )
    mapped = {tool for step in steps if (tool := tool_part(step))}
    used = {part_id for step in steps for part_id in step_ids(step)}
    for part_id in _unique(_ids(plan)):
        if part_id in TOOL_PARTS and part_id not in mapped:
            found.append(f"tool part {part_id!r} is in the plan, but no step maps to it in the tool table")
        if part_id.startswith(INVENTORY) and part_id not in used:
            found.append(f"part {part_id!r} is an inventory item that no step of the StepGraph uses")
    return _unique(found)


def _half_sizes(shape: str, dims: Payload) -> Vec:
    if shape in ("box", "plate"):
        return [dims["x"] / 2, dims["y"] / 2, dims["z"] / 2]
    return [dims["diameter"] / 2, dims["diameter"] / 2, dims["thickness"] / 2]


def _pieces(plan: Payload) -> list[str]:
    """A rounded corner fits its box, and a part's pieces are whole shapes inside the part's own shape, so
    the part is never bigger than its dims say (the worker refuses the same plans: check_shapes)."""
    found = []
    for part in plan["parts"]:
        part_id, pieces = part["id"], part.get("pieces") or []
        if part["shape"] == "cached_asset":
            if pieces:
                found.append(f"tool part {part_id!r} is a cached_asset and takes no pieces")
            continue
        room = _half_sizes(part["shape"], part["dims"])
        shapes = [(f"part {part_id!r}", part["shape"], part["dims"], None)]
        shapes += [
            (f"part {part_id!r}, piece {n}", piece["shape"], piece.get("dims") or {}, piece.get("offset"))
            for n, piece in enumerate(pieces, 1)
        ]
        for name, shape, dims, offset in shapes:
            missing = [key for key in SHAPE_DIMS[shape] if dims.get(key) is None]
            if missing:
                found += [f"{name}: shape {shape!r} needs {key!r} in its dims" for key in missing]
                continue
            radius = dims.get("corner_radius")
            if radius and shape not in ("box", "plate"):
                found.append(f"{name}: corner_radius is for a box or plate, not a {shape}")
            elif radius and radius > min(dims["x"], dims["y"]) / 2 + 1e-9:
                found.append(
                    f"{name}: corner_radius {radius} is more than half of its shorter side, "
                    f"{min(dims['x'], dims['y'])}"
                )
            if shape == "ring" and dims["inner_diameter"] >= dims["diameter"]:
                found.append(f"{name}: a ring's inner_diameter is smaller than its diameter")
            half, at = _half_sizes(shape, dims), offset or (0.0, 0.0, 0.0)
            over = max(abs(at[i]) + half[i] - room[i] for i in range(3))
            if over > PIECE_SLACK_MM:
                found.append(
                    f"{name} reaches {round(over, 3)} mm outside the part's own {part['shape']}; "
                    "make the piece smaller or move its offset so that it stays inside the part's dims"
                )
    return found


def table_entry(dimensions: Payload, part_id: str) -> Payload | None:
    """The dimension table's entry for a part: under `parts`, or under `build_extras` by its id with or
    without the inv_ prefix."""
    for group in ("parts", "build_extras"):
        entries = dimensions.get(group) or {}
        for key in (part_id, part_id.removeprefix(INVENTORY)):
            if key in entries:
                return entries[key]
    return None


def _same(a: float | None, b: float) -> bool:
    return a is not None and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def _table_sizes(plan: Payload, inputs: Inputs) -> list[str]:
    """Requirement 1, "Parametric first": a part the dimension table lists takes its sizes unchanged."""
    if inputs.dimensions is None:
        return []
    found = []
    for part in plan["parts"]:
        entry = table_entry(inputs.dimensions, part["id"])
        if entry is None or part["shape"] == "cached_asset":
            continue
        if entry.get("shape") not in (None, part["shape"]):
            found.append(
                f"part {part['id']!r} is drawn as a {part['shape']}, but the dimension table "
                f"{inputs.dimensions_ref} draws it as a {entry['shape']}"
            )
        dims = part.get("dims") or {}
        found += [
            f"part {part['id']!r}: dims {key} is {dims.get(key)}, but the dimension table "
            f"{inputs.dimensions_ref} gives {entry[key]}; copy the table's sizes unchanged"
            for key in SIZE_KEYS
            if key in entry and not _same(dims.get(key), entry[key])
        ]
    return found


def _inside_envelope(plan: Payload, inputs: Inputs) -> list[str]:
    """Requirement 2: every device part, placed at its world position, lies within the envelope plus 10%."""
    size = envelope(inputs.verified_product, inputs.dimensions)
    if size is None:
        return []
    w, h, d = size
    low = (-w / 2 - ENVELOPE_MARGIN * w, -h / 2 - ENVELOPE_MARGIN * h, -ENVELOPE_MARGIN * d)
    high = (w / 2 + ENVELOPE_MARGIN * w, h / 2 + ENVELOPE_MARGIN * h, d + ENVELOPE_MARGIN * d)
    found = []
    for part in plan["parts"]:
        if is_bench_item(part):
            continue
        box = bounding_box(part)
        if any(box["min"][i] < low[i] or box["max"][i] > high[i] for i in range(3)):
            found.append(
                f"part {part['id']!r} is more than 10% outside the device envelope {w} x {h} x {d} mm: "
                f"it spans {_rounded(box['min'])} to {_rounded(box['max'])}"
            )
    return found


def _rounded(values: Vec) -> Vec:
    return [round(value, 4) + 0.0 for value in values]  # + 0.0 turns -0.0 into 0.0


def problems(plan: Payload, inputs: Inputs | None = None) -> list[str]:
    """What in a ScenePlan breaks the Modeler's rules; empty when nothing does.

    Without `inputs`, only the rules that read the plan alone run. The size and envelope rules run only when
    every part has the dims its shape reads.
    """
    shapes = _shapes(plan)
    found = _unique_ids(plan) + _node_names(plan) + _parents(plan) + shapes
    if not shapes:
        found += _pieces(plan)
    if inputs is not None:
        found += _coverage(plan, inputs)
        if not shapes:
            found += _table_sizes(plan, inputs) + _inside_envelope(plan, inputs)
    return found


def tidy(plan: Payload) -> dict[str, Any]:
    """A copy of `plan` without the nulls that the JSON Schema does not allow."""
    parts = []
    for part in plan["parts"]:
        tidied = {key: value for key, value in part.items() if not (key in PART_NOT_NULL and value is None)}
        if tidied.get("dims") is not None:
            tidied["dims"] = {key: value for key, value in tidied["dims"].items() if value is not None}
        if tidied.get("pieces") is not None:
            tidied["pieces"] = [
                {
                    **{key: value for key, value in piece.items() if not (key == "offset" and value is None)},
                    "dims": {key: value for key, value in piece["dims"].items() if value is not None},
                }
                for piece in tidied["pieces"]
            ]
        parts.append(tidied)
    export = {
        key: value for key, value in plan["export"].items() if not (key in EXPORT_NOT_NULL and value is None)
    }
    return {**plan, "parts": parts, "export": export}
