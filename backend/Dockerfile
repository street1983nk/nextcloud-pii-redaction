# syntax=docker/dockerfile:1
# Image of the External App. Multi-stage: the build tools and the frp download
# never reach the runtime layer, which carries the venv, three shell scripts,
# frpc, curl for the health check, and nothing else.
#
# Every base image is pinned by digest (tests/test_dockerfile.py). Dependabot
# (docker ecosystem) raises the digests; a tag alone can be moved by anyone who
# controls it. Same base and uv pins as Findling 1.6.x.

ARG BASE_IMAGE=python:3.13-slim-trixie@sha256:ffb752e139c0a19692a43af8d8523b274222dd68eebad5d583b45c2201c6e30a

FROM ${BASE_IMAGE} AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.7@sha256:240fb85ab0f263ef12f492d8476aa3a2e4e1e333f7d67fbdd923d00a506a516a /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first, so a code change does not invalidate the dependency layer.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-editable --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

# frpc is the one binary that does not come from a package manager, so its
# supply chain is spelled out: fixed version, checksum per architecture, the
# build stops on any mismatch. Values taken over from Gameworld.
FROM ${BASE_IMAGE} AS frpc
ARG TARGETARCH
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# curl and ca-certificates stay unpinned on purpose: they only fetch and verify,
# and a pin would hold back security fixes of the base image. Packages whose
# version decides a result (an OCR engine, a model) get an exact pin instead.
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
# frpc is installed 0711, execute only (D-02-14): the kernel marks a process
# whose program it cannot read as not dumpable, so /proc/<frpc>/environ with
# APP_SECRET and HP_SHARED_KEY is closed to every other process of uid 10001.
# The effect is measured in CI (plan 02-21); without it this goes back.
RUN set -eux; \
    FRP_VERSION=0.71.1; \
    FRP_AMD64_SHA256=1d9875210972a5d1a62b2dc4c48df45ab0af05d3ca1b5e494a014428259df803; \
    FRP_ARM64_SHA256=8edf590b0c396fa42f9c147121a76af83cfc2002b08f5aef0ea1008c43482019; \
    case "${TARGETARCH:-amd64}" in \
        arm64) FRP_ARCH=arm64; FRP_SHA256="${FRP_ARM64_SHA256}" ;; \
        amd64) FRP_ARCH=amd64; FRP_SHA256="${FRP_AMD64_SHA256}" ;; \
        *) echo "unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    curl -fsSL --proto '=https' --tlsv1.2 -o /tmp/frp.tar.gz \
        "https://github.com/fatedier/frp/releases/download/v${FRP_VERSION}/frp_${FRP_VERSION}_linux_${FRP_ARCH}.tar.gz"; \
    echo "${FRP_SHA256}  /tmp/frp.tar.gz" | sha256sum -c -; \
    tar -C /tmp -xzf /tmp/frp.tar.gz "frp_${FRP_VERSION}_linux_${FRP_ARCH}/frpc"; \
    install -m 0711 "/tmp/frp_${FRP_VERSION}_linux_${FRP_ARCH}/frpc" /usr/local/bin/frpc; \
    /usr/local/bin/frpc --version

