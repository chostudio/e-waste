"""The demo job's artifacts stay equal to the hand-written example chain, stage by stage.

Every seeded fixture is keyed by a request built from the examples in schemas/examples/hdd_demo/. A stage
that starts to write something else for the demo job silently changes the inputs of every stage after it,
and their fixtures stop matching. This test names the kind that drifted.
"""

import json

import pytest
from django.conf import settings
from rest_framework.test import APIClient

from jobs.models import Kind

pytestmark = pytest.mark.django_db(transaction=True)

EXAMPLES = settings.DATA_ROOT / "schemas" / "examples" / "hdd_demo"
# BuildIdeas may differ in the wording of a rejection's detail; the ModelManifest is the baked one.
SAME_AS_EXAMPLE = sorted(
    set(Kind.values)
    - {Kind.DISPOSAL_HANDOFF, Kind.BUILD_IDEAS, Kind.MODEL_MANIFEST, Kind.USER_IDENTIFICATION}
)


@pytest.fixture(scope="module")
def artifacts(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        api = APIClient()
        doc = api.post("/api/jobs/demo", {}, format="json").json()
        for entry in doc["recorded_inputs"]:
            assert (
                api.post(
                    f"/api/jobs/{doc['id']}{entry['endpoint']}", entry["body"], format="json"
                ).status_code
                == 200
            )
        final = api.get(f"/api/jobs/{doc['id']}").json()
        api.delete(f"/api/jobs/{doc['id']}")
    assert final["status"] == "ready", final.get("error")
    return final["artifacts"]


# The Expo app builds without the backend, so it bundles its own copies of the demo's model and data.
APP_COPIES = {
    "app/assets/models/hdd.glb": "fixtures/demo/model/model.glb",
    "app/src/data/manifest.json": "fixtures/demo/model/manifest.json",
    "app/src/data/stepGraph.json": "schemas/examples/hdd_demo/step_graph.json",
}


@pytest.mark.parametrize(("copy", "source"), sorted(APP_COPIES.items()))
def test_the_expo_apps_copy_equals_the_demo_file(copy, source):
    if not (settings.DATA_ROOT / "app").is_dir():
        pytest.skip("this checkout has no app/ folder")
    same = (settings.DATA_ROOT / copy).read_bytes() == (settings.DATA_ROOT / source).read_bytes()
    assert same, f"{copy} is no longer a copy of {source}: copy it again (app/README.md, Data)"


@pytest.mark.parametrize("kind", SAME_AS_EXAMPLE)
def test_the_demo_artifact_equals_its_example(artifacts, kind):
    assert artifacts[kind]["payload"] == json.loads((EXAMPLES / f"{kind}.json").read_text())


def test_the_demo_ideas_are_the_examples_ideas(artifacts):
    example = json.loads((EXAMPLES / "build_ideas.json").read_text())
    built = artifacts["build_ideas"]["payload"]
    assert (built["round"], built["ideas"]) == (example["round"], example["ideas"])
    assert [(r["title"], r["reason"]) for r in built["rejected"]] == [
        (r["title"], r["reason"]) for r in example["rejected"]
    ]
