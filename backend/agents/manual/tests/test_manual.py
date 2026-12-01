"""The Manual stage (docs/kiro-inputs/manual.md, requirements 1 to 6, and its properties).

Expected values come from the requirements and from the hand-written example chains in schemas/examples/:
the demo drive (hdd_demo), the USB fan (pc_fan) and the speaker with an amplifier board (bluetooth_speaker).
Requirement 7 and invariant 5 are checks.py's, built separately, and are not tested here.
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
from agents.manual import request, rules
from agents.manual.run import Manual, prompt_inputs, run
from jobs.models import Job
from jobs.validation import validate

CHAINS = ("hdd_demo", "pc_fan", "bluetooth_speaker")
READS = ("parts_list", "chosen_build", "safety_report", "user_inventory")
DEVICE_WIPE = (
    "If the drive still works, overwrite the whole drive with a disk-wipe program before you take it apart; "
    "deleting files or a quick format leaves the data readable."
)


def load(name: str, kind: str) -> Any:
    return json.loads((settings.DATA_ROOT / "schemas" / "examples" / name / f"{kind}.json").read_text())


EXAMPLES = {name: {kind: load(name, kind) for kind in (*READS, "step_graph")} for name in CHAINS}


def chain(name: str = "hdd_demo") -> dict[str, Any]:
    """A fresh copy of one example chain: the four inputs and the StepGraph."""
    return copy.deepcopy(EXAMPLES[name])


def inputs_of(artifacts: dict[str, Any]) -> rules.Inputs:
    return rules.Inputs(*(artifacts[kind] for kind in READS))


def problems(artifacts: dict[str, Any]) -> list[str]:
    return rules.problems(artifacts["step_graph"], inputs_of(artifacts))


def step(artifacts: dict[str, Any], step_id: str) -> dict[str, Any]:
    return next(each for each in artifacts["step_graph"]["steps"] if each["id"] == step_id)


def add_teardown_step(artifacts: dict[str, Any], part: str, anim_type: str = "translate") -> str:
    """Append a teardown step that takes `part` out, after the last teardown step; renumber n."""
    steps = artifacts["step_graph"]["steps"]
    at = max(index for index, each in enumerate(steps) if each["phase"] == "teardown") + 1
    step_id = f"teardown_{at + 1:02d}"
    anim = {"target": part, "type": anim_type} | (
        {"vector_mm": [0, 0, 50]} if anim_type == "translate" else {}
    )
    steps.insert(
        at,
        {
            "id": step_id,
            "n": at + 1,
            "phase": "teardown",
            "title": f"Take out {part}",
            "action": "remove",
            "parts": [part],
            "tool": None,
            "instruction": "Lift it out.",
            "warnings": [],
            "depends_on": [],
            "anim": anim,
            "camera": {"focus": part, "angle": "close"},
        },
    )
    for number, each in enumerate(steps, start=1):
        each["n"] = number
    return step_id


def mentions(found: list[str], *words: str) -> bool:
    return any(all(word in problem for word in words) for problem in found)


# The demo job and the request


def test_the_demo_job_replays_the_seeded_example__manual_1():
    """The committed seeded fixture (`seed_fixture manual`) is the demo's answer."""
    artifacts = chain()
    expected = artifacts.pop("step_graph")
    assert run(Job(replay=True), artifacts) == {"step_graph": expected}


def test_the_committed_fixture_is_the_one_seed_fixture_writes__manual_1(settings, tmp_path):
    """Rerun `seed_fixture manual` after a change to the prompt, the output model or the demo's inputs."""
    committed = Path(settings.FIXTURES_ROOT)
    settings.FIXTURES_ROOT = tmp_path
    call_command("seed_fixture", "manual")
    (path,) = tmp_path.rglob("*.json")
    fixture = json.loads(path.read_text())
    assert (fixture["seeded"], fixture["response"]) == (True, EXAMPLES["hdd_demo"]["step_graph"])
    assert path.read_bytes() == (committed / "manual" / path.name).read_bytes()


def test_the_request_holds_the_four_artifacts_then_the_salvage_plan__manual_1():
    artifacts = chain()
    texts = [
        block.text for block in prompt_inputs(Job(replay=True), artifacts) if isinstance(block, llm.Text)
    ]
    assert len(texts) == 5
    for text, (heading, kind) in zip(texts, request.ARTIFACTS, strict=False):
        title, body = text.split(":\n", 1)
        assert (title, json.loads(body)) == (heading, artifacts[kind])
    assert texts[4].splitlines()[1:5] == [
        "- Parts the build uses. Free each one, or use it in place and list it in the build steps: platter_1",
        "- Other parts to take out, because a cited source shows how: pcb, lid, head_dock, vcm_top_plate, "
        "head_flex_block, platter_clamp, head_arm, vcm_magnet_bottom",
        "- Parts that may come out only because they are on the access path of a part above: none",
        "- Parts that stay in the device: spindle_motor, base",
    ]


