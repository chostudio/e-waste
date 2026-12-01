"""A stand-in for blender/worker.py in the stage's tests: the same command line and files, and no Blender.

  python fake_worker.py [anything] -- <in_dir> <out_dir>

It copies the baked demo model from BLENDER_FAKE_MODEL (fixtures/demo/model/) into <out_dir> and leaves out
what the plan's `export` flags turn off, as the real worker does. BLENDER_FAKE_MODE picks another ending:

  plan_error    error.json that names a part, exit 1 (a plan the real worker refuses); BLENDER_FAKE_ERROR,
                when set, is what the file holds
  crash         exit 3 and no error.json
  sleep         start a child process and never finish (for the timeout)
  no_manifest   the files without manifest.json, exit 0
  bad_manifest  a manifest that breaks its schema
  stray_key     a manifest whose glb_key points outside <out_dir>
  missing_file  a manifest that names a file that was not written
  symlink       model.glb is a link to a file outside <out_dir>

When BLENDER_FAKE_RECORD is set, it first writes there what it was given: its arguments, its input files, the
names of its environment variables and, in `sleep` mode, the two process ids. It imports nothing of the
project: it runs as a plain script.

Its own variables are named BLENDER_* because the `local` runner hands its subprocess a short list of
variables, and that prefix is on it.
"""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

PLAN_ERROR = {"error": "part 'lid' reaches 14.2 mm past the envelope on z", "part": "lid"}


def main(argv: list[str]) -> int:
    in_dir, out_dir = (Path(arg) for arg in argv[argv.index("--") + 1 :])
    mode = os.environ.get("BLENDER_FAKE_MODE", "")
    record: dict = {
        "argv": argv,
        "inputs": {path.name: json.loads(path.read_text()) for path in sorted(in_dir.iterdir())},
        "env": sorted(os.environ),
    }
    child = None
    if mode == "sleep":
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        record["pids"] = [os.getpid(), child.pid]
    if os.environ.get("BLENDER_FAKE_RECORD"):
        Path(os.environ["BLENDER_FAKE_RECORD"]).write_text(json.dumps(record))
    if child:
        time.sleep(60)
    out_dir.mkdir(parents=True, exist_ok=True)
    print("fake worker: Blender would print its progress here")
    if mode == "plan_error":
        report = os.environ.get("BLENDER_FAKE_ERROR") or json.dumps(PLAN_ERROR)
        (out_dir / "error.json").write_text(report + "\n")
        print(report, file=sys.stderr)
        return 1
    if mode == "crash":
        print("Segmentation fault (fake)", file=sys.stderr)
        return 3

    baked = Path(os.environ["BLENDER_FAKE_MODEL"])
    manifest = json.loads((baked / "manifest.json").read_text())
    export = record["inputs"]["scene_plan.json"].get("export", {})
    if not export.get("thumbnail", True):
        manifest["thumbnail_key"] = None
    if not export.get("usdz_exploded", True):
        manifest["exploded_glb_key"] = manifest["usdz_key"] = None
    for field in ("glb_key", "exploded_glb_key", "usdz_key", "thumbnail_key"):
        if manifest[field]:
            shutil.copy(baked / manifest[field], out_dir / manifest[field])
    if mode == "bad_manifest":
        del manifest["parts"]
    if mode == "stray_key":
        manifest["glb_key"] = "../in/scene_plan.json"
    if mode == "missing_file":
        (out_dir / manifest["glb_key"]).unlink()
    if mode == "symlink":
        (out_dir / manifest["glb_key"]).unlink()
        (out_dir / manifest["glb_key"]).symlink_to(in_dir / "scene_plan.json")
    if mode != "no_manifest":
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
