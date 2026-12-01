#!/usr/bin/env bash
# Bake the demo drive's model again and refresh every copy of it. Run it on a machine with Blender, after a
# change to schemas/examples/hdd_demo/scene_plan.json or step_graph.json:
#
#   bash scripts/rebake-demo.sh
#
# BLENDER names the program; the default is `blender` on the PATH, else the macOS app.
# What it does, in order:
#   1. prints the plan's fit in millimetres (blender/fit.py) and stops if a part sticks out or cuts another;
#   2. stores the scene plan again as the Modeler's fixture (the demo job replays it);
#   3. bakes with blender/worker.py into a temporary folder;
#   4. copies the bake to fixtures/demo/model/, the GLB to app/assets/models/hdd.glb and the manifest to
#      app/src/data/manifest.json;
#   5. writes the bake's boxes, explode vectors and cameras into schemas/examples/hdd_demo/model_manifest.json,
#      line by line so its layout stays, and stops if the two manifests then differ in anything but file keys.
# The USDZ and the thumbnail differ in bytes on every bake, also when nothing changed.
# It does not change tests that pin a number from the plan (web/src/viewer/pose.test.ts does): run the checks
# afterwards and follow what fails.
set -euo pipefail
cd "$(dirname "$0")/.."

example=schemas/examples/hdd_demo
blender="${BLENDER:-$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)}"
[ -x "$blender" ] || {
  echo "error: no Blender at '$blender'; set BLENDER to the program" >&2
  exit 1
}

size=$(uv run --no-project --python 3.12 python - "$example/verified_product.json" <<'EOF'
import json, sys
size = json.load(open(sys.argv[1]))["product"]["dimensions_mm"]
print(size["w"], size["h"], size["d"])
EOF
)
# shellcheck disable=SC2086  # three numbers, split on purpose
fit=$(uv run --no-project --python 3.12 python blender/fit.py "$example/scene_plan.json" $size)
echo "$fit"
echo "$fit" | awk '/^(overhang|clash)/ { if ($2 > ($1 == "clash" ? 0.1 : 0.5)) bad = 1 } END { exit bad }' || {
  echo "error: the plan does not fit (limits: 0.5 mm of overhang, 0.1 mm of clash); nothing was baked" >&2
  exit 1
}

(cd backend && uv run python manage.py seed_fixture modeler)

work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
mkdir "$work/in" "$work/out"
cp "$example/scene_plan.json" "$example/step_graph.json" "$example/verified_product.json" "$work/in/"
cp templates/dimensions/hdd_35.json "$work/in/dimensions.json"
"$blender" -b --factory-startup --python-exit-code 1 --python blender/worker.py -- "$work/in" "$work/out" \
  | grep -E "^(worker:|Blender [0-9])"

for file in manifest.json model.glb model_exploded.glb model_exploded.usdz thumbnail.png; do
  cp "$work/out/$file" "fixtures/demo/model/$file"
done
cp "$work/out/model.glb" app/assets/models/hdd.glb
cp "$work/out/manifest.json" app/src/data/manifest.json

uv run --no-project --python 3.12 python - "$work/out/manifest.json" "$example/model_manifest.json" <<'EOF'
import json, re, sys
from pathlib import Path

baked = json.loads(Path(sys.argv[1]).read_text())
example = Path(sys.argv[2])
parts = {part["id"]: part for part in baked["parts"]}
lines, current = example.read_text().split("\n"), None
for i, line in enumerate(lines):
    named = re.search(r'"id": "([^"]+)"', line)
    if named:
        current = named.group(1)
    if current in parts and '"bbox_mm"' in line:
        box = parts[current]["bbox_mm"]
        fresh = '"bbox_mm": { "min": %s, "max": %s }' % (json.dumps(box["min"]), json.dumps(box["max"]))
        lines[i] = re.sub(r'"bbox_mm": \{[^{}]*\}', lambda _: fresh, line, count=1)
    if current in parts and '"explode_vector"' in line:
        fresh = '"explode_vector": %s' % json.dumps(parts[current]["explode_vector"])
        lines[i] = re.sub(r'"explode_vector": \[[^\]]*\]', lambda _: fresh, lines[i], count=1)
    camera = re.match(r'(\s*)"([^"]+)": \{ "position": \[[^\]]*\], "target": \[[^\]]*\] \}(,?)$', line)
    if camera and camera.group(2) in baked["cameras"]:
        view = baked["cameras"][camera.group(2)]
        lines[i] = '%s"%s": { "position": %s, "target": %s }%s' % (
            camera.group(1), camera.group(2), json.dumps(view["position"]), json.dumps(view["target"]),
            camera.group(3),
        )
example.write_text("\n".join(lines))
file_keys = {"glb_key", "exploded_glb_key", "usdz_key", "thumbnail_key"}
written = json.loads(example.read_text())
differ = sorted(key for key in baked if key not in file_keys and written.get(key) != baked[key])
if differ:
    sys.exit(f"error: {example} still differs from the bake in {differ}: edit those by hand")
print(f"{example}: equal to the bake except the file keys")
EOF

echo "done. Now run the backend, schema, worker and web checks."