def test_the_request_is_the_same_whatever_the_key_order_or_number_form__manual_1():
    """A payload read back from the database may have reordered keys or 8.0 for 8; the key stays."""
    artifacts = chain()
    shuffled = {kind: json.loads(json.dumps(payload, sort_keys=True)) for kind, payload in artifacts.items()}
    shuffled["chosen_build"]["idea"]["difficulty"] = 2.0
    shuffled["parts_list"]["parts"][0]["qty"] = 1.0
    assert prompt_inputs(Job(replay=True), shuffled) == prompt_inputs(Job(replay=True), artifacts)


# Requirement 1: the salvage plan


def test_the_demo_plan_frees_the_platter_takes_out_the_cited_parts_and_keeps_the_rest__manual_1():
    """The demo expectation of manual.md: the spindle motor and the base casting stay in the drive."""
    artifacts = chain()
    plan = rules.salvage_plan(artifacts["parts_list"], artifacts["chosen_build"], artifacts["safety_report"])
    assert plan.build == ("platter_1",)
    assert plan.take_out == (
        "pcb",
        "lid",
        "head_dock",
        "vcm_top_plate",
        "head_flex_block",
        "platter_clamp",
        "head_arm",
        "vcm_magnet_bottom",
    )
    assert (plan.in_the_way, plan.stay) == ((), ("spindle_motor", "base"))
    # Steps 1, 2, 3, 6 and 7 free the platter; 4, 5, 8, 9 and 10 take out the other cited parts.
    assert rules.removed_parts(artifacts["step_graph"]["steps"]) == {
        "lid": "teardown_02",
        "head_dock": "teardown_03",
        "vcm_top_plate": "teardown_04",
        "head_flex_block": "teardown_05",
        "platter_clamp": "teardown_06",
        "platter_1": "teardown_07",
        "head_arm": "teardown_08",
        "vcm_magnet_bottom": "teardown_09",
        "pcb": "teardown_10",
    }


def test_the_other_examples_plans__manual_1():
    fan = chain("pc_fan")
    plan = rules.salvage_plan(fan["parts_list"], fan["chosen_build"], fan["safety_report"])
    # The plug's source is the user's photo, a cited source; frame, impeller and lead are the build's.
    assert plan.build == ("fan_frame", "fan_impeller", "fan_lead")
    assert (plan.take_out, plan.stay) == (("fan_connector",), ())
    speaker = chain("bluetooth_speaker")
    plan = rules.salvage_plan(speaker["parts_list"], speaker["chosen_build"], speaker["safety_report"])
    # Only the template lists the speaker's parts; the cell and the board come out as they are in the way.
    assert (plan.take_out, plan.in_the_way, plan.stay) == ((), ("battery", "main_pcb"), ())
    assert plan.forbidden == ("battery",)


@pytest.mark.parametrize("name", CHAINS)
def test_every_example_chain_passes_every_rule__manual_1_to_6(name):
    artifacts = chain(name)
    assert problems(artifacts) == []
    assert rules.tidy(artifacts["step_graph"]) == artifacts["step_graph"]
    validate("step_graph", artifacts["step_graph"])


def test_a_cited_part_that_no_step_takes_out_is_reported__manual_1():
    artifacts = chain()
    step(artifacts, "teardown_10")["anim"] = {"target": "pcb", "type": "none"}
    assert mentions(problems(artifacts), "'pcb'", "cited source")


def test_taking_out_a_part_only_the_template_lists_is_reported__manual_1():
    for part in ("spindle_motor", "base"):
        artifacts = chain()
        step_id = add_teardown_step(artifacts, part)
        assert mentions(problems(artifacts), step_id, f"{part!r}", "only the category template lists")


def test_a_part_the_build_uses_is_freed_or_used_in_place__manual_1():
    artifacts = chain()
    artifacts["chosen_build"]["idea"]["parts_used"].append("spindle_motor")
    assert mentions(problems(artifacts), "the build uses 'spindle_motor'")
    # Used in place: it stays in the base casting, and a build step says so.
    step(artifacts, "build_06")["parts"].append("spindle_motor")
    assert not mentions(problems(artifacts), "the build uses 'spindle_motor'")


