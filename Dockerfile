FROM python:3.14-slim-bookworm@sha256:b295aff0442bf828c71e01c8e6f4eab2076635fd84acc31099132efda6baffb7 AS base
WORKDIR /research
RUN install -d -m 0700 -o 10001 -g 10001 /research/working
USER 10001:10001

FROM base AS verified
COPY LICENSE CONTRIBUTING.md openapi.json ./
COPY mh370/ mh370/
COPY protocols/ protocols/
COPY schemas/ schemas/
COPY benchmarks/ benchmarks/
COPY datasets/ datasets/
COPY validators/ validators/
RUN --network=none python3 -B -S - <<'PYTHON'
from mh370.runner import Budget, measure
from validators.validate import check
raise SystemExit(check(measure("build-check", Budget())["result"]))
PYTHON

FROM base AS agent
LABEL org.opencontainers.image.title="Open Search MH370 research agent"
COPY --from=verified /research/ /research/
ENTRYPOINT ["python3", "-B", "-S", "-m", "mh370"]
CMD ["--help"]
