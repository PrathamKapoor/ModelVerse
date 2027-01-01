FROM node:24.21.0-bookworm-slim@sha256:d6aa754f16b3197301076f047b5def2f02ea1dbbc2ca920407d46d7ec7f87b20 AS node-runtime
RUN mkdir /node-libs && \
    ldd /usr/local/bin/node | awk '$1 == "libstdc++.so.6" || $1 == "libgcc_s.so.1" {print $3}' | \
    xargs -r -I '{}' cp -L '{}' /node-libs/

FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
WORKDIR /app

COPY --from=node-runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=node-runtime /node-libs/ /usr/local/lib/
RUN ldconfig && node --version && \
    groupadd --gid 10001 modelverse && \
    useradd --uid 10001 --gid 10001 --no-create-home --home-dir /var/lib/modelverse modelverse && \
    install -d -o 10001 -g 10001 -m 0700 /var/lib/modelverse

COPY requirements.lock.txt ./
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.lock.txt && \
    python -m pip check

COPY scripts/install_blackboard.py scripts/install_blackboard.py
RUN python scripts/install_blackboard.py && chmod a+r .dissentra/upstream/*.mjs
COPY dissentra/ dissentra/
COPY modelverse/ modelverse/
COPY models.toml ./
COPY fixtures/ fixtures/
COPY evidence/ evidence/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MODELVERSE_DATA_DIR=/var/lib/modelverse \
    DISSENTRA_DATA_DIR=/var/lib/modelverse \
    MODELVERSE_DISCOVERY=false
VOLUME ["/var/lib/modelverse"]
USER 10001:10001
EXPOSE 8765
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/health', timeout=2).close()"]
CMD ["python", "-m", "uvicorn", "modelverse.api:app", "--host", "0.0.0.0", "--port", "8765", "--no-access-log", "--no-proxy-headers"]
