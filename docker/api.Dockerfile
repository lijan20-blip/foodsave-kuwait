FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
RUN useradd -m -u 10001 foodsave
COPY backend/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/req.txt
COPY backend /srv/backend
COPY ai-service /srv/ai-service
COPY web-app /srv/web-app
COPY merchant-portal /srv/merchant-portal
COPY admin-dashboard /srv/admin-dashboard
COPY assets /srv/assets
RUN mkdir -p /srv/backend/storage && chown -R foodsave /srv/backend/storage
USER foodsave
WORKDIR /srv/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')"
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${WEB_CONCURRENCY:-2} --proxy-headers"]
