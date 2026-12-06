FROM python:3.11-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG INSTALL_CROSS_ENCODER=false
RUN if [ "$INSTALL_CROSS_ENCODER" = "true" ]; then pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir sentence-transformers; fi
COPY backend/app app
COPY backend/alembic.ini alembic.ini
COPY backend/migrations migrations
COPY mcp_server mcp_server
COPY eval eval
COPY docs docs
COPY scripts scripts
CMD ["sh","-ec","alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
