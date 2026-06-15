from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.models import init_db
from app.routes import pages, api
import os

app = FastAPI(title="Portfolio Tracker")

# Initialize database
init_db()

# Include routers
app.include_router(pages.router)
app.include_router(api.router)

# Mount static files
static_dir = os.path.join(os.path.dirname(__file__), "app", "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8100, reload=False)
