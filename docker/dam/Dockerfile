FROM python:3.11-slim
WORKDIR /app
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
COPY apps/api-dam/requirements.txt .
ENV PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/
RUN pip install --no-cache-dir --retries 10 --timeout 120 --index-url "$PIP_INDEX_URL" -r requirements.txt
COPY apps/api-dam/ .
RUN printf 'DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/unified_platform\n' > .env
RUN addgroup --system dam && adduser --system --ingroup dam dam && chown -R dam:dam /app
USER dam
EXPOSE 8002
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8002"]
