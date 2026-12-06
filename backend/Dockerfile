FROM python:3.11-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app app
COPY backend/alembic.ini alembic.ini
COPY backend/migrations migrations
COPY mcp_server mcp_server
COPY eval eval
COPY docs docs
COPY scripts scripts
CMD ["sh","-ec","alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
