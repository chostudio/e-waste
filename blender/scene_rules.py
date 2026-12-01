"""The worker's rules that need no Blender: ids, the envelope, explode vectors, camera presets, the manifest.

worker.py builds the scene and measures each part's bounding box; everything decided from those numbers is
here, so it can be tested without Blender (docs/kiro-inputs/bpy-worker.md, requirements 4, 5 and 8).
All lengths are millimetres in the ScenePlan's coordinates: Z up, the device centred on X and Y, its bottom
face on z = 0.
"""

import math
from collections import Counter

ENVELOPE_MARGIN = 0.10
# The exploded files show the viewer's explode slider at 1: each part 80 mm along its explode vector.
EXPLODE_MM = 80.0
DECIMALS = 4
# A piece may reach this far past its part's own box before the plan is refused (rounding in the plan).
PIECE_SLACK_MM = 0.01

# Where the camera stands, relative to the point it looks at, for each StepGraph camera angle. The sizes suit
# a hand-sized device. `side` is `front` turned onto the X axis; the demo uses every other angle.
CAMERA_OFFSETS_MM = {
    "close": (60.0, -80.0, 70.0),
    "iso_front": (150.0, -190.0, 140.0),
    "iso_back": (-150.0, 190.0, -140.0),
    "top": (0.0, -20.0, 230.0),
    "front": (0.0, -220.0, 30.0),
    "side": (220.0, 0.0, 30.0),
}

Vec = list[float]
Box = dict[str, Vec]  # {"min": [x, y, z], "max": [x, y, z]}


class PlanError(Exception):
    """The plan cannot be built. `part` names the part at fault, when there is one."""

    def __init__(self, message: str, part: str | None = None):
        super().__init__(message)
        self.part = part

    def as_json(self) -> dict:
        return {"error": str(self), "part": self.part}


def _rounded(values) -> Vec:
    return [round(float(value), DECIMALS) + 0.0 for value in values]  # + 0.0 turns -0.0 into 0.0


def _add(a, b) -> Vec:
    return [x + y for x, y in zip(a, b, strict=True)]


def check_unique_ids(parts: list[dict]) -> None:
    repeated = sorted(part_id for part_id, count in Counter(p["id"] for p in parts).items() if count > 1)
    if repeated:
        raise PlanError(f"part id {repeated[0]!r} appears more than once in the scene plan", repeated[0])


def check_parents(parts: list[dict]) -> None:
    ids = {part["id"] for part in parts}
    parents = {part["id"]: part.get("parent") for part in parts}
    for part in parts:
        seen, current = set(), part["id"]
        while parents.get(current):
            if parents[current] not in ids:
                raise PlanError(
                    f"parent {parents[current]!r} of part {current!r} is not in the plan", current
                )
            if current in seen:
                raise PlanError(f"part {part['id']!r} is its own ancestor", part["id"])
            seen.add(current)
            current = parents[current]


def half_sizes(shape: str, dims: dict) -> Vec:
    """Half the box a primitive fills on X, Y and Z. A cylinder, disc or ring stands on its own Z axis."""
    if shape in ("box", "plate"):
        return [dims["x"] / 2, dims["y"] / 2, dims["z"] / 2]
    return [dims["diameter"] / 2, dims["diameter"] / 2, dims["thickness"] / 2]


def check_shapes(parts: list[dict]) -> None:
    """Raise for a corner radius its box cannot hold, and for a piece that reaches outside its part's own
    shape. The part's shape and dims stay the box every other rule measures, so a part made of pieces can
    never be bigger than the plan says it is."""
    for part in parts:
        if part["shape"] == "cached_asset":
            if part.get("pieces"):
                raise PlanError(f"part {part['id']!r} is a cached asset and cannot have pieces", part["id"])
            continue
        shapes = [(part["shape"], part.get("dims") or {}, (0.0, 0.0, 0.0), "")]
        shapes += [
            (piece["shape"], piece["dims"], piece.get("offset") or (0.0, 0.0, 0.0), f" piece {n}")
            for n, piece in enumerate(part.get("pieces") or [], 1)
        ]
        try:
            room = half_sizes(part["shape"], part.get("dims") or {})
            for shape, dims, offset, name in shapes:
                radius = dims.get("corner_radius")
                flat = shape in ("box", "plate")
                if radius and (not flat or radius > min(dims["x"], dims["y"]) / 2 + 1e-9):
                    raise PlanError(
                        f"part {part['id']!r}{name}: corner_radius {radius} needs a box or plate at least "
                        f"{2 * radius} mm wide on x and y",
                        part["id"],
                    )
                half = half_sizes(shape, dims)
                over = max(abs(offset[i]) + half[i] - room[i] for i in range(3))
                if over > PIECE_SLACK_MM:
                    raise PlanError(
                        f"part {part['id']!r}{name} reaches {round(over, 3)} mm outside the part's own "
                        f"{part['shape']}: keep every piece inside the part's dims",
                        part["id"],
                    )
        except KeyError as missing:
            raise PlanError(f"part {part['id']!r}: a shape needs {missing} in its dims", part["id"]) from None


def is_bench_item(part: dict) -> bool:
    """Tools and build extras rest on a bench beside the device: no envelope check, no explode vector."""
    return part["shape"] == "cached_asset" or part["id"].startswith("inv_")


def envelope_of(product: dict, dimensions: dict | None) -> tuple[float, float, float] | None:
    """(w, h, d): the product's own dimensions, else the dimension table's envelope, else None."""
    own = (product.get("product") or {}).get("dimensions_mm")
    if own:
        return own["w"], own["h"], own["d"]
    table = (dimensions or {}).get("envelope")
    if table:
        return table["x"], table["y"], table["z"]
    return None


