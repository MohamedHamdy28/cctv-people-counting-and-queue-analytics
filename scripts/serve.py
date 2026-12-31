"""Local-only servers. Shutdown requests use project-local sentinel files, never kill PIDs."""

import os
from pathlib import Path
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import time

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
out = ROOT / "outputs"
mode = sys.argv[1]
if mode == "clean":
    # Preserve customer recordings, results, and model. Only discard sample inference caches.
    for p in out.glob("v11-" + "?" * 64 + "-" + "?" * 64 + "-0.08.json"):
        p.unlink()
    for p in out.glob(
        "????????????????????????????????????????????????????????????????-*.json"
    ):
        p.unlink()
elif mode == "stop":
    if out.exists():
        for s in ["demo", "api", "live"]:
            (out / (s + ".stop")).touch()
else:
    out.mkdir(exist_ok=True)
    stop = out / (mode + ".stop")
    stop.unlink(missing_ok=True)
    port = int(os.getenv("PORT", "9000"))
    host = "127.0.0.1"
    print(f"StoreFlow {mode} · http://{host}:{port}/", flush=True)
    if mode == "api":
        import uvicorn

        server = uvicorn.Server(
            uvicorn.Config("storeflow.api:app", host=host, port=port, access_log=False)
        )

        def watch():
            while not stop.exists():
                time.sleep(0.25)
            server.should_exit = True

        threading.Thread(target=watch, daemon=True).start()
        server.run()
    else:
        # Standard-library server. Use the browser cache for local MP4 seeks.
        with ThreadingHTTPServer(
            (host, port), partial(SimpleHTTPRequestHandler, directory="web")
        ) as server:
            server.timeout = 0.3
            try:
                while not stop.exists():
                    server.handle_request()
            except KeyboardInterrupt:
                pass
