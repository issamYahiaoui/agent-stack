# Contract stubs for the sibling services. One image, the role is the first argument.
# `all` runs every service stub in this one container: the live tour on Cloudflare uses it.
FROM python:3.12-slim AS build
RUN pip install --no-cache-dir uv==0.11.30
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --group stubs --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --group stubs --no-editable

FROM python:3.12-slim
RUN useradd --create-home --uid 10001 stub
COPY --from=build /app/.venv /app/.venv
COPY stubs/stack_stubs /app/stubs/stack_stubs
COPY cassettes /app/cassettes
ENV PATH=/app/.venv/bin:$PATH PYTHONPATH=/app/stubs PYTHONUNBUFFERED=1
RUN mkdir -p /trajectories && chown stub /trajectories
USER stub
ENTRYPOINT ["python", "-m", "stack_stubs"]
CMD ["all"]
