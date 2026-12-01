"""Where a job's 3D model files are, for the bpy worker stage that stores them and the API that serves them.

The stage stores each file its worker wrote under `jobs/<job id>/model/` and rewrites the manifest's `*_key`
values to those keys. The demo job stores nothing: its manifest names the files in fixtures/demo/model/.
"""

from collections.abc import Mapping
from typing import Any

FOLDER = "model/"
# AR Quick Look opens a USDZ only with this exact type (deploy/containers/blender-job-s3 sets the same two).
CONTENT_TYPES = {
    ".glb": "model/gltf-binary",
    ".usdz": "model/vnd.usdz+zip",
    ".png": "image/png",
    ".json": "application/json",
}


def key_fields(manifest: Mapping[str, Any]) -> list[str]:
    """The fields of a ModelManifest that name a file: each `*_key` that is set. An export the ScenePlan
    turned off leaves its key null."""
    return [field for field, value in manifest.items() if field.endswith("_key") and value is not None]
