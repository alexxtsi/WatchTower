FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY watchtower/ watchtower/
COPY alembic.ini .
COPY migrations/ migrations/
USER 10001:10001
EXPOSE 8001
CMD ["uvicorn", "watchtower.main:app", "--host", "0.0.0.0", "--port", "8001", "--no-access-log"]
