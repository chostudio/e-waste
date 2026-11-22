"""Why the bpy worker stage could not make a model. The text of either error becomes Job.error."""


class NoRunner(RuntimeError):
    """BLENDER_RUNNER names no runner that can start Blender here, or its settings are incomplete."""


class WorkerFailed(RuntimeError):
    """The worker could not be run, or did not leave a model. `part` is the part id from its error.json."""

    def __init__(self, message: str, part: str | None = None) -> None:
        super().__init__(message)
        self.part = part


def overran(seconds: int) -> WorkerFailed:
    return WorkerFailed(f"The Blender worker did not finish in {seconds} seconds.")