def check_envelope(parts: list[dict], boxes: dict[str, Box], envelope: tuple[float, float, float]) -> None:
    """Raise for the first device part that reaches more than 10% of the envelope's size outside it."""
    w, h, d = envelope
    low = (-w / 2 - ENVELOPE_MARGIN * w, -h / 2 - ENVELOPE_MARGIN * h, -ENVELOPE_MARGIN * d)
    high = (w / 2 + ENVELOPE_MARGIN * w, h / 2 + ENVELOPE_MARGIN * h, d + ENVELOPE_MARGIN * d)
    for part in parts:
        if is_bench_item(part):
            continue
        box = boxes[part["id"]]
        if any(box["min"][i] < low[i] or box["max"][i] > high[i] for i in range(3)):
            raise PlanError(
                f"part {part['id']!r} is more than 10% outside the device envelope {w} x {h} x {d} mm: "
                f"it spans {box['min']} to {box['max']}",
                part["id"],
            )


def explode_vectors(parts: list[dict], steps: list[dict]) -> dict[str, Vec]:
    """Each part's explode vector: the direction of its first teardown translate, with a length that falls
    evenly with its place in the teardown order, from 1 for the first part out to 1/n for the last of n.

    Parts that leave the same way would otherwise rise together and keep covering each other (the lid over the
    platter). A part taken out earlier lies further out, so it travels further. Bench items and parts that no
    teardown step translates get a zero vector.

    That length is where the part ends up. The viewer and the exploded files add a parent's offset to its
    child's, so a child's own vector is what is left after its parent's travel: parent plus child gives the
    child's place in the order.
    """
    device = {part["id"] for part in parts if not is_bench_item(part)}
    parents = {part["id"]: part.get("parent") for part in parts}
    # The first teardown translate that moves each part, in the order of the steps; one of no length moves
    # nothing, so a later step may still be the part's first.
    first: dict[str, Vec] = {}
    for step in steps:
        anim = step["anim"]
        if step["phase"] != "teardown" or anim["type"] != "translate" or anim["target"] not in device:
            continue
        if anim["target"] not in first and any(anim["vector_mm"]):
            first[anim["target"]] = anim["vector_mm"]
    travel: dict[str, Vec] = {}
    for place, (part_id, vector) in enumerate(first.items()):
        length = math.sqrt(sum(v * v for v in vector))
        share = (len(first) - place) / len(first)
        travel[part_id] = [v / length * share for v in vector]

    def carried(part_id: str) -> Vec:
        """How far the part's nearest moved ancestor takes it along."""
        seen, current = set(), parents.get(part_id)
        while current and current not in seen:
            if current in travel:
                return travel[current]
            seen.add(current)
            current = parents.get(current)
        return [0.0, 0.0, 0.0]

    vectors = {part["id"]: [0.0, 0.0, 0.0] for part in parts}
    for part_id, total in travel.items():
        vectors[part_id] = _rounded(own - ride for own, ride in zip(total, carried(part_id), strict=True))
    return vectors


def camera_presets(parts: list[dict], steps: list[dict], boxes: dict[str, Box]) -> tuple[list[dict], dict]:
    """manifest.steps and manifest.cameras.

    A teardown step looks at its focus part where the part is before the step, a build step where it is after
    the step. A part's place is its rest centre plus every translate so far of the part and of its ancestors;
    a rotate turns a part about its own centre, so it moves no centre here.
    """
    parents = {part["id"]: part.get("parent") for part in parts}
    centre = {pid: [(box["min"][i] + box["max"][i]) / 2 for i in range(3)] for pid, box in boxes.items()}
    moved: dict[str, Vec] = {part["id"]: [0.0, 0.0, 0.0] for part in parts}

    def place(part_id: str) -> Vec:
        point, current = centre[part_id], part_id
        while current:
            point = _add(point, moved[current])
            current = parents.get(current)
        return point

    steps_out, cameras = [], {}
    for step in steps:
        anim, focus, angle = step["anim"], step["camera"]["focus"], step["camera"]["angle"]
        for role, part_id in (("anim target", anim["target"]), ("camera focus", focus)):
            if part_id not in centre:
                raise PlanError(
                    f"step {step['id']!r}: {role} {part_id!r} is not a part of the scene plan", part_id
                )
        before = place(focus)
        if anim["type"] == "translate":
            moved[anim["target"]] = _add(moved[anim["target"]], anim["vector_mm"])
        target = before if step["phase"] == "teardown" else place(focus)
        preset = {
            "position": _rounded(_add(target, CAMERA_OFFSETS_MM[angle])),
            "target": _rounded(target),
        }
        name = f"{angle}_{focus}" if step["phase"] == "teardown" else f"build_{angle}_{focus}"
        if cameras.get(name, preset) != preset:
            name = f"{name}_{step['id']}"  # the same part and angle, seen from a place it has since left
        cameras[name] = preset
        steps_out.append({"id": step["id"], "anim": anim, "camera": name})
    return steps_out, cameras


def build_manifest(
    parts: list[dict], steps: list[dict], boxes: dict[str, Box], files: dict, attribution: list[dict]
) -> dict:
    """The ModelManifest. `files` holds the four *_key values; a file that was not written is None."""
    vectors = explode_vectors(parts, steps)
    steps_out, cameras = camera_presets(parts, steps, boxes)
    return {
        **files,
        "parts": [
            {
                "id": part["id"],
                "node_name": part["id"],
                "bbox_mm": {end: _rounded(boxes[part["id"]][end]) for end in ("min", "max")},
                "explode_vector": vectors[part["id"]],
            }
            for part in parts
        ],
        "steps": steps_out,
        "cameras": cameras,
        "attribution": attribution,
    }
