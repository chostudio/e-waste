"""manage.py seed_fixture <stage>: store the demo's hand-written answer as a stage's fixture (SLICE.md, S2).

It computes the canonical request the stage makes in the demo job and stores the stage's file from
schemas/examples/hdd_demo/ as the answer, marked "seeded": true. A seeded fixture is not a model answer. It
never replaces a fixture recorded from a live call; recording one later for the same key replaces the seeded
one.
"""

from importlib import import_module
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from pydantic import ValidationError

from agents import llm
from jobs import demo
from jobs.pipeline import STAGES
from jobs.validation import ContractError, validate


class Command(BaseCommand):
    help = "Store the demo's example output as the seeded fixture of a model stage's demo request."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("stage", help="a stage that calls a model, such as detector")

    def handle(self, *args: Any, **options: Any) -> None:
        name = options["stage"]
        if name not in STAGES or not llm.calls_model(name):
            model_stages = ", ".join(stage for stage in STAGES if llm.calls_model(stage))
            raise CommandError(f"{name} is not a stage that calls a model; those are: {model_stages}")
        kind = STAGES[name].writes[0]
        module = import_module(f"agents.{name}.run")
        # A stage whose model answer is not its artifact (the Ideator's is raw proposals) names its own.
        demo_answer = getattr(module, "demo_answer", None)
        example = demo_answer() if demo_answer else demo.recorded_output(kind)
        try:
            module.OUTPUT.model_validate(example)
            if not demo_answer:
                validate(kind, example)
        except (ValidationError, ContractError) as error:
            raise CommandError(f"the example {kind} does not fit stage {name}: {error}") from error
        try:
            path = llm.seed(demo.model_request(name), example)
        except llm.FixtureExists as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"seeded {path}")
