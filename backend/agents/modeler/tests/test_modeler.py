"""The Modeler stage (docs/kiro-inputs/modeler.md, requirements 1, 2, 3 and 5, and its properties).

Expected values come from the requirements, from the hand-written example chains in schemas/examples/ and from
the dimension tables in templates/dimensions/. Requirement 4 (revising the plan after the worker's report) is
not built.
"""

import copy
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from django.conf import settings
from django.core.management import call_command
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st
from pydantic import ValidationError

from agents import llm
from agents.llm import providers
from agents.llm.tests.helpers import Usage
from agents.manual.rules import tidy as tidy_step_graph
from agents.manual.run import Manual
from agents.modeler import request, rules
from agents.modeler.run import Plan, TemplateError, dimension_table, prompt_inputs, run
from jobs.models import Job
from jobs.validation import validate

CHAINS = ("hdd_demo", "pc_fan", "bluetooth_speaker")
READS = ("verified_product", "parts_list", "step_graph")


def load(name: str, kind: str) -> Any:
    return json.loads((settings.DATA_ROOT / "schemas" / "examples" / name / f"{kind}.json").read_text())


EXAMPLES = {name: {kind: load(name, kind) for kind in (*READS, "scene_plan")} for name in CHAINS}


def chain(name: str = "hdd_demo") -> dict[str, Any]:
    """A fresh copy of one example chain: the three inputs and the ScenePlan."""
    return copy.deepcopy(EXAMPLES[name])


def inputs_of(artifacts: dict[str, Any]) -> rules.Inputs:
    ref, table = dimension_table(artifacts["parts_list"])
    return rules.Inputs(
        artifacts["verified_product"], artifacts["parts_list"], artifacts["step_graph"], table, ref
    )


def problems(artifacts: dict[str, Any]) -> list[str]:
    return rules.problems(artifacts["scene_plan"], inputs_of(artifacts))


def part(artifacts: dict[str, Any], part_id: str) -> dict[str, Any]:
    return next(each for each in artifacts["scene_plan"]["parts"] if each["id"] == part_id)


def without(artifacts: dict[str, Any], part_id: str) -> dict[str, Any]:
    plan = artifacts["scene_plan"]
    plan["parts"] = [each for each in plan["parts"] if each["id"] != part_id]
    return artifacts


def texts(artifacts: dict[str, Any]) -> list[str]:
    inputs = {kind: artifacts[kind] for kind in READS}
    return [block.text for block in prompt_inputs(Job(replay=True), inputs) if isinstance(block, llm.Text)]


# The demo job and the request


def test_the_demo_job_replays_the_seeded_example__modeler_6_4():
    """The committed seeded fixture (`seed_fixture modeler`) is the demo's answer."""
    artifacts = chain()
    expected = artifacts.pop("scene_plan")
    assert run(Job(replay=True), artifacts) == {"scene_plan": expected}


def test_the_committed_fixture_is_the_one_seed_fixture_writes__modeler_6_4(settings, tmp_path):
    """Rerun `seed_fixture modeler` after a change to the prompt, the output model or the demo's inputs."""
    committed = Path(settings.FIXTURES_ROOT)
    settings.FIXTURES_ROOT = tmp_path
    call_command("seed_fixture", "modeler")
    (path,) = tmp_path.rglob("*.json")
    fixture = json.loads(path.read_text())
    assert (fixture["seeded"], fixture["response"]) == (True, EXAMPLES["hdd_demo"]["scene_plan"])
    assert path.read_bytes() == (committed / "modeler" / path.name).read_bytes()


def test_the_dimension_table_is_the_one_the_template_names__modeler_3_3():
    """The pc_fan template names pc_fan_120.json: the file name is never guessed from the category."""
    tables = settings.DATA_ROOT / "templates" / "dimensions"
    for name, file in (("hdd_demo", "hdd_35.json"), ("pc_fan", "pc_fan_120.json")):
        ref, table = dimension_table(chain(name)["parts_list"])
        assert (ref, table) == (f"templates/dimensions/{file}", json.loads((tables / file).read_text()))


