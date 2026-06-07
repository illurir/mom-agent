from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.routers import auth, transcripts, mom

app = FastAPI(title="Meeting MOM Agent", version="1.0.0")

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(transcripts.router, prefix="/transcripts", tags=["transcripts"])
app.include_router(mom.router, prefix="/mom", tags=["mom"])

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse("static/index.html")


@app.get("/preview", include_in_schema=False)
async def preview_page():
    return FileResponse("static/preview.html")


@app.get("/result", include_in_schema=False)
async def result_page():
    return FileResponse("static/result.html")
