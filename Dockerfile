FROM ghcr.io/astral-sh/uv:0.12.5 AS uv
FROM python:3.13-slim
COPY --from=uv /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend ./backend
COPY frontend ./frontend
COPY .streamlit/config.toml ./.streamlit/config.toml
RUN useradd --create-home --uid 10001 welmate && mkdir /data && chown welmate:welmate /data
ENV PATH="/app/.venv/bin:$PATH" DATABASE_URL=sqlite:////data/finaca.db
USER welmate
EXPOSE 8000 8501
CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000"]