def test_no_template_or_a_template_without_a_table_gives_no_table__modeler_3_3():
    parts_list = chain()["parts_list"]
    template = next(source for source in parts_list["sources"] if source["kind"] == "template")
    template["ref"] = "templates/categories/usb_charger.json"  # its dimensions_ref is null
    assert dimension_table(parts_list) == (None, None)
    parts_list["sources"].remove(template)
    assert dimension_table(parts_list) == (None, None)


@pytest.mark.parametrize(
    "ref",
    ["schemas/examples/hdd_demo/parts_list.json", "templates/categories/../../fixtures/demo/inputs.json"],
)
def test_a_template_outside_templates_is_refused__modeler_3_3(ref):
    parts_list = chain()["parts_list"]
    next(source for source in parts_list["sources"] if source["kind"] == "template")["ref"] = ref
    with pytest.raises(TemplateError, match="is not a file in templates/categories/"):
        dimension_table(parts_list)


def test_the_request_names_what_the_plan_holds__modeler_6_3():
    lines = texts(chain())[-1].splitlines()
    assert lines[1:] == [
        "- One part for each PartsList part the steps use, with its PartsList id: pcb, lid, head_dock, "
        "vcm_top_plate, head_flex_block, platter_clamp, platter_1, head_arm, vcm_magnet_bottom",
        "- One part for each inventory item the steps animate, on the bench: inv_clock_movement, "
        "inv_fender_washers, inv_clock_hands, inv_aa_battery",
        "- One cached_asset part for each tool the tool table maps, with its asset_ref as its id: spudger, "
        "torx_screwdriver",
        "- PartsList parts that no step uses, which you may add as static context parts: spindle_motor, base",
        "- The envelope is 147 x 101.6 x 26.1 mm (w x h x d), from VerifiedProduct.product.dimensions_mm.",
    ]


def test_the_envelope_falls_back_to_the_table_and_may_be_missing__modeler_4_4():
    artifacts = chain()
    del artifacts["verified_product"]["product"]["dimensions_mm"]
    assert texts(artifacts)[-1].splitlines()[-1] == (
        "- The envelope is 147 x 101.6 x 26.1 mm (w x h x d), from the envelope of "
        "templates/dimensions/hdd_35.json."
    )
    assert rules.envelope(artifacts["verified_product"], None) is None
    inputs = rules.Inputs(artifacts["verified_product"], artifacts["parts_list"], artifacts["step_graph"])
    assert request.envelope_text(inputs).startswith("- No envelope applies")


def test_rewording_the_manual_keeps_the_request__modeler_6_3():
    artifacts = chain()
    before = texts(artifacts)
    for each in artifacts["step_graph"]["steps"]:
        each["instruction"] = "Reworded."
        each["warnings"] = ["Reworded."]
    assert texts(artifacts) == before
    artifacts["step_graph"]["steps"][1]["anim"]["vector_mm"] = [0, 0, 90]
    assert texts(artifacts) != before


def test_the_step_graph_the_manual_stores_gives_the_demo_request__modeler_6_3():
    """The Manual's output model stores [0, 0, 100] as [0.0, 0.0, 100.0]; the request must not change."""
    artifacts = chain()
    stored = Manual.model_validate(artifacts["step_graph"]).model_dump(mode="json", exclude_unset=True)
    assert stored["steps"][1]["anim"]["vector_mm"] == [0.0, 0.0, 100.0]
    before = texts(artifacts)
    artifacts["step_graph"] = tidy_step_graph(stored)
    assert texts(artifacts) == before


# Requirements 1, 2 and 3 on the examples


@pytest.mark.parametrize("name", CHAINS)
def test_every_example_plan_passes_every_rule__modeler_6_5(name):
    artifacts = chain(name)
    assert problems(artifacts) == []
    assert rules.tidy(artifacts["scene_plan"]) == artifacts["scene_plan"]
    validate("scene_plan", artifacts["scene_plan"])


# Requirement 1: what the plan holds


