FROM python:3.13-slim

# Debian security fixes published since the python:3.13-slim tag was last
# rebuilt.
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

# pydantic is for the answers of LLM-based standards; the LLM client (llm_client/)
# is our own and uses the standard library. pyyaml is for standards that read
# YAML, such as CI workflows: customers' code imports it, so it stays. Hashes make
# pip refuse a package that changed after we pinned it. To update:
#   uv pip compile --generate-hashes --python-version 3.13 --universal \
#     sandbox_image/requirements.in -o sandbox_image/requirements.txt
# pip is removed afterwards: nothing in the sandbox installs packages, and a
# standard shouldn't be able to either.
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt && pip uninstall -y pip

COPY providers/ /providers/
COPY project_context.py /project_context.py
COPY standard_log.py /standard_log.py
COPY evidence.py /evidence.py
COPY named_evidence.py /named_evidence.py
COPY llm_client/ /llm_client/
COPY llm.py /llm.py
COPY entrypoint.py /entrypoint.py

# Standards are user-supplied code: run them as an unprivileged user, not
# root. Everything they read is mounted read-only and world-readable, and
# /tmp is a tmpfs; HOME points there so libraries that cache under ~ can.
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin sandbox
ENV HOME=/tmp
USER sandbox

# Version stamp baked at build time. Empty for ad-hoc builds; the airgap
# bundle script passes both via --build-arg so operators can prove which
# source tree the bundled sandbox image came from. Symmetric with the
# app image's stamping — both ship together and either could drift.
ARG GIT_SHA=""
ARG GIT_TAG=""
ENV GIT_SHA=$GIT_SHA \
    GIT_TAG=$GIT_TAG

ENTRYPOINT ["python", "/entrypoint.py"]
