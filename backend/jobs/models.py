"""Job and Artifact, and the job state machine (orchestrator spec input: "Models" and "States")."""

import uuid
from typing import TYPE_CHECKING, Any

from django.db import models
from django.utils import timezone
from django_fsm import ConcurrentTransitionMixin, FSMField, transition

from .validation import validate

if TYPE_CHECKING:
    from django.db.models.fields.related_descriptors import RelatedManager


class State(models.TextChoices):
    UPLOADED = "uploaded"
    EXTRACTING_FRAMES = "extracting_frames"
    DETECTING = "detecting"
    RESEARCHING = "researching"
    AWAITING_PRODUCT_CONFIRM = "awaiting_product_confirm"
    TEARING_DOWN = "tearing_down"
    SAFETY_REVIEW = "safety_review"
    IDEATING = "ideating"
    AWAITING_BUILD_CHOICE = "awaiting_build_choice"
    WRITING_MANUAL = "writing_manual"
    MODELING = "modeling"
    READY = "ready"
    BLOCKED = "blocked"
    FAILED = "failed"


# A job in a pause state waits for the user: only a pause endpoint moves it on.
PAUSE_STATES = frozenset({State.AWAITING_PRODUCT_CONFIRM, State.AWAITING_BUILD_CHOICE})
TERMINAL_STATES = frozenset({State.READY, State.BLOCKED, State.FAILED})
RUNNING_STATES = tuple(state for state in State if state not in PAUSE_STATES | TERMINAL_STATES)


class Kind(models.TextChoices):
    """One artifact kind per contract; the value is also the schema's file stem in schemas/."""

    DETECTION_RESULT = "detection_result"
    VERIFIED_PRODUCT = "verified_product"
    USER_IDENTIFICATION = "user_identification"
    PARTS_LIST = "parts_list"
    SAFETY_REPORT = "safety_report"
    DISPOSAL_HANDOFF = "disposal_handoff"
    USER_INVENTORY = "user_inventory"
    BUILD_IDEAS = "build_ideas"
    CHOSEN_BUILD = "chosen_build"
    STEP_GRAPH = "step_graph"
    SCENE_PLAN = "scene_plan"
    MODEL_MANIFEST = "model_manifest"


def _template_settled(job: Any) -> bool:
    return bool(job.template_category)