def test_a_part_the_steps_animate_must_be_in_the_plan__modeler_1_1_1_4():
    found = problems(without(chain(), "lid"))
    # The worker's wording (blender/scene_rules.py, camera_presets).
    assert "step 'teardown_01': anim target 'lid' is not a part of the scene plan" in found
    assert "step 'teardown_01': camera focus 'lid' is not a part of the scene plan" in found


def test_a_part_a_step_lists_must_be_in_the_plan__modeler_1_1():
    artifacts = chain()
    artifacts["step_graph"]["steps"][2]["parts"].append("spindle_motor")
    assert "step 'teardown_03': part 'spindle_motor' is not a part of the scene plan" in problems(
        without(artifacts, "spindle_motor")
    )


def test_static_context_parts_are_optional__modeler_1_3():
    artifacts = chain()
    plan = artifacts["scene_plan"]
    moved = {step["anim"]["target"] for step in artifacts["step_graph"]["steps"]}
    context = {"base", "spindle_motor"} | {
        each["id"] for each in plan["parts"] if each.get("parent") and each["id"] not in moved
    }
    # The casting floor, the motor, and the details that hang on a part: walls, screw heads, the label.
    assert {"base_wall_front", "lid_screw_1", "lid_label"} <= context
    for part_id in context:
        without(artifacts, part_id)
    assert problems(artifacts) == []


def test_each_mapped_tool_is_in_the_plan_and_no_other__modeler_2_2_2_3():
    found = problems(without(chain(), "torx_screwdriver"))
    assert any("tool part 'torx_screwdriver' in the plan" in problem for problem in found)
    fan = chain("pc_fan")
    fan["scene_plan"]["parts"].append(copy.deepcopy(part(chain(), "spudger")))
    assert "tool part 'spudger' is in the plan, but no step maps to it in the tool table" in problems(fan)


def test_an_inventory_item_no_step_uses_is_not_in_the_plan__modeler_1_2():
    artifacts = chain()
    extra = copy.deepcopy(part(artifacts, "inv_aa_battery")) | {"id": "inv_spare_battery"}
    artifacts["scene_plan"]["parts"].append(extra)
    assert "part 'inv_spare_battery' is an inventory item that no step of the StepGraph uses" in problems(
        artifacts
    )


def test_device_parts_are_shapes_and_tools_are_cached_assets__modeler_2_4():
    artifacts = chain()
    lid = part(artifacts, "lid")
    lid.update(shape="cached_asset", asset_ref="lid")
    del lid["dims"]
    spudger = part(artifacts, "spudger")
    spudger.update(shape="box", dims={"x": 10, "y": 120, "z": 6})
    del spudger["asset_ref"]
    found = rules.problems(artifacts["scene_plan"])
    assert any(
        problem.startswith("part 'lid': asset_ref 'lid' is not in the asset cache") for problem in found
    )
    assert "tool part 'spudger' is a cached_asset whose asset_ref is 'spudger'" in found


def test_a_shape_needs_the_dims_it_reads__modeler_3_1():
    artifacts = chain()
    del part(artifacts, "platter_1")["dims"]["inner_diameter"]
    assert "part 'platter_1': shape 'ring' needs 'inner_diameter' in its dims" in rules.problems(
        artifacts["scene_plan"]
    )


def test_sizes_come_from_the_dimension_table__modeler_3_2():
    artifacts = chain()
    part(artifacts, "platter_1")["dims"]["diameter"] = 97.0
    part(artifacts, "inv_fender_washers")["dims"]["thickness"] = 1.5
    found = problems(artifacts)
    assert (
        "part 'platter_1': dims diameter is 97.0, but the dimension table templates/dimensions/hdd_35.json "
        "gives 95.0; copy the table's sizes unchanged"
    ) in found
    assert any(problem.startswith("part 'inv_fender_washers': dims thickness is 1.5") for problem in found)
    speaker = chain("bluetooth_speaker")
    driver = part(speaker, "driver")
    driver["shape"] = "disc"
    assert any("is drawn as a disc, but the dimension table" in problem for problem in problems(speaker))


