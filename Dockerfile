# The `stack` CLI: smoke test and tour of the composed stack.
FROM python:3.12-slim AS build
RUN pip install --no-cache-dir uv==0.11.30
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim
RUN useradd --create-home --uid 10001 stack
COPY --from=build /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1
RUN mkdir -p /work/out/trajectories && chown -R stack /work
WORKDIR /work
USER stack
ENTRYPOINT ["stack"]
CMD ["tour"]