class Job(ConcurrentTransitionMixin, models.Model):
    """A save raises ConcurrentTransition when the row's status changed since this object read it, so a stage
    that finishes late cannot undo what the watchdog or a pause endpoint wrote (jobs/housekeeping.py)."""

    artifacts: "RelatedManager[Artifact]"

    # The id is random and appears only in the job's own URLs: it is the per-job secret of v1.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    status = FSMField(default=State.UPLOADED, choices=State.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    zip = models.CharField(max_length=5, blank=True)
    # When the hourly sweep deletes the raw video: 24 hours after the upload. Null once it is gone, and for a
    # demo job, which has no video.
    delete_after = models.DateTimeField(null=True, blank=True)
    # The raw video as /uploaded checked it: its ETag and size. The media stage downloads only that object.
    upload_etag = models.CharField(max_length=128, blank=True)
    upload_bytes = models.PositiveBigIntegerField(null=True, blank=True)
    # "" until the product-confirm pause settles it; "none" when the user picked "none of these".
    template_category = models.CharField(max_length=64, blank=True)
    # Set only by POST /api/jobs/demo: every stage of the job replays recorded data.
    replay = models.BooleanField(default=False)
    error = models.TextField(blank=True)
    # {stage name: {"status", "started_at", "finished_at", "standin"}}, filled as stages run.
    stages = models.JSONField(default=dict, blank=True)
    # One entry per Detector candidate offered, written when the job reaches awaiting_product_confirm.
    template_matches = models.JSONField(default=list, blank=True)
    confirmed_candidate = models.PositiveSmallIntegerField(null=True, blank=True)

    def __str__(self) -> str:
        return f"{self.id} ({self.status})"

    # Transitions. Each method is named to_<target state>, so `enter` can pick one by state.

    @transition(field=status, source=State.UPLOADED, target=State.EXTRACTING_FRAMES)
    def to_extracting_frames(self) -> None: ...

    @transition(field=status, source=State.EXTRACTING_FRAMES, target=State.DETECTING)
    def to_detecting(self) -> None: ...

    # From the product-confirm pause too: POST /identify reruns the Researcher (identify-by-label, 3.5).
    @transition(
        field=status, source=[State.DETECTING, State.AWAITING_PRODUCT_CONFIRM], target=State.RESEARCHING
    )
    def to_researching(self) -> None: ...

    @transition(field=status, source=State.RESEARCHING, target=State.AWAITING_PRODUCT_CONFIRM)
    def to_awaiting_product_confirm(self) -> None: ...

    @transition(
        field=status,
        source=State.AWAITING_PRODUCT_CONFIRM,
        target=State.TEARING_DOWN,
        conditions=[_template_settled],
    )
    def to_tearing_down(self) -> None: ...

    @transition(field=status, source=State.TEARING_DOWN, target=State.SAFETY_REVIEW)
    def to_safety_review(self) -> None: ...

    @transition(field=status, source=State.SAFETY_REVIEW, target=State.IDEATING)
    def to_ideating(self) -> None: ...

    @transition(field=status, source=State.SAFETY_REVIEW, target=State.BLOCKED)
    def to_blocked(self) -> None: ...

    @transition(field=status, source=State.IDEATING, target=State.AWAITING_BUILD_CHOICE)
    def to_awaiting_build_choice(self) -> None: ...

    @transition(field=status, source=State.AWAITING_BUILD_CHOICE, target=State.WRITING_MANUAL)
    def to_writing_manual(self) -> None: ...

    @transition(field=status, source=State.WRITING_MANUAL, target=State.MODELING)
    def to_modeling(self) -> None: ...

    @transition(field=status, source=State.MODELING, target=State.READY)
    def to_ready(self) -> None: ...

    @transition(field=status, source=RUNNING_STATES, target=State.FAILED)
    def to_failed(self, error: str) -> None:
        self.error = error

    def enter(self, state: str) -> None:
        """Take the transition into `state`; django-fsm raises TransitionNotAllowed when the job may not."""
        getattr(self, f"to_{state}")()

    # Stage log and artifacts.

    def mark_stage(self, name: str, status: str, *, standin: bool | None = None) -> None:
        entry = self.stages.setdefault(name, {})
        entry["status"] = status
        if standin is not None:
            entry["standin"] = standin
        stamp = "started_at" if status == "running" else "finished_at"
        entry[stamp] = timezone.now().isoformat()

    def latest(self, kind: str) -> "Artifact | None":
        return self.artifacts.filter(kind=kind).order_by("-version").first()

    def latest_artifacts(self) -> dict[str, "Artifact"]:
        """The newest version of every kind the job has."""
        newest = dict(self.artifacts.order_by("version").values_list("kind", "id"))
        return {artifact.kind: artifact for artifact in self.artifacts.filter(id__in=newest.values())}

    def add_artifact(self, kind: str, payload: Any) -> "Artifact":
        """Validate `payload` against the schema of `kind` and store it as the next version."""
        validate(kind, payload)
        previous = self.latest(kind)
        version = previous.version + 1 if previous else 1
        return self.artifacts.create(kind=kind, version=version, payload=payload)


class Artifact(models.Model):
    """One typed stage output. Append-only: a rerun writes a new version."""

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="artifacts")
    job_id: uuid.UUID
    kind = models.CharField(max_length=32, choices=Kind.choices)
    version = models.PositiveIntegerField()
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["job", "kind", "version"], name="artifact_job_kind_version_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.kind} v{self.version} of job {self.job_id}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise TypeError("Artifacts are append-only: store a new version instead of changing one.")
        super().save(*args, **kwargs)
