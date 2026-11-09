#!/usr/bin/env bash
# Entrypoint of the e-waste-blender image.
# A volume mounted at /work (the emptyDir in the OpenShift Job, or one the VM's modeling worker adds) hides the
# directories the image created there, and Blender settles its temp and user-resource paths during startup,
# before worker.py runs.
# So create both here, then hand over to Blender. Arguments pass through to worker.py unchanged.
set -euo pipefail
mkdir -p "${TMPDIR:?TMPDIR is not set}" "${BLENDER_USER_RESOURCES:?BLENDER_USER_RESOURCES is not set}"
exec blender -b --factory-startup --python-exit-code 1 --python /opt/worker/worker.py -- "$@"
