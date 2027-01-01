# FounderOS AI — backend image
FROM python:3.11-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# .dockerignore keeps local secrets, databases and virtualenvs out of the image.
COPY . .

# Persistent locations for SQLite dev data and user uploads/exports.
RUN mkdir -p /app/data /app/uploads /app/exports \
    && useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Migrations are applied by the entrypoint/compose command; the default serves
# the application directly for simple deployments.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