def test_a_parts_pieces_stay_inside_its_own_shape__modeler_3_5():
    artifacts = chain()
    arm = part(artifacts, "head_arm")  # a 60 x 12 x 3 box
    arm["pieces"] = [
        {"shape": "cylinder", "dims": {"diameter": 12.0, "thickness": 3.0}, "offset": [24.0, 0.0, 0.0]},
        {"shape": "box", "dims": {"x": 48.0, "y": 7.0, "z": 2.0, "corner_radius": 3.5}, "offset": [-6, 0, 0]},
    ]
    assert problems(artifacts) == []
    arm["pieces"][0]["dims"]["diameter"] = 13.0
    arm["pieces"][1]["offset"] = [-7.0, 0.0, 0.0]
    assert problems(artifacts) == [
        "part 'head_arm', piece 1 reaches 0.5 mm outside the part's own box; make the piece smaller or move "
        "its offset so that it stays inside the part's dims",
        "part 'head_arm', piece 2 reaches 1.0 mm outside the part's own box; make the piece smaller or move "
        "its offset so that it stays inside the part's dims",
    ]


def test_a_rounded_corner_fits_its_box_and_a_piece_has_the_dims_it_reads__modeler_3_4_3_5():
    artifacts = chain()
    part(artifacts, "vcm_top_plate")["dims"]["corner_radius"] = 15.5  # the plate is 40 x 30
    part(artifacts, "spindle_motor")["dims"]["corner_radius"] = 2.0
    part(artifacts, "head_arm")["pieces"] = [{"shape": "ring", "dims": {"diameter": 12.0, "thickness": 3.0}}]
    part(artifacts, "spudger")["pieces"] = [{"shape": "box", "dims": {"x": 1.0, "y": 1.0, "z": 1.0}}]
    assert problems(artifacts) == [
        "part 'spindle_motor': corner_radius is for a box or plate, not a cylinder",
        "part 'vcm_top_plate': corner_radius 15.5 is more than half of its shorter side, 30.0",
        "part 'head_arm', piece 1: shape 'ring' needs 'inner_diameter' in its dims",
        "tool part 'spudger' is a cached_asset and takes no pieces",
    ]


def test_tidy_drops_the_nulls_of_a_piece__modeler_6_2():
    plan = chain()["scene_plan"]
    part({"scene_plan": plan}, "head_arm")["pieces"] = [
        {"shape": "box", "dims": {"x": 60.0, "y": 12.0, "z": 3.0, "diameter": None}, "offset": None}
    ]
    part({"scene_plan": plan}, "lid")["pieces"] = None
    tidied = rules.tidy(plan)
    assert part({"scene_plan": tidied}, "head_arm")["pieces"] == [
        {"shape": "box", "dims": {"x": 60.0, "y": 12.0, "z": 3.0}}
    ]
    assert "pieces" not in part({"scene_plan": tidied}, "lid")


# Requirement 2: the envelope


def test_a_device_part_outside_the_envelope_is_reported__modeler_4_1():
    artifacts = chain()
    part(artifacts, "lid")["position"] = [0, 0, 30.0]
    # The worker's wording (blender/scene_rules.py, check_envelope).
    assert problems(artifacts) == [
        "part 'lid' is more than 10% outside the device envelope 147.0 x 101.6 x 26.1 mm: it spans "
        "[-73.5, -50.8, 29.25] to [73.5, 50.8, 30.75]"
    ]


BAKED = json.loads((Path(settings.FIXTURES_ROOT) / "demo" / "model" / "manifest.json").read_text())


@pytest.mark.parametrize(
    "baked", [entry for entry in BAKED["parts"] if entry["id"] not in rules.TOOL_PARTS], ids=lambda e: e["id"]
)
def test_a_part_is_measured_as_blender_measured_the_demo__modeler_4_1(baked):
    """The boxes in the baked demo manifest come from Blender (fixtures/demo/model/). They include the arm
    turned 25 degrees about Z, the clock movement turned -20 degrees and the battery laid on its side."""
    box = rules.bounding_box(part(chain(), baked["id"]))
    for end in ("min", "max"):
        assert box[end] == pytest.approx(baked["bbox_mm"][end], abs=1e-3)


