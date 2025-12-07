from fastapi import FastAPI
from shared.database.session import engine, Base
from . import models
from .routes import router

# Create tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="User Service", version="1.0.0")

app.include_router(router)

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "user-service"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
    