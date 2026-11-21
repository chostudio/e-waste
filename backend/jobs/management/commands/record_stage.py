"""manage.py record_stage <job id> <stage>: run one model stage of an existing job and record what it calls.

The stage runs through jobs.pipeline.run_stage inside llm.recording(), so each live model call writes its
fixture and each live tool writes its record. Nothing else enters llm.recording(): a stage's own run.py and a
job in the app never record. Recording is a deliberate step: it needs LLM_RECORD=1 and a live provider
(LLM_PROVIDER=bedrock or anthropic), and it refuses a job with its replay flag set, which replays whatever
the provider says.
"""

from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser

from agents import llm
from agents.llm import providers
from jobs.models import PAUSE_STATES, TERMINAL_STATES, Job
from jobs.pipeline import STAGES, run_stage


class Command(BaseCommand):
    help = "Run one model stage of an existing job with recording on (LLM_RECORD=1 and a live provider)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("job_id", help="the id of an existing job")
        parser.add_argument("stage", help="a stage that calls a model, such as detector")

    def handle(self, *args: Any, **options: Any) -> None:
        name = options["stage"]
        if name not in STAGES or not llm.calls_model(name):
            model_stages = ", ".join(stage for stage in STAGES if llm.calls_model(stage))
            raise CommandError(f"{name} is not a stage that calls a model; those are: {model_stages}")
        if not settings.LLM_RECORD:
            raise CommandError("recording is off: set LLM_RECORD=1 to record")
        if settings.LLM_PROVIDER not in providers.LIVE:
            raise CommandError(
                f"recording needs a live provider: set LLM_PROVIDER to bedrock or anthropic, "
                f"not {settings.LLM_PROVIDER!r}"
            )
        try:
            job = Job.objects.filter(pk=options["job_id"]).first()
        except (ValidationError, ValueError):
            job = None
        if job is None:
            raise CommandError(f"no job with id {options['job_id']}")
        if job.replay:
            raise CommandError("this job is a replay job: it never calls a provider, so nothing is recorded")
        if job.status in PAUSE_STATES | TERMINAL_STATES:
            raise CommandError(f"this job is {job.status}, and a stage does not run on a job in that state")
        with llm.recording():
            run_stage(str(job.pk), name)
        job.refresh_from_db()
        if job.error:
            raise CommandError(f"stage {name} failed: {job.error}")
        self.stdout.write(f"recorded stage {name} of job {job.pk}")