def test_a_part_turned_out_of_the_envelope_is_reported__modeler_4_1():
    """Turned 90 degrees about X, the arm's 12 mm width stands up: still inside. About Y, its 60 mm length
    stands up and leaves the 26.1 mm deep drive."""
    artifacts = chain()
    part(artifacts, "head_arm")["rotation_deg"] = [90, 0, 0]
    assert problems(artifacts) == []
    part(artifacts, "head_arm")["rotation_deg"] = [0, 90, 0]
    assert any(
        problem.startswith("part 'head_arm' is more than 10% outside") for problem in problems(artifacts)
    )


def test_tools_and_inventory_items_on_the_bench_are_exempt__modeler_4_3():
    artifacts = chain()
    part(artifacts, "inv_clock_movement")["position"] = [400, -400, 8]
    part(artifacts, "torx_screwdriver")["position"] = [-400, 0, 13.5]
    assert problems(artifacts) == []


# Requirement 3: part ids are node names


@pytest.mark.parametrize("bad", ["Lid", "lid-plate", "2lid", "l" * 64, "lid plate"])
def test_a_part_id_that_cannot_be_a_node_name_is_reported__modeler_5_2(bad):
    artifacts = chain()
    part(artifacts, "base")["id"] = bad
    assert any(
        problem.startswith(f"part id {bad!r} cannot be a node name") for problem in problems(artifacts)
    )


def test_a_repeated_id_and_a_broken_parent_are_reported_in_the_workers_words__modeler_5_1_5_3():
    artifacts = chain()
    artifacts["scene_plan"]["parts"].append(copy.deepcopy(part(artifacts, "base")))
    part(artifacts, "head_flex_block")["parent"] = "head_rail"
    found = rules.problems(artifacts["scene_plan"])
    assert "part id 'base' appears more than once in the scene plan" in found
    assert "parent 'head_rail' of part 'head_flex_block' is not in the plan" in found
    artifacts = chain()
    part(artifacts, "head_arm")["parent"] = "head_flex_block"
    assert any(problem.endswith("is its own ancestor") for problem in rules.problems(artifacts["scene_plan"]))


# Requirement 5: the pre-baked demo scene


def test_the_demo_scene_is_baked_with_the_demo_fixtures__modeler_8_1():
    """Invariant 8: every plan part appears exactly once in the manifest, and every step appears in it."""
    model = Path(settings.FIXTURES_ROOT) / "demo" / "model"
    manifest = json.loads((model / "manifest.json").read_text())
    for key in ("glb_key", "exploded_glb_key", "usdz_key", "thumbnail_key"):
        assert (model / manifest[key]).is_file()
    artifacts = chain()
    assert sorted(entry["id"] for entry in manifest["parts"]) == sorted(
        each["id"] for each in artifacts["scene_plan"]["parts"]
    )
    assert [entry["id"] for entry in manifest["steps"]] == [
        each["id"] for each in artifacts["step_graph"]["steps"]
    ]


# A broken answer: replayed, it fails the stage; live, it gets the repair retry