def test_a_forbidden_part_comes_out_only_when_it_is_in_the_way__manual_1():
    artifacts = chain()
    artifacts["safety_report"]["forbidden_parts"] = ["pcb"]
    assert mentions(problems(artifacts), "teardown_10", "'pcb'", "forbidden part")
    plan = rules.salvage_plan(artifacts["parts_list"], artifacts["chosen_build"], artifacts["safety_report"])
    assert "pcb" not in plan.take_out
    # The lid is on the access path of every part inside the drive, so it still comes out.
    artifacts = chain()
    artifacts["safety_report"]["forbidden_parts"] = ["lid"]
    assert problems(artifacts) == []


def test_build_steps_never_use_a_forbidden_part__manual_1():
    artifacts = chain()
    artifacts["safety_report"]["forbidden_parts"] = ["platter_1"]
    found = problems(artifacts)
    for step_id in ("build_01", "build_02", "build_03", "build_04", "build_06"):
        assert mentions(found, f"build step {step_id!r} uses 'platter_1'")
    assert not mentions(found, "build step 'build_05'")


def test_a_step_names_only_parts_and_inventory_items__manual_1():
    artifacts = chain()
    step(artifacts, "build_03")["parts"].append("rubber_band")
    assert mentions(problems(artifacts), "build_03", "'rubber_band'", "neither a PartsList part")


def test_teardown_steps_come_first_and_are_numbered_in_order__manual_1():
    artifacts = chain()
    steps = artifacts["step_graph"]["steps"]
    steps[9], steps[10] = steps[10], steps[9]
    found = rules.problems(artifacts["step_graph"])
    assert mentions(found, "teardown step 'teardown_10' comes after build step 'build_01'")
    assert mentions(found, "'build_01' has n 11")
    artifacts = chain()
    step(artifacts, "build_02")["id"] = "build_01"
    step(artifacts, "teardown_03")["phase"] = "build"
    found = rules.problems(artifacts["step_graph"])
    assert mentions(found, "step id 'build_01' appears more than once")
    assert mentions(found, "'teardown_03' is a build step")


# Requirement 2: block_part targets


def test_a_block_part_target_is_never_moved_and_the_parts_behind_it_stay__manual_2():
    artifacts = chain()
    artifacts["safety_report"]["findings"].append(
        {
            "target": "head_arm",
            "hazard_class": "beryllium_oxide",
            "outcome": "block_part",
            "required_step": "Leave it intact.",
            "origin": "rule",
        }
    )
    artifacts["safety_report"]["forbidden_parts"] = ["head_arm"]
    plan = rules.salvage_plan(artifacts["parts_list"], artifacts["chosen_build"], artifacts["safety_report"])
    assert (plan.blocked, plan.behind_blocked) == (("head_arm",), ("vcm_magnet_bottom", "base"))
    assert "vcm_magnet_bottom" not in plan.take_out + plan.in_the_way
    found = problems(artifacts)
    assert mentions(found, "teardown_08", "'head_arm', a block_part target")
    assert mentions(found, "teardown_09", "'vcm_magnet_bottom'", "goes through a block_part target")
    # Showing the arm where it stays moves nothing, and is allowed.
    step(artifacts, "teardown_08")["anim"] = {"target": "head_arm", "type": "none"}
    assert not mentions(problems(artifacts), "moves 'head_arm'")


# Requirement 3: required steps whose target is the whole device


def test_a_device_wide_required_step_goes_on_the_first_step__manual_3():
    artifacts = chain()
    step(artifacts, "teardown_01")["warnings"] = []
    assert DEVICE_WIPE in step(artifacts, "teardown_10")["warnings"]
    assert mentions(problems(artifacts), "'teardown_01'", "device-wide safety step")


# Requirement 4: sizes come from a spec, or the step says to measure


def test_a_thread_size_comes_from_a_spec_or_the_step_says_to_measure__manual_4():
    artifacts = chain()
    build_02 = step(artifacts, "build_02")
    build_02["instruction"] = build_02["instruction"].replace("M8", "M6")
    assert mentions(problems(artifacts), "build_02", "M6", "no UserInventory spec")
    build_02["instruction"] += " If your kit says nothing, measure the shaft with a ruler."
    assert problems(artifacts) == []
    artifacts = chain()
    for extra in artifacts["user_inventory"]["extras"]:
        extra["spec"] = extra.get("spec", "").replace("M8", "metric")
    assert mentions(problems(artifacts), "build_02", "M8")


# Requirement 5: anim blocks


