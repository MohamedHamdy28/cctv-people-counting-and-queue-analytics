"""Loopback operator API. RTSP credentials never enter HTTP."""

from pathlib import Path
from uuid import uuid4
import re
import time
from threading import BoundedSemaphore
from contextlib import asynccontextmanager

from fastapi import (
    FastAPI,
    BackgroundTasks,
    HTTPException,
    Request,
    UploadFile,
    File,
    Form,
)
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .engine import Config
from .pipeline import OUT, dump, read, analyze

WEB = Path("web")
SAMPLES = WEB / "sample"
RECORDINGS = ("door", "queue", "entrance", "checkout", "carts")
LIMIT = 512 * 1024 * 1024
SLOTS = BoundedSemaphore(1)
FILES = {
    "report.html",
    "events.csv",
    "counts.csv",
    "summary.json",
    "video.mp4",
    "annotated.mp4",
}


@asynccontextmanager
async def lifespan(app):
    OUT.mkdir(exist_ok=True)
    for st in OUT.glob("*/status.json"):
        if (
            re.fullmatch("[a-f0-9]{16}", st.parent.name)
            and read(st)["status"] == "running"
        ):
            dump(
                st,
                dict(
                    status="error",
                    progress=0,
                    error="Process interrupted. Submit again for a new run.",
                ),
            )
    yield


app = FastAPI(
    title="StoreFlow", version="1.2.0", lifespan=lifespan, docs_url=None, redoc_url=None
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["127.0.0.1", "localhost", "testserver", "[::1]"],
)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "Local requests only"}, 403)
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > LIMIT + 65536:
            return JSONResponse({"detail": "Size required. Limit 512 MiB."}, 413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {"detail": "Invalid request fields. Check camera settings and file."}, 422
    )


@app.get("/")
@app.get("/index.html")
def index():
    return HTMLResponse(
        (WEB / "index.html")
        .read_text()
        .replace("</head>", '<meta name="storeflow-api" content="1"></head>')
    )


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}


@app.post("/api/v1/config")
def config(cfg: Config):
    return cfg


@app.get("/api/v1/comparison")
def comparison():
    return read(SAMPLES / "comparison.json")


def worker(source, cfg, uid):
    try:
        analyze(source, cfg, uid)
    except Exception:
        # analyze persists a safe error. Never log request fields or customer paths.
        pass
    finally:
        source.unlink(missing_ok=True)
        SLOTS.release()


@app.post("/api/v1/runs", status_code=202)
def submit(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    config: str = Form(...),
):
    try:
        cfg = Config.model_validate_json(config)
    except ValidationError:
        raise HTTPException(422, "Invalid geometry or configuration")
    if (
        not file.filename
        or not file.filename.lower().endswith(".mp4")
        or "/" in file.filename
        or "\\" in file.filename
        or ".." in file.filename
    ):
        raise HTTPException(415, "Select a local MP4 with a simple filename.")
    if not file.size or file.size > LIMIT or file.file.read(12)[4:8] != b"ftyp":
        raise HTTPException(415, "Invalid or empty MP4. Limit 512 MiB.")
    if not SLOTS.acquire(False):
        raise HTTPException(409, "An analysis is already running")
    uid = uuid4().hex[:16]
    folder = OUT / uid
    try:
        folder.mkdir(parents=True)
        source = folder / "source.mp4"
        file.file.seek(0)
        with source.open("xb") as dst:
            while chunk := file.file.read(1024 * 1024):
                dst.write(chunk)
        dump(folder / "status.json", dict(status="running", progress=0, error=None))
        background_tasks.add_task(worker, source, cfg, uid)
    except Exception:
        SLOTS.release()
        raise
    return {"id": uid}


def available(path):
    if not path.is_file():
        raise HTTPException(404, "Artifact unavailable")
    return path


def folder(uid):
    if not re.fullmatch("[a-f0-9]{16}", uid):
        raise HTTPException(404, "Unknown run")
    return OUT / uid


@app.get("/api/v1/runs/{uid}")
def status(uid: str):
    if uid in (*RECORDINGS, "baseline"):
        return dict(status="complete", progress=100, error=None)
    return read(available(folder(uid) / "status.json"))


@app.get("/api/v1/runs/{uid}/replay")
def replay(uid: str):
    return read(
        available(
            SAMPLES / (uid + ".json")
            if uid in (*RECORDINGS, "baseline")
            else folder(uid) / "replay.json"
        )
    )


@app.get("/api/v1/runs/{uid}/events")
def events(uid: str):
    return replay(uid)["events"]


@app.get("/api/v1/runs/{uid}/metrics")
def metrics(uid: str):
    return [
        {k: v for k, v in f.items() if k != "tracks"} for f in replay(uid)["frames"]
    ]


@app.get("/api/v1/runs/{uid}/files/{filename}")
def artifact(uid: str, filename: str):
    if filename not in FILES:
        raise HTTPException(404, "Unknown export")
    if uid in RECORDINGS:
        path = SAMPLES / (
            uid + ".mp4" if filename == "video.mp4" else uid + "-" + filename
        )
    else:
        path = folder(uid) / filename
    return FileResponse(
        available(path),
        filename=filename,
        content_disposition_type="inline"
        if filename.endswith(".mp4")
        else "attachment",
    )


@app.get("/api/v1/live.json")
def live():
    path = available(OUT / "live.json")
    feed = read(path)
    if feed["mode"] == "live" and time.time() - path.stat().st_mtime > 3:
        feed["mode"] = "ended"
        for camera in feed["cameras"].values():
            camera["state"] = "stale"
            if camera["frames"]:
                camera["frames"][-1].update(
                    state="stale", visible=None, occupancy=None, queue=None, tracks=[]
                )
    return feed


@app.get("/api/v1/cameras")
def cameras():
    if (OUT / "live.json").is_file():
        feed = live()
        return dict(
            mode=feed["mode"],
            updated_utc=feed["updated_utc"],
            cameras={
                k: {i: v[i] for i in ["name", "state", "processed", "dropped"]}
                for k, v in feed["cameras"].items()
            },
        )
    return dict(
        mode="recorded",
        cameras={k: dict(name=replay(k)["name"], state="replay") for k in RECORDINGS},
    )


@app.get("/api/v1/live/{camera}.jpg")
def snapshot(camera: str):
    if camera not in ("door", "queue"):
        raise HTTPException(404, "Unknown camera")
    feed = live()
    if (
        feed["mode"] != "live"
        or feed["cameras"].get(camera, {}).get("state") != "online"
    ):
        raise HTTPException(409, "No current image")
    return FileResponse(available(OUT / (camera + ".jpg")))


app.mount("/", StaticFiles(directory=WEB), name="web")
