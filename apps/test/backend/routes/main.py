from fastapi import FastAPI
from backend.routes.api import router

app = FastAPI(
    title="Calculator API",
    version="1.0.0"
)

app.include_router(router)