@pytest.mark.parametrize(
    ("step_id", "anim", "complaint"),
    [
        ("teardown_02", {"target": "lid", "type": "translate"}, "a translate needs a non-zero vector_mm"),
        ("teardown_02", {"target": "lid", "type": "translate", "vector_mm": [0, 0, 0]}, "a translate needs"),
        ("build_04", {"target": "inv_clock_movement", "type": "rotate", "angle_deg": 20}, "a rotate needs"),
        ("build_04", {"target": "inv_clock_movement", "type": "rotate", "axis": [0, 0, 1]}, "a rotate needs"),
        ("build_05", {"target": "inv_aa_battery", "type": "fade_in"}, "anim target 'inv_aa_battery' is not"),
    ],
)
def test_each_anim_says_what_moves_and_how__manual_5(step_id, anim, complaint):
    artifacts = chain()
    step(artifacts, step_id)["anim"] = anim
    assert mentions(rules.problems(artifacts["step_graph"]), step_id, complaint)


# Requirement 6: cameras


def test_each_camera_looks_at_one_of_its_steps_parts__manual_6():
    artifacts = chain()
    step(artifacts, "teardown_01")["camera"]["focus"] = "base"
    assert mentions(rules.problems(artifacts["step_graph"]), "teardown_01", "camera focus 'base'")


# A broken answer: replayed, it fails the stage; live, it gets the repair retry


def broken_example() -> dict[str, Any]:
    artifacts = chain()
    step(artifacts, "teardown_10")["anim"] = {"target": "pcb", "type": "none"}
    return artifacts["step_graph"]


def test_a_replayed_answer_that_breaks_a_rule_fails_the_stage__manual_1(settings, tmp_path):
    settings.FIXTURES_ROOT = tmp_path
    artifacts = chain()
    del artifacts["step_graph"]
    llm.seed(llm.make_call("manual", prompt_inputs(Job(replay=True), artifacts), Manual), broken_example())
    with pytest.raises(ValidationError, match="'pcb' has a cited source"):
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
            model = "claude-opus-5-5"
            stop_reason = "end_turn"
            usage = Usage()

        return Response()


def test_a_live_answer_that_breaks_a_rule_gets_the_repair_retry__manual_1(settings, monkeypatch):
    artifacts = chain()
    expected = artifacts.pop("step_graph")
    client = ParsingClient(broken_example(), expected)
    settings.LLM_PROVIDER = "anthropic"
    monkeypatch.setattr(providers, "make_client", lambda call: client)
    assert run(Job(replay=False), artifacts) == {"step_graph": expected}
    assert len(client.calls) == 2
    repair = client.calls[1]["messages"][0]["content"][-1]["text"]
    assert "'pcb' has a cited source" in repair


# Properties


optional_nulls = st.lists(
    st.sampled_from(rules.STEP_NOT_NULL + tuple(f"anim.{k}" for k in rules.ANIM_NOT_NULL))
)


@hypothesis_settings(max_examples=40, deadline=None)
@given(
    name=st.sampled_from(CHAINS), picks=st.lists(st.tuples(st.integers(0, 30), optional_nulls), max_size=6)
)
def test_tidy_drops_only_the_nulls_the_schema_forbids__manual_5(name, picks):
    """An answer with explicit nulls in optional fields becomes the example again; the schema accepts it."""
    example = chain(name)["step_graph"]
    answer = copy.deepcopy(example)
    for index, fields in picks:
        chosen = answer["steps"][index % len(answer["steps"])]
        for field in fields:
            holder, key = (chosen["anim"], field[5:]) if field.startswith("anim.") else (chosen, field)
            if key not in holder:
                holder[key] = None
    assert rules.tidy(answer) == example
    validate("step_graph", rules.tidy(answer))


@st.composite
def flagged_chains(draw: st.DrawFn) -> dict[str, Any]:
    """An example chain with random forbidden parts and random block_part targets."""
    artifacts = chain(draw(st.sampled_from(CHAINS)))
    ids = [part["id"] for part in artifacts["parts_list"]["parts"]]
    report = artifacts["safety_report"]
    report["forbidden_parts"] = draw(st.lists(st.sampled_from(ids), unique=True))
    for target in draw(st.lists(st.sampled_from(ids), unique=True, max_size=2)):
        report["findings"].append(
            {
                "target": target,
                "hazard_class": "mains_psu_internal",
                "outcome": "block_part",
                "required_step": "Reuse only as a sealed unit.",
                "origin": "rule",
            }
        )
    return artifacts


