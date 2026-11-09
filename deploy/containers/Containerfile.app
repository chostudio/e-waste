# API and every Celery queue. One image; the command picks the role.
# Build: podman build -f deploy/containers/Containerfile.app -t e-waste-app \
#   --build-arg FFMPEG_URL=... --build-arg FFMPEG_SHA256=... .
# FFMPEG_URL is a pinned FFmpeg-Builds "linux64-lgpl" release asset (https://github.com/BtbN/FFmpeg-Builds/releases).
# EPEL's ffmpeg-free lacks the codecs phone videos use.

FROM registry.access.redhat.com/ubi9/ubi-minimal AS ffmpeg
ARG FFMPEG_URL
ARG FFMPEG_SHA256
RUN microdnf install -y tar xz && microdnf clean all \
 && curl -fsSLo /f.tar.xz "$FFMPEG_URL" \
 && echo "$FFMPEG_SHA256  /f.tar.xz" | sha256sum -c \
 && mkdir /ff && tar -xJf /f.tar.xz -C /ff --strip-components=1

FROM registry.access.redhat.com/ubi9/python-312
USER 0
COPY --from=ffmpeg /ff/bin/ffmpeg /ff/bin/ffprobe /usr/local/bin/
COPY backend/ /opt/app-root/src/
# OpenShift runs containers as a random UID in group 0: everything writable must be group-owned by 0.
RUN chown -R 1001:0 /opt/app-root/src && chmod -R g=u /opt/app-root/src
USER 1001
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
RUN pip install -r requirements.txt
# collectstatic needs settings but no real secrets or database: give it build-only values.
RUN DJANGO_SECRET_KEY=build-only DATABASE_URL=sqlite:////tmp/build.db python manage.py collectstatic --noinput
EXPOSE 8080
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "60"]