FROM ${BASE_IMAGE} AS runtime
LABEL org.opencontainers.image.source="https://github.com/street1983nk/nextcloud-pii-redaction" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.title="PII Redaction Backend"
# Unpinned for the reason given in the frpc stage. libseccomp2 is named although
# apt already depends on it: the child sandbox loads it (sandbox/seccomp.py),
# and a slimmer base must not drop it silently.
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl libseccomp2 \
    && rm -rf /var/lib/apt/lists/*
# LibreOffice headless for DOCX and ODT to PDF (owner decision 07.11.2026: in
# the image from phase 1 on), the -nogui variant without X11 and GTK, no Java
# runtime (only suggested, never installed) and no formula editor. Unpinned on
# purpose: the Debian security team maintains LibreOffice in trixie through
# trixie-security, and a rebuild on a new base digest picks the fixes up; the
# end to end leak test in CI guards the behaviour. The four font packages are
# metric compatible with Calibri, Cambria, Arial and Times, which lowers font
# substitution in the converted PDF.
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends libreoffice-writer-nogui fonts-liberation2 fonts-dejavu-core fonts-crosextra-carlito fonts-crosextra-caladea \
    && rm -rf /var/lib/apt/lists/*
# Tesseract, pinned exactly to package and version, unlike LibreOffice above:
# the version decides the recognition result, so it is pinned (STACK.md and
# CLAUDE.md, owner line "Version entscheidet das Ergebnis, also Pin"); the
# Debian version in trixie practically never moves, and a package change must
# not pass quietly, so ci/soffice_gate.py runs a real OCR on the pushed digest.
# The three language packages carry the tessdata set for German, English and
# French, the three languages of this app; tesseract-ocr-osd comes with the
# engine as a dependency. No hadolint ignore here: exact pins are what DL3008
# asks for. Phase 2 uses the binary for one thing only, the real run of the
# ocr profile under its jail (L-02-13, AR-02-13, owner 11.12.2026); scan
# detection, the text layer and the leak OCR are phase 12, so no product path
# of this phase starts tesseract.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr=5.5.0-1+b1 tesseract-ocr-deu=1:4.1.0-2 tesseract-ocr-eng=1:4.1.0-2 tesseract-ocr-fra=1:4.1.0-2 \
    && rm -rf /var/lib/apt/lists/*
# The empty LibreOffice profile every job starts from (plan 02-16, owner
# decision 17.11.2026). With an empty profile soffice initialises it and
# restarts itself once; in the child jail the second process cannot get past
# the pipe socket of the first (sandbox run 44054386548). So the build makes
# the profile once, without a document and before any user data exists, and
# the server copies its user folder into each job profile (workers/soffice.py,
# PROFILE_TEMPLATE). Root-owned and read only; the child never reads it. HOME
# and TMPDIR point into a build folder that goes in the same RUN, together
# with whatever the first start leaves in /tmp (dconf, fontconfig, the pipe).
# The restart of a fresh profile comes from user/extensions/buildid (LibreOffice
# 25.2 sources: app.cxx cleanExtensionCache, check_ext_deps.cxx requestRestart);
# Desktop::Init writes it before the init-only start below returns, so the
# build fails without it. The profile path is no input of that decision.
RUN set -eux; \
    template=/opt/pii/soffice-profile-template; \
    scratch="$(mktemp -d)"; \
    install -d -o root -g root -m 0755 /opt/pii; \
    HOME="${scratch}" TMPDIR="${scratch}" /usr/bin/soffice --headless --norestore --nolockcheck --nodefault --nologo \
        "-env:UserInstallation=file://${template}" --terminate_after_init; \
    rm -rf "${scratch}" /tmp/.cache /tmp/.config /tmp/OSL_PIPE_* /tmp/lu*.tmp; \
    find "${template}" -mindepth 1 -maxdepth 1 ! -name user -exec rm -rf {} +; \
    test -f "${template}/user/registrymodifications.xcu"; \
    test -s "${template}/user/extensions/buildid"; \
    test -z "$(find "${template}" ! -type d ! -type f)"; \
    chown -R root:root "${template}"; \
    find "${template}" -type d -exec chmod 0555 {} +; \
    find "${template}" -type f -exec chmod 0444 {} +
# A fixed uid without a root moment at run time. start.sh writes /frpc.toml, so
# that file and the two directories AppAPI and HaRP fill are prepared for it.
RUN groupadd --gid 10001 exapp \
    && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /app --shell /usr/sbin/nologin exapp \
    && install -o 10001 -g 10001 -m 0600 /dev/null /frpc.toml \
    && install -d -o 10001 -g 10001 -m 0700 /nc_app_pii_redaction_backend_data \
    && install -d -o 10001 -g 10001 -m 0700 /certs
COPY docker/entrypoint.sh docker/start.sh docker/healthcheck.sh /
RUN chmod 0755 /entrypoint.sh /start.sh /healthcheck.sh
COPY --from=frpc /usr/local/bin/frpc /usr/local/bin/frpc
COPY --from=build /app/.venv /app/.venv
# nc_py_api serves js/, css/, img/ and l10n/ out of the working directory. The
# backend has no page of its own, so no icons ship; the PHP app carries them.
COPY appinfo /app/appinfo
COPY l10n /app/l10n
# The build context is backend/, so the licence text at the repository root
# stays out (as in Findling); the image names it in the licenses label above.
# The libraries stay offline (RES-02, RESEARCH Pitfalls 6 and 7): tldextract
# gets no list URL to fetch the Public Suffix List from, Hugging Face hub and
# transformers never ask the network and send no telemetry. The worker sets
# the same in its process (plan 02-10); this layer holds even for a library
# imported before that.
# TESSDATA_PREFIX names the folder of the three language files for both OCR
# users: the tesseract binary (which also has it compiled in) and the OCR built
# into PyMuPDF, which only reads the variable (STACK.md). A child of the jail
# gets an environment of its own (workers/child.py), where the key is allowed
# but not set by default; this layer is the setting for everything else in the
# image.
ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TLDEXTRACT_PUBLIC_SUFFIX_LIST_URLS="" \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    HF_HUB_DISABLE_TELEMETRY=1 \
    TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
WORKDIR /app
USER 10001:10001
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=6 CMD ["/healthcheck.sh"]
ENTRYPOINT ["/entrypoint.sh", "/app/.venv/bin/python", "-m", "pii_redaction_backend.main"]

# -- test stages, never pushed (docker.yml builds target runtime) ---------------
# The container suite (pytest -m container, sandbox.yml) runs in the real
# runtime image with the dev group on top. Nothing below reaches the registry;
# user, entrypoint and health check are inherited from runtime.
FROM build AS build-test
RUN uv sync --frozen --no-editable

FROM runtime AS test
# Two measuring tools of phase 4, and only here (T-04-02): qpdf writes the
# structure variants of the leak zoo (object streams, linearised, encrypted),
# the headless Java runtime runs the PDF signature check of the same test set.
# Neither is on a product path, so both would only widen the attack surface of
# the pushed image; tests/test_dockerfile.py holds them out of every shipped
# stage, and docker.yml builds target runtime.
# The install needs root (uid 0 numeric, DL3066), which the stage gives back
# right after it: the container suite runs as 10001 like the server does.
USER 0:0
# Unpinned for the reason given in the frpc stage, and neither version decides a
# redaction result. Instead of claiming the versions, the same layer writes them
# into the image, so every container run can read what it measured with.
# java -version goes to stderr, hence the redirect.
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends qpdf default-jre-headless \
    && rm -rf /var/lib/apt/lists/* \
    && { qpdf --version; java -version 2>&1; } > /app/tool-versions.txt \
    && chmod 0444 /app/tool-versions.txt \
    && test -s /app/tool-versions.txt
USER 10001:10001
COPY --from=build-test --chown=10001:10001 /app/.venv /app/.venv
COPY --chown=10001:10001 pyproject.toml /app/pyproject.toml
COPY --chown=10001:10001 tests /app/tests
