FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

# Migrations and content seeding are safe to run on every start: alembic
# only applies revisions that haven't run yet, and scripts/seed_content.py
# skips itself once categories already exist (see its own check).
CMD uv run alembic upgrade head && uv run python scripts/seed_content.py && uv run uvicorn admin.main:app --host 0.0.0.0 --port ${PORT:-8000}
