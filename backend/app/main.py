from fastapi import FastAPI
from app.api.routes import router
from app.api.middleware import configure

app = FastAPI(title="InsightAgent")
configure(app)
app.include_router(router)