def test_a_replayed_answer_that_breaks_a_rule_fails_the_stage__modeler_6_1(settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    artifacts = chain()
    broken = without(copy.deepcopy(artifacts), "lid").pop("scene_plan")
    del artifacts["scene_plan"]
    llm.seed(llm.make_call("modeler", prompt_inputs(Job(replay=True), artifacts), Plan), broken)
    with pytest.raises(ValidationError, match="anim target 'lid' is not a part of the scene plan"):
        run(Job(replay=True), artifacts)


class ParsingClient:
    """Stands in for the SDK client: messages.parse returns each JSON answer as the text of the response, and
    the provider validates it with the output model once it has read the stop reason. It keeps the keyword
    arguments of every call."""

    def __init__(self, *answers: dict[str, Any]) -> None:
        self.answers = list(answers)
        self.calls: list[dict[str, Any]] = []
        self.messages = self

    def parse(self, **params: Any) -> Any:
        self.calls.append(params)
        text = json.dumps(self.answers.pop(0))

        class Response:
            content = [SimpleNamespace(type="text", text=text)]
            model = "claude-sonnet-5-5"
            stop_reason = "end_turn"
            usage = Usage()

        return Response()


def test_a_live_answer_that_breaks_a_rule_gets_the_repair_retry__modeler_6_1(settings, monkeypatch):
    artifacts = chain()
    expected = artifacts.pop("scene_plan")
    broken = copy.deepcopy(expected)
    next(each for each in broken["parts"] if each["id"] == "lid")["position"] = [0, 0, 30.0]
    client = ParsingClient(broken, expected)
    settings.LLM_PROVIDER = "bedrock"
    monkeypatch.setattr(providers, "make_client", lambda call: client)
    assert run(Job(replay=False), artifacts) == {"scene_plan": expected}
    assert len(client.calls) == 2
    assert "part 'lid' is more than 10% outside" in client.calls[1]["messages"][0]["content"][-1]["text"]


# Properties


optional_nulls = st.lists(
    st.sampled_from([*rules.PART_NOT_NULL, *(f"dims.{key}" for key in rules.SIZE_KEYS)])
)


@hypothesis_settings(max_examples=40, deadline=None)
@given(
    name=st.sampled_from(CHAINS),
    picks=st.lists(st.tuples(st.integers(0, 30), optional_nulls), max_size=6),
    export=st.lists(st.sampled_from(rules.EXPORT_NOT_NULL)),
)
def test_tidy_drops_only_the_nulls_the_schema_forbids__modeler_6_2(name, picks, export):
    example = chain(name)["scene_plan"]
    answer = copy.deepcopy(example)
    for index, fields in picks:
        chosen = answer["parts"][index % len(answer["parts"])]
        for field in fields:
            holder, key = (chosen.get("dims"), field[5:]) if field.startswith("dims.") else (chosen, field)
            if holder is not None and key not in holder:
                holder[key] = None
    for key in export:
        answer["export"].setdefault(key, None)
    assert rules.tidy(answer) == example
    validate("scene_plan", rules.tidy(answer))


@hypothesis_settings(max_examples=40, deadline=None)
@given(name=st.sampled_from(CHAINS), at=st.integers(0, 30))
def test_every_part_id_is_unique__modeler_5_1(name, at):
    artifacts = chain(name)
    parts = artifacts["scene_plan"]["parts"]
    repeated = copy.deepcopy(parts[at % len(parts)])
    parts.insert(at % (len(parts) + 1), repeated)
    assert f"part id {repeated['id']!r} appears more than once in the scene plan" in problems(artifacts)


used_ids = [
    (name, part_id)
    for name in CHAINS
    for part_id in sorted(
        {
            each["anim"]["target"]
            for each in EXAMPLES[name]["step_graph"]["steps"]
            if each["anim"]["target"] in {p["id"] for p in EXAMPLES[name]["scene_plan"]["parts"]}
        }
    )
]


@hypothesis_settings(max_examples=40, deadline=None)
@given(pick=st.sampled_from(used_ids))
def test_every_anim_target_is_in_the_plan__modeler_1_4(pick):
    name, part_id = pick
    artifacts = without(chain(name), part_id)
    assert any(
        f"anim target {part_id!r} is not a part of the scene plan" in problem
        for problem in problems(artifacts)
    )


@hypothesis_settings(max_examples=60, deadline=None)
@given(
    name=st.sampled_from(CHAINS),
    at=st.integers(0, 30),
    key=st.sampled_from(rules.SIZE_KEYS),
    value=st.floats(max_value=0, allow_nan=False),
)
def test_every_dims_is_positive__modeler_3_1(name, at, key, value):
    artifacts = chain(name)
    shaped = [each for each in artifacts["scene_plan"]["parts"] if "dims" in each]
    shaped[at % len(shaped)]["dims"][key] = value
    with pytest.raises(ValidationError, match="greater than 0"):
        Plan.model_validate(artifacts["scene_plan"])


directions = st.tuples(*[st.floats(-1, 1, allow_nan=False)] * 3).filter(lambda v: max(map(abs, v)) > 0.1)


@hypothesis_settings(max_examples=60, deadline=None)
@given(name=st.sampled_from(CHAINS), at=st.integers(0, 30), direction=directions, bench=st.booleans())
def test_a_device_part_moved_far_away_leaves_the_envelope_and_a_bench_item_never__modeler_4_1_4_3(
    name, at, direction, bench
):
    """A move of three times the envelope's largest side takes any device part out of it."""
    artifacts = chain(name)
    parts = [each for each in artifacts["scene_plan"]["parts"] if rules.is_bench_item(each) is bench]
    if not parts:
        return
    moved = parts[at % len(parts)]
    size = rules.envelope(artifacts["verified_product"], None)
    assert size is not None
    far = 3 * max(size) / max(map(abs, direction))
    moved["position"] = [p + far * d for p, d in zip(moved["position"], direction, strict=True)]
    outside = any(
        problem.startswith(f"part {moved['id']!r} is more than 10%") for problem in problems(artifacts)
    )
    assert outside is not bench


TOOL_CASES = [
    ("screwdriver_spin", "Torx T8", "torx_screwdriver"),
    ("screwdriver_spin", "small TORX set", "torx_screwdriver"),
    ("screwdriver_spin", "Phillips #2 screwdriver", None),
    ("screwdriver_spin", None, None),
    ("spudger_pry", "plastic opening pick", "spudger"),
    ("spudger_pry", "spudger", "spudger"),
    ("spudger_pry", "   ", None),
    ("spudger_pry", None, None),
    ("none", "Torx T8", None),
    (None, "spudger", None),
]


@pytest.mark.parametrize(("tool_anim", "tool", "expected"), TOOL_CASES)
def test_the_tool_table__modeler_2_1(tool_anim, tool, expected):
    anim = {"target": "lid", "type": "none"} | ({"tool_anim": tool_anim} if tool_anim else {})
    assert rules.tool_part({"tool": tool, "anim": anim}) == expected


@hypothesis_settings(max_examples=60, deadline=None)
@given(name=st.sampled_from(CHAINS), at=st.integers(0, 30), case=st.sampled_from(TOOL_CASES))
def test_a_mapped_tool_is_always_in_the_plan_and_an_unmapped_one_never__modeler_2_2_2_3(name, at, case):
    tool_anim, tool, expected = case
    artifacts = chain(name)
    steps = artifacts["step_graph"]["steps"]
    for each in steps:  # no step maps a tool, except the one drawn
        each["anim"].pop("tool_anim", None)
    chosen = steps[at % len(steps)]
    chosen["tool"] = tool
    if tool_anim:
        chosen["anim"]["tool_anim"] = tool_anim
    found = problems(artifacts)
    for tool_id in sorted(rules.TOOL_PARTS):
        in_plan = any(each["id"] == tool_id for each in artifacts["scene_plan"]["parts"])
        missing = any(f"needs the tool part {tool_id!r}" in problem for problem in found)
        unmapped = f"tool part {tool_id!r} is in the plan, but no step maps to it in the tool table" in found
        assert missing is (tool_id == expected and not in_plan)
        assert unmapped is (tool_id != expected and in_plan)


@hypothesis_settings(max_examples=60, deadline=None)
@given(bad=st.text(min_size=1, max_size=70).filter(lambda text: not rules.NODE_NAME.fullmatch(text)))
def test_an_id_that_is_not_a_node_name_is_always_reported__modeler_5_2(bad):
    artifacts = chain()
    part(artifacts, "base")["id"] = bad
    assert any(
        problem.startswith(f"part id {bad!r} cannot be a node name") for problem in problems(artifacts)
    )
