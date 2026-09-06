FROM python:3.11-slim
WORKDIR /app
COPY apps/api-dam/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY apps/api-dam/ .
RUN printf 'DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform\n' > .env
EXPOSE 8002
CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8002"]
