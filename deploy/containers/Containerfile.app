# API and every Celery queue. One image; the command picks the role.
# Build from the repo root: podman build -f deploy/containers/Containerfile.app -t e-waste-app \
#   --build-arg FFMPEG_URL=... --build-arg FFMPEG_SHA256=... .
# FFMPEG_URL is a pinned FFmpeg-Builds "linux64-lgpl" release asset (see docs/research/15-reuse-deploy.md).
# EPEL's ffmpeg-free lacks the codecs phone videos use.
# Python dependencies come from backend/pyproject.toml and backend/uv.lock, installed with uv
# (.kiro/steering/structure.md).

# uv itself, pinned by version and digest. Bump both together.
FROM ghcr.io/astral-sh/uv:0.13.5@sha256:32a7bb39b496babbd997b0a39a4d66c126bdaf5661b302bf6f06abda8deca6ff AS uv

FROM registry.access.redhat.com/ubi9/ubi-minimal AS ffmpeg
ARG FFMPEG_URL
ARG FFMPEG_SHA256
# Both values are the repository variables of the same names in CI, and FFMPEG_URL / FFMPEG_SHA256 in .env for
# compose. Stop with a readable message instead of a curl error when either is missing.
RUN test -n "$FFMPEG_URL" && test -n "$FFMPEG_SHA256" \
 || { echo "Set the FFMPEG_URL and FFMPEG_SHA256 build arguments (.env for compose; see .env.example)." >&2; exit 1; }
RUN microdnf install -y tar xz && microdnf clean all \
 && curl -fsSLo /f.tar.xz "$FFMPEG_URL" \
 && echo "$FFMPEG_SHA256  /f.tar.xz" | sha256sum -c \
 && mkdir /ff && tar -xJf /f.tar.xz -C /ff --strip-components=1

FROM registry.access.redhat.com/ubi9/python-312
USER 0
COPY --from=ffmpeg /ff/bin/ffmpeg /ff/bin/ffprobe /usr/local/bin/
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /opt/app-root/src
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never

# Dependencies before the code, so a code-only change reuses this layer. --locked fails the build when uv.lock
# no longer matches pyproject.toml. The packages go into the image's own virtualenv (/opt/app-root, first on PATH),
# so python, gunicorn and celery resolve the same way in CMD, in Quadlet Exec= lines and in a Job command.
COPY backend/pyproject.toml backend/uv.lock ./
USER 1001
RUN uv export --locked --no-dev --no-emit-project --format requirements-txt -o /tmp/requirements.txt \
 && uv pip install --python /opt/app-root/bin/python -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

USER 0
# Read-only data the backend loads at run time, laid out as in the repo: backend/ becomes /opt/app-root/src, so
# each folder sits next to it, at BASE_DIR.parent/<folder> both in a checkout and in the image.
#   schemas/    JSON Schemas every stage validates against (.kiro/steering/contracts.md)
#   templates/  category templates and dimension tables (Teardown and Modeler inputs)
#   fixtures/   replay fixtures and fixtures/demo/inputs.json, for replay mode and the demo-drive job
# They stay owned by root: the app only reads them.
COPY schemas/ /opt/app-root/schemas/
COPY templates/ /opt/app-root/templates/
COPY fixtures/ /opt/app-root/fixtures/
# Moves a Blender Job's input and output between S3 and the Job's volumes (deploy/openshift/templates/blender-job.yaml).
COPY --chmod=0755 deploy/containers/blender-job-s3 /usr/local/bin/blender-job-s3
COPY backend/ /opt/app-root/src/
# OpenShift runs containers as a random UID in group 0: everything writable must be group-owned by 0.
RUN chown -R 1001:0 /opt/app-root/src && chmod -R g=u /opt/app-root/src
USER 1001
# collectstatic needs settings but no real secrets or database: give it build-only values.
RUN DJANGO_SECRET_KEY=build-only DATABASE_URL=sqlite:////tmp/build.db python manage.py collectstatic --noinput
EXPOSE 8080
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "60"]
