FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LLM_ENABLED=false
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home campus \
    && mkdir -p /app/data/uploads && chown -R campus:campus /app/data
COPY app/ ./app/
USER campus
EXPOSE 8000
HEALTHCHECK CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/v1/health', timeout=3)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
