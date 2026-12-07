FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system --gid 10001 bastimedia \
    && useradd --system --uid 10001 --gid bastimedia --home-dir /app bastimedia \
    && install -d -o bastimedia -g bastimedia /var/lib/bastimedia

COPY alembic.ini .
COPY migrations migrations
COPY app app
USER bastimedia

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
