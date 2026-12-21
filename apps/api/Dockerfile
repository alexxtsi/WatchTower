FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY watchtower/ watchtower/
COPY alembic.ini .
COPY migrations/ migrations/
COPY labs/http_target.py labs/
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "watchtower.main:app", "--host", "0.0.0.0", "--port", "8000"]
