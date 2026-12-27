"""Run the built frontend and real API on loopback with disposable stock."""
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from backend.main import create_app
from benchmarks.run import ROOT


def main():
    with tempfile.TemporaryDirectory() as temp, socket.socket() as listener:
        db = Path(temp) / "acceptance.sqlite3"
        api = create_app(db, ROOT)
        app = Starlette(routes=[
            Mount("/api", app=api),
            Mount("/", app=StaticFiles(directory="frontend/dist", html=True)),
        ], lifespan=api.router.lifespan_context)
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            for _ in range(600):
                if server.started:
                    break
                if not thread.is_alive():
                    raise RuntimeError("Acceptance server stopped")
                time.sleep(0.1)
            else:
                raise TimeoutError("Acceptance server did not start")
            subprocess.run(["node", "acceptance/browser.cjs",
                            f"http://127.0.0.1:{listener.getsockname()[1]}", str(db)], check=True)
        finally:
            server.should_exit = True
            thread.join(timeout=10)


if __name__ == "__main__":
    main()
