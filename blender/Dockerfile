FROM debian:trixie-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends blender python3 ca-certificates fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY server.py /app/server.py
COPY render_scene.py /app/render_scene.py

RUN useradd --create-home --uid 10001 blender \
    && mkdir -p /tmp/cornerbot-blender \
    && chown -R blender:blender /app /tmp/cornerbot-blender

USER blender
EXPOSE 8788
CMD ["python3", "/app/server.py"]