@hypothesis_settings(max_examples=80, deadline=None)
@given(artifacts=flagged_chains())
def test_salvage_never_takes_out_a_forbidden_part_or_one_behind_a_block__manual_1(artifacts):
    parts = artifacts["parts_list"]["parts"]
    plan = rules.salvage_plan(artifacts["parts_list"], artifacts["chosen_build"], artifacts["safety_report"])
    groups = (plan.build, plan.take_out, plan.in_the_way, plan.stay)
    assert sorted(part for group in groups for part in group) == sorted(part["id"] for part in parts)
    skipped = set(plan.forbidden) | set(plan.blocked) | set(plan.behind_blocked)
    assert not set(plan.take_out) & skipped
    assert not set(plan.in_the_way) & (set(plan.blocked) | set(plan.behind_blocked))
    for part in parts:
        if set(part["access_path"]) & set(plan.blocked):
            assert part["id"] in plan.behind_blocked
        if part["id"] in plan.in_the_way:
            reached = set(plan.build) | set(plan.take_out)
            assert any(part["id"] in other["access_path"] for other in parts if other["id"] in reached)


@hypothesis_settings(max_examples=30, deadline=None)
@given(part=st.sampled_from(["spindle_motor", "base"]), anim_type=st.sampled_from(rules.REMOVING))
def test_taking_out_a_part_that_stays_is_always_reported__manual_1(part, anim_type):
    """No teardown step takes out a part that only the template lists and that is in nobody's way."""
    artifacts = chain()
    step_id = add_teardown_step(artifacts, part, anim_type)
    assert mentions(problems(artifacts), step_id, f"{part!r}")


build_parts = [
    (name, part)
    for name in CHAINS
    for part in sorted(
        {
            part
            for each in EXAMPLES[name]["step_graph"]["steps"]
            if each["phase"] == "build"
            for part in each["parts"]
            if not part.startswith("inv_")
        }
    )
]


@hypothesis_settings(max_examples=40, deadline=None)
@given(pick=st.sampled_from(build_parts))
def test_a_forbidden_part_in_a_build_step_is_always_reported__manual_1(pick):
    name, part = pick
    artifacts = chain(name)
    artifacts["safety_report"]["forbidden_parts"].append(part)
    found = problems(artifacts)
    for each in artifacts["step_graph"]["steps"]:
        if each["phase"] == "build" and part in each["parts"]:
            assert mentions(found, f"build step {each['id']!r} uses {part!r}")


@hypothesis_settings(max_examples=60, deadline=None)
@given(diameter=st.integers(2, 30), at=st.integers(0, 5))
def test_a_thread_size_no_spec_gives_is_reported__manual_4(diameter, at):
    """The demo inventory's specs give one thread, M8."""
    artifacts = chain()
    builds = [each for each in artifacts["step_graph"]["steps"] if each["phase"] == "build"]
    builds[at]["instruction"] += f" Fit the M{diameter} nut."
    assert mentions(problems(artifacts), builds[at]["id"], f"M{diameter},") is (diameter != 8)


vectors = st.lists(st.sampled_from([0, 0, 0, -40, 2.5, 100]), min_size=3, max_size=3)


@hypothesis_settings(max_examples=60, deadline=None)
@given(name=st.sampled_from(CHAINS), at=st.integers(0, 30), vector=vectors, rotate=st.booleans())
def test_a_translate_or_rotate_that_moves_nothing_is_reported__manual_5(name, at, vector, rotate):
    artifacts = chain(name)
    chosen = artifacts["step_graph"]["steps"][at % len(artifacts["step_graph"]["steps"])]
    target = chosen["anim"]["target"]
    if rotate:
        chosen["anim"] = {"target": target, "type": "rotate", "axis": vector, "angle_deg": 90}
    else:
        chosen["anim"] = {"target": target, "type": "translate", "vector_mm": vector}
    complaint = "a rotate needs" if rotate else "a translate needs"
    assert mentions(rules.problems(artifacts["step_graph"]), chosen["id"], complaint) is (vector == [0, 0, 0])


@hypothesis_settings(max_examples=60, deadline=None)
@given(name=st.sampled_from(CHAINS), at=st.integers(0, 30), data=st.data())
def test_a_camera_on_a_part_the_step_does_not_touch_is_reported__manual_6(name, at, data):
    artifacts = chain(name)
    chosen = artifacts["step_graph"]["steps"][at % len(artifacts["step_graph"]["steps"])]
    elsewhere = [part["id"] for part in artifacts["parts_list"]["parts"] if part["id"] not in chosen["parts"]]
    chosen["camera"]["focus"] = data.draw(st.sampled_from(elsewhere))
    assert mentions(rules.problems(artifacts["step_graph"]), chosen["id"], "camera focus")
